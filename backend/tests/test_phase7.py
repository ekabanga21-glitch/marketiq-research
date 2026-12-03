"""Phase 7: briefings, alerts, scheduling. Isolated pytest database; network disabled; no AI."""
import asyncio
import os
import re
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient

from marketiq import automation as A
from marketiq.api.routers import automation as R
from marketiq.auth.owner import require_owner
from marketiq.core.config import MONGO_URL
from marketiq.core.db import _active, ensure_indexes
from marketiq.core.models import utcnow
from marketiq.markets.catalog import INSTRUMENTS

LOOP = asyncio.new_event_loop()
DB = AsyncIOMotorClient(MONGO_URL, io_loop=LOOP)[f"marketiq_pytest_phase7_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"]
O = {}
EQ = next(i for i in INSTRUMENTS if i["group"] == "equities" and i["id"].startswith("idx:"))
S = dict(A.DEFAULT_SETTINGS)


def run(fn):
    async def go():
        tok = _active.set(DB)
        try:
            return await fn()
        finally:
            _active.reset(tok)
    return LOOP.run_until_complete(go())


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    def no_net(*a, **k):
        raise AssertionError("network request attempted")
    monkeypatch.setattr(httpx.AsyncClient, "send", no_net)
    LOOP.run_until_complete(DB.client.drop_database(DB.name))
    LOOP.run_until_complete(ensure_indexes(DB))
    yield


def days(n):
    out, d = [], date.today()
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


def prices(iid, values, dates=None):
    dates = dates or days(len(values))
    run(lambda: DB.price_history.insert_many([{"instrument_id": iid, "date": d.isoformat(), "value": v, "provider": "fred"} for d, v in zip(dates, values)]))


def test_daily_briefing_sections_sources_and_limitations():
    prices(EQ["id"], [100, 102])
    now = utcnow().replace(tzinfo=None)
    run(lambda: DB.news_events.insert_many([
        {"headline": "Material event", "quality": "material", "last_published_at": now - timedelta(hours=2), "publishers": ["X"], "tickers": []},
        {"headline": "Old event", "quality": "material", "last_published_at": now - timedelta(days=3), "publishers": ["X"], "tickers": []},
        {"headline": "Noise", "quality": "noise", "last_published_at": now - timedelta(hours=1), "publishers": ["X"], "tickers": []}]))
    b = run(lambda: A.build_briefing(DB, "daily", date.today(), "manual", S))
    sec = {s["key"]: s for s in b["sections"]}
    assert [i["text"] for i in sec["news"]["items"]] == ["Material event"]
    assert sec["news"]["items"][0]["source"]["type"] == "news_event"
    eq = next(i for i in sec["equities"]["items"] if EQ["name"] in i["text"])
    assert "+2.00%" in eq["text"] and eq["source"]["id"] == EQ["id"] and eq["observed"] == days(2)[-1].isoformat()
    assert any("no stored observations" in x for x in b["limitations"])  # missing instruments are reported, never zero
    assert any("Portfolio performance is omitted" in x for x in b["limitations"])
    assert b["period_end"] - b["period_start"] == timedelta(days=1)
    live = run(lambda: A.build_briefing(DB, "daily", date.today(), "manual", S, up_to_now=True))
    assert (utcnow() - live["period_end"]).total_seconds() < 5 and live["sections"][0]["items"]


def test_stale_observation_omitted_not_substituted():
    old = [date.today() - timedelta(days=30), date.today() - timedelta(days=29)]
    prices(EQ["id"], [100, 110], old)
    b = run(lambda: A.build_briefing(DB, "daily", date.today(), "manual", S))
    assert not any(EQ["name"] in i["text"] for s in b["sections"] for i in s["items"])
    assert any(EQ["name"] in x and "stale" in x for x in b["limitations"])


