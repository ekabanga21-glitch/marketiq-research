"""Phase 3: AI engine (mocked OpenAI transport), event analysis integrity, themes, budgets. No real AI requests."""
import json
from datetime import timedelta

import httpx
import pytest

from marketiq.ai.config import get_ai_settings
from marketiq.ai.engine import AIEngine
from marketiq.ai.news_analysis import analyze_event, verify
from marketiq.ai.openai_client import OpenAIResponsesClient
from marketiq.ai.schemas import EventAnalysisOut, ThemesOut, strict_schema
from marketiq.ai.themes import evolution, generate
from marketiq.core.db import ensure_indexes
from marketiq.core.models import utcnow
from marketiq.migrations.runner import run_migrations
from marketiq.news.ingest import store_item
from tests.test_phase1 import _counters, _item, run


def _analysis(**kw):
    base = {"insufficient_evidence": False, "summary": "Acme raised guidance.", "confirmed_facts": [
        {"statement": "Acme raised guidance", "statement_type": "management_statement", "source_ids": ["S1", "S9"]},
        {"statement": "Invented fact", "statement_type": "reported_fact", "source_ids": ["S7"]}],
        "category": "guidance", "companies": [{"name": "Acme", "ticker": "ACME", "ticker_basis": "stated_in_source"},
                                              {"name": "Other", "ticker": "ZZZZ", "ticker_basis": "stated_in_source"}],
        "regions": ["United States"], "sectors": ["Industrials"], "industries": [], "asset_classes": ["Equities"],
        "materiality_score": 140, "materiality_explanation": "Guidance change", "novelty": "new", "evidence_quality": "moderate",
        "source_relevance": "high", "redundancy_noise": "low", "speculation_level": "none", "ai_quality": "material",
        "classification_reasons": ["guidance"], "why_it_matters": "Revenue outlook", "transmission_channels": ["earnings"],
        "implications": [], "industry_links": [{"description": "x", "link_type": "indirect", "evidence_source_ids": ["S5"]}],
        "uncertainties": [], "counterarguments": [], "monitor": [], "supporting_source_ids": ["S1"], "evidence_limitations": "Headlines only"}
    base.update(kw)
    return base