def test_weekly_period_and_backdated_cut():
    on = date.today() - timedelta(days=10)
    start, end = A.period_for("weekly", on, S)
    assert end - start == timedelta(days=7) and end.astimezone(A.ZoneInfo("America/New_York")).date() == on
    prices(EQ["id"], [100, 101, 150])  # later observations must not leak into a backdated briefing
    b = run(lambda: A.build_briefing(DB, "weekly", on, "manual", S))
    assert not any("150" in i["text"] for s in b["sections"] for i in s["items"])
    assert any(s["key"] == "themes" for s in b["sections"])


def test_scheduled_dedupe_and_snapshot_preserved():
    async def go():
        now = datetime.now(timezone.utc).replace(hour=23, minute=0)
        r1 = await A.run_automation(DB, now)
        r2 = await A.run_automation(DB, now + timedelta(minutes=15))
        return r1, r2, await DB.briefings.count_documents({"kind": "daily", "trigger": "scheduled"})
    r1, r2, n = run(go)
    assert r1.get("daily") and "daily" not in r2 and n == 1
    doc = run(lambda: DB.briefings.find_one({"trigger": "scheduled"}))
    assert run(lambda: A.save_briefing(DB, {**{k: v for k, v in doc.items() if k != "_id"}})) is None
    prices(EQ["id"], [100, 120])  # refreshed data does not rewrite the stored snapshot
    assert run(lambda: DB.briefings.find_one({"_id": doc["_id"]}))["sections"] == doc["sections"]


def test_overlap_lock_prevents_concurrent_run():
    run(lambda: DB.job_locks.insert_one({"_id": "automation", "locked_until": utcnow() + timedelta(minutes=5)}))
    assert run(lambda: A.run_automation(DB)) == {"skipped": "already running"}


def rule(type_, params, created=None):
    return run(lambda: DB.alert_rules.insert_one({"name": type_, "type": type_, "enabled": True, "params": params, "state": {},
                                                  "created_at": (created or utcnow() - timedelta(hours=1)).replace(tzinfo=None)})).inserted_id


def test_price_threshold_crossing_reset_and_dedupe():
    rid = rule("price", {"instrument_id": EQ["id"], "mode": "above", "threshold": 105})
    prices(EQ["id"], [100, 110])
    run(lambda: A.evaluate_alerts(DB))
    run(lambda: A.evaluate_alerts(DB))
    assert run(lambda: DB.alerts.count_documents({})) == 1  # condition still true: no repeat
    run(lambda: DB.price_history.update_many({}, {"$set": {"value": 100}}))
    run(lambda: A.evaluate_alerts(DB))
    assert run(lambda: DB.alert_rules.find_one({"_id": rid}))["state"]["active"] is False  # reset
    run(lambda: DB.price_history.update_one({"date": days(2)[-1].isoformat()}, {"$set": {"value": 111}}))
    run(lambda: DB.alerts.delete_many({}))  # dedupe key is per observation; recrossing after reset notifies again
    run(lambda: A.evaluate_alerts(DB))
    assert run(lambda: DB.alerts.count_documents({})) == 1


def test_price_alert_ignores_stale_and_discontinuous():
    rule("price", {"instrument_id": "eq:zzz.us", "mode": "pct_change_1d", "threshold": 5})
    prices("eq:zzz.us", [100, 50])  # unverified -50% jump: history before it is withheld, no valid 1D change
    rule("price", {"instrument_id": EQ["id"], "mode": "above", "threshold": 1})
    prices(EQ["id"], [100, 110], [date.today() - timedelta(days=40), date.today() - timedelta(days=39)])
    assert run(lambda: A.evaluate_alerts(DB))["created"] == 0
    notes = [r["state"].get("note") for r in run(lambda: DB.alert_rules.find().to_list(10))]
    assert all(notes)


def test_watchlist_news_research_event_and_system_alerts():
    run(lambda: DB.instrument_master.insert_one({"_id": "eq:aapl.us", "ticker": "AAPL"}))
    run(lambda: DB.watchlists.insert_one({"name": "w", "deleted_at": None, "items": [{"instrument_id": "eq:aapl.us"}]}))
    run(lambda: DB.research_projects.insert_one({"title": "p", "deleted_at": None, "status": "in_progress", "instruments": ["eq:aapl.us"]}))
    now = utcnow().replace(tzinfo=None)
    rule("watchlist_news", {"min_quality": "material"}), rule("research", {}), rule("system", {"repeat_errors": 3})
    run(lambda: DB.news_events.insert_many([
        {"headline": "Apple news", "quality": "material", "tickers": ["AAPL"], "created_at": now, "last_published_at": now},
        {"headline": "Before rule", "quality": "material", "tickers": ["AAPL"], "created_at": now - timedelta(days=2), "last_published_at": now}]))
    run(lambda: DB.sec_filings.insert_one({"_id": "acc-1", "instrument_id": "eq:aapl.us", "company": "Apple", "form": "8-K", "filed": date.today().isoformat(),
                                           "discovered_at": now, "url": "https://www.sec.gov/x"}))
    run(lambda: DB.collection_state.insert_one({"_id": "series:X", "error_count": 4, "last_error": "HTTP 403", "provider": "fred", "last_attempt": now}))
    run(lambda: DB.econ_calendar.insert_one({"release_id": "10", "date": (date.today() + timedelta(days=1)).isoformat(), "release_name": "Consumer Price Index"}))
    rule("event", {"days_ahead": 3, "importance": "any"})
    first = run(lambda: A.evaluate_alerts(DB))["created"]
    assert run(lambda: A.evaluate_alerts(DB))["created"] == 0  # same triggering events never notify twice
    al = run(lambda: DB.alerts.find().to_list(50))
    by = {t: [a for a in al if a["type"] == t] for t in ("watchlist_news", "research", "system", "event")}
    assert [a["title"] for a in by["watchlist_news"]] == ["AAPL: Apple news"]
    assert all("not a verified change" in a["detail"] for a in by["research"]) and len(by["research"]) == 2
    assert by["system"][0]["entity"] == "fred"
    assert any(a["source"]["type"] == "econ_release" and "not independently confirmed" in a["detail"] for a in by["event"])
    assert any(a["source"].get("url") == "https://www.sec.gov/x" for a in by["event"])
    assert first == len(al)


def test_scheduler_registration_valid_and_unique():
    crons = yaml.safe_load(open("/app/.emergent/crons.yml"))["crons"]
    names = [c["name"] for c in crons]
    assert len(names) == len(set(names)) and "automation" in names
    assert all(re.match(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", n) and len(n) <= 21 for n in names)
    assert next(c for c in crons if c["name"] == "automation")["endpoint"].endswith("/api/jobs/automation")


def test_endpoints_owner_only_and_cron_auth():
    from server import app
    c = TestClient(app)
    for path in ("/api/briefings", "/api/alerts", "/api/alert-rules", "/api/automation/status", "/api/briefings-overview"):
        assert c.get(path).status_code in (401, 403)
    assert c.post("/api/jobs/automation", json={"run_id": "x"}).status_code == 401
    for r in R.router.routes:
        if r.path != "/jobs/automation":
            assert any(d.call is require_owner for d in r.dependant.dependencies), r.path


def test_rule_validation_and_no_provider_request_for_unknown_instrument():
    with pytest.raises(ValueError):
        R.RuleIn(name="x", type="price", params={"instrument_id": "fi:dgs10", "mode": "pct_change_1d", "threshold": -1})
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        run(lambda: R.create_rule(R.RuleIn(name="x", type="price", params={"instrument_id": "eq:none.us", "mode": "above", "threshold": 1}), owner=O))


def test_ai_disabled_by_release_gate(monkeypatch):
    from marketiq.ai.engine import availability
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.delenv("AI_LIVE_VALIDATION_AUTHORIZED", raising=False)
    ok, why = run(lambda: availability(DB))
    assert not ok and "live validation" in why


def test_price_alert_skips_invalid_latest_close():
    rule("price", {"instrument_id": EQ["id"], "mode": "above", "threshold": 1})
    prices(EQ["id"], [100, 110, -5])  # latest stored close is invalid; earlier valid close must not be alerted as current
    assert run(lambda: A.evaluate_alerts(DB))["created"] == 0
    assert "invalid" in run(lambda: DB.alert_rules.find_one())["state"]["note"]