def _transport(outputs, calls, status=200):
    def handler(request):
        calls.append(json.loads(request.content))
        if status != 200:
            return httpx.Response(status, json={"error": {"message": "boom"}})
        out = outputs[min(len(calls) - 1, len(outputs) - 1)]
        return httpx.Response(200, json={"status": "completed", "usage": {"input_tokens": 1000, "output_tokens": 500},
                                         "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(out)}]}]})
    return httpx.MockTransport(handler)


async def _setup(db, monkeypatch, approve=True):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("AI_LIVE_VALIDATION_AUTHORIZED", "true")  # mocked client only
    await ensure_indexes(db)
    await run_migrations(db)
    if approve:
        s = await get_ai_settings(db)
        from marketiq.ai.config import APPROVAL_FIELDS
        await db.ai_settings.update_one({"_id": "openai"}, {"$set": {"approved_at": utcnow(), "approved_snapshot": {k: s[k] for k in APPROVAL_FIELDS}}}, upsert=True)
        await db.provider_configs.update_one({"provider_id": "openai"}, {"$set": {"enabled": True}})


def test_strict_schema_requires_all_fields():
    s = strict_schema(EventAnalysisOut)
    assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
    for d in s["$defs"].values():
        assert d["additionalProperties"] is False and set(d["required"]) == set(d["properties"])
    assert "themes" in strict_schema(ThemesOut)["properties"]


def test_verify_drops_unsupported_refs_and_tickers():
    arts = [{"_id": "a1", "headline": "Acme (NYSE: ACME) raises guidance", "description": "", "tickers": [], "content_hash": "h"}]
    out = verify(_analysis(), arts, {"S1": "a1"})
    assert [f["statement"] for f in out["confirmed_facts"]] == ["Acme raised guidance"]
    assert out["confirmed_facts"][0]["source_ids"] == ["S1"]
    assert out["companies"][0]["ticker"] == "ACME" and out["companies"][1]["ticker"] == "" and out["companies"][1]["ticker_basis"] == "not_identified"
    assert out["industry_links"] == [] and out["materiality_score"] == 100 and out["source_refs"] == {"S1": "a1"}


def test_unapproved_blocks_requests(tdb, monkeypatch):
    calls = []
    async def go():
        await _setup(tdb, monkeypatch, approve=False)
        c = _counters()
        await store_item(tdb, _item("https://a.com/1", "Acme raises full-year guidance", pid="1"), c)
        ev = await tdb.news_events.find_one({})
        return await analyze_event(tdb, AIEngine(tdb, OpenAIResponsesClient(_transport([_analysis()], calls))), ev["_id"]), await tdb.news_events.find_one({})
    status, ev = run(go())
    assert status == "failed" and calls == [] and "approval" in ev["ai"]["error"]


def test_analysis_persists_caches_and_tracks(tdb, monkeypatch):
    calls = []
    async def go():
        await _setup(tdb, monkeypatch)
        c = _counters()
        await store_item(tdb, _item("https://a.com/1", "Acme (NYSE: ACME) raises full-year guidance", pid="1"), c)
        ev = await tdb.news_events.find_one({})
        engine = AIEngine(tdb, OpenAIResponsesClient(_transport([_analysis()], calls)))
        first = await analyze_event(tdb, engine, ev["_id"])
        second = await analyze_event(tdb, engine, ev["_id"])  # same evidence -> cached, no call
        art = await tdb.news_articles.find_one({})
        usage = await tdb.api_usage.find_one({"provider_id": "openai"})
        res = await tdb.ai_reservations.find_one({})
        return first, second, await tdb.news_events.find_one({}), art, usage, res
    first, second, ev, art, usage, res = run(go())
    assert first == "analyzed" and second == "cached" and len(calls) == 1
    assert calls[0]["text"]["format"]["strict"] is True and calls[0]["store"] is False and "<untrusted_content>" in calls[0]["input"]
    assert ev["ai"]["materiality"] == 100 and ev["ai"]["quality"] == "material" and art["quality_ai"] == "material" and art["quality"] != "override"
    assert art["quality_override"] is None  # AI never overwrites the user's override field
    assert usage["input_tokens"] == 1000 and usage["output_tokens"] == 500 and usage["estimated_cost_usd"] == pytest.approx((1000 * 0.75 + 500 * 4.5) / 1e6)
    assert res["status"] == "settled"


def test_daily_budget_blocks_before_request(tdb, monkeypatch):
    calls = []
    async def go():
        await _setup(tdb, monkeypatch)
        await tdb.api_usage.insert_one({"provider_id": "openai", "category": "ai", "operation": "x", "units": 1, "unit_type": "requests",
                                        "estimated_cost_usd": 0.249, "success": True, "occurred_at": utcnow()})
        c = _counters()
        await store_item(tdb, _item("https://a.com/1", "Acme raises full-year guidance", pid="1"), c)
        ev = await tdb.news_events.find_one({})
        return await analyze_event(tdb, AIEngine(tdb, OpenAIResponsesClient(_transport([_analysis()], calls))), ev["_id"]), await tdb.news_events.find_one({})
    status, ev = run(go())
    assert status == "failed" and calls == [] and "Daily AI budget" in ev["ai"]["error"]


def test_provider_error_retries_bounded_and_recorded(tdb, monkeypatch):
    calls = []
    async def go():
        await _setup(tdb, monkeypatch)
        await tdb.ai_settings.update_one({"_id": "openai"}, {"$set": {"max_retries": 2}})
        c = _counters()
        await store_item(tdb, _item("https://a.com/1", "Acme raises full-year guidance", pid="1"), c)
        ev = await tdb.news_events.find_one({})
        client = OpenAIResponsesClient(_transport([], calls, status=500), backoff_seconds=0)
        return await analyze_event(tdb, AIEngine(tdb, client), ev["_id"]), await tdb.api_usage.find_one({"provider_id": "openai"})
    status, usage = run(go())
    assert status == "failed" and len(calls) == 3 and usage["success"] is False and usage["retries"] == 2


def test_new_evidence_marks_outdated(tdb, monkeypatch):
    calls = []
    async def go():
        await _setup(tdb, monkeypatch)
        c = _counters()
        await store_item(tdb, _item("https://a.com/1", "Acme Corp raises full-year revenue guidance", pid="1"), c)
        ev = await tdb.news_events.find_one({})
        await analyze_event(tdb, AIEngine(tdb, OpenAIResponsesClient(_transport([_analysis()], calls))), ev["_id"])
        await store_item(tdb, _item("https://b.com/2", "Acme Corp raises full-year revenue guidance again", publisher="Bloomberg", pid="2"), c)
        return await tdb.news_events.find_one({"_id": ev["_id"]}), await tdb.news_articles.find_one({"url": "https://b.com/2"})
    ev, art = run(go())
    assert ev["ai"]["outdated"] is True and art["event_id"] == ev["_id"] and art["quality_ai"] == "material"


def test_evolution_requires_coverage():
    cov = {"coverage_pct": 20.0}
    assert evolution([utcnow()] * 3, "week", cov)[0] == "insufficient_history"
    full = {"coverage_pct": 100.0}
    now = utcnow()
    assert evolution([now, now - timedelta(hours=1)], "week", full)[0] == "emerging"
    assert evolution([now - timedelta(days=6), now - timedelta(days=5)], "week", full)[0] == "fading"


def test_themes_insufficient_without_ai_call_and_cached(tdb, monkeypatch):
    calls = []
    theme = {"insufficient_evidence": False, "limitations": "Short archive", "themes": [
        {"name": "Guidance upgrades", "description": "d", "why_it_matters": "w", "supporting_event_ids": ["E1", "E2", "E99"], "companies": [], "regions": [],
         "sectors": [], "industries": [], "implications": [], "evidence_strength": "moderate", "uncertainties": [], "counterarguments": [], "monitor": []}]}
    async def go():
        await _setup(tdb, monkeypatch)
        empty = await generate(tdb, "week", {}, AIEngine(tdb, OpenAIResponsesClient(_transport([theme], calls))))
        c = _counters()
        await store_item(tdb, _item("https://a.com/1", "Acme raises full-year guidance", pid="1"), c)
        await store_item(tdb, _item("https://b.com/2", "Federal Reserve holds policy rate steady", publisher="Fed", pid="2"), c)
        engine = AIEngine(tdb, OpenAIResponsesClient(_transport([_analysis(), _analysis(), theme], calls)))
        async for ev in tdb.news_events.find({}):
            await analyze_event(tdb, engine, ev["_id"])
        r1 = await generate(tdb, "week", {}, engine)
        r2 = await generate(tdb, "week", {}, engine)
        return empty, r1, r2
    empty, r1, r2 = run(go())
    assert empty["status"] == "insufficient_evidence" and empty["themes"] == []
    assert len(calls) == 3  # two event analyses + one theme batch; second generation served from cache
    t = r1["themes"][0]
    assert t["unique_events"] == 2 and t["evolution"] == "insufficient_history" and len(t["sources"]) == 2 and r2["themes"][0]["name"] == t["name"]
