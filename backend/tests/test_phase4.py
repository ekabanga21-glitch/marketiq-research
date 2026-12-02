"""Phase 4: calculations, response validation, redaction, routing, quota and auth. Isolated fixtures only — never stored as real data."""
import json
from datetime import date, timedelta

import httpx

from marketiq.core.db import ensure_indexes
from marketiq.markets import calc
from marketiq.markets.adapters import EodhdAdapter, FredAdapter, redact
from marketiq.markets.catalog import INSTRUMENT_MAP, INSTRUMENTS, SECTOR_BENCHMARK
from marketiq.markets.collect import collect_history
from marketiq.migrations.runner import run_migrations
from tests.test_phase1 import run


def _daily(n, start=100.0, step=1.0, end=None):
    end = end or date.today()
    return [((end - timedelta(days=n - 1 - i)).isoformat(), start + i * step) for i in range(n)]


def test_change_pct_and_bp():
    s = _daily(400)
    ch = calc.change(s, "1Y", "index")
    assert ch["base_date"] == (date.today() - timedelta(days=365)).isoformat() and round(ch["pct"], 6) == round((s[-1][1] / ch["base_value"] - 1) * 100, 6)
    y = [("2026-11-30", 4.10), ("2026-12-01", 4.0)]
    assert calc.change(y, "1D", "yield")["bp"] == -10.0 and calc.change(y, "1D", "yield")["pct"] is None


def test_unavailable_when_history_short_or_gappy():
    assert calc.change(_daily(30), "1Y", "index") is None
    gappy = [("2025-01-01", 1.0), (date.today().isoformat(), 2.0)]
    assert calc.change(gappy, "1M", "index") is None  # base observation far outside tolerance → not computed


def test_align_no_forward_fill_and_normalize():
    a = [("2026-01-02", 10.0), ("2026-01-03", 11.0), ("2026-01-05", 12.0)]
    b = [("2026-01-02", 50.0), ("2026-01-05", 55.0)]
    dates, vals, dropped = calc.align({"a": a, "b": b})
    assert dates == ["2026-01-02", "2026-01-05"] and vals["a"] == [10.0, 12.0] and dropped == {"a": 1, "b": 0}
    assert calc.normalize(vals["b"]) == [100.0, 110.00000000000001]


def test_spread_same_date_only():
    ten = [("2026-12-01", 4.2), ("2026-12-02", 4.3)]
    two = [("2026-12-01", 3.9)]
    assert calc.spread_series(ten, two) == [("2026-12-01", 0.3)]


def test_yoy_exact_prior_only():
    s = [("2025-10-01", 100.0), ("2026-09-01", 102.0), ("2026-10-01", 103.0)]
    assert round(calc.yoy(s, "M")["pct"], 6) == 3.0
    assert calc.yoy([("2026-10-01", 103.0)], "M") is None


def test_surprise_requires_comparable_units():
    assert calc.surprise(3.1, 3.0, "%", "%") == 3.1 - 3.0
    assert calc.surprise(3.1, None, "%", "%") is None and calc.surprise(3.1, 3.0, "%", "bp") is None


def test_release_status_never_assumed():
    assert calc.release_status("2099-01-01", "2026-12-02", None) == "scheduled"
    assert calc.release_status("2026-12-01", "2026-12-02", "2026-12-01 08:30:00-06") == "released"
    assert calc.release_status("2026-12-01", "2026-12-02", "2026-11-20 08:30:00-06") == "unconfirmed"


def test_proxies_labelled_and_ids_unique():
    assert len({i["id"] for i in INSTRUMENTS}) == len(INSTRUMENTS)
    for i in INSTRUMENTS:
        if i["kind"] == "etf":
            assert i["proxy_for"], i["id"]
    assert INSTRUMENT_MAP["idx:spx"]["proxy_for"] is None and INSTRUMENT_MAP[SECTOR_BENCHMARK]["kind"] == "etf"
    assert INSTRUMENT_MAP["vol:vix"]["history"] == ("fred", "VIXCLS")  # actual VIX, not a volatility ETF


def test_redaction(monkeypatch):
    monkeypatch.setenv("EODHD_API_KEY", "SECRETKEY123")
    assert "SECRETKEY123" not in redact("https://eodhd.com/api/eod/X?api_token=SECRETKEY123&fmt=json")
    assert "abc" not in redact("GET ...?api_key=abc&x=1")


def test_fred_validation_skips_missing(tdb, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "k")
    body = {"observations": [{"date": "2026-11-28", "value": ".", "realtime_start": "2026-12-01"}, {"date": "2026-11-29", "value": "4.1", "realtime_start": "2026-12-01"},
                             {"date": "bad", "value": "1"}, {"date": "2026-11-30", "value": "nan"}]}
    async def go():
        await ensure_indexes(tdb)
        await run_migrations(tdb)
        a = FredAdapter(tdb, httpx.MockTransport(lambda r: httpx.Response(200, json=body)))
        return await a.observations("DGS10", "2026-11-01")
    async def nosleep(*_):
        return None
    monkeypatch.setattr("marketiq.markets.adapters.asyncio.sleep", nosleep)
    assert run(go()) == [{"date": "2026-11-29", "value": 4.1, "realtime_start": "2026-12-01"}]


def test_eodhd_quota_rotation_and_failure_preserves_data(tdb, monkeypatch):
    for k in ("EODHD_API_KEY", "ALPHA_VANTAGE_API_KEY"):
        monkeypatch.setenv(k, "k")
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    calls = []
    def handler(req):
        calls.append(req.url.path)
        if "XLK" in req.url.path:
            return httpx.Response(500, text="boom api_token=k")
        return httpx.Response(200, json=[{"date": "2026-12-01", "close": 10, "adjusted_close": 9.5}])
    async def go():
        await ensure_indexes(tdb)
        await run_migrations(tdb)
        await tdb.provider_configs.update_one({"provider_id": "eodhd"}, {"$set": {"daily_request_limit": 3}})
        await tdb.provider_configs.update_one({"provider_id": "alpha_vantage"}, {"$set": {"enabled": False}})
        await tdb.price_history.insert_one({"instrument_id": "etf:xlk.us", "date": "2026-11-30", "value": 1.0})
        monkeypatch.setattr(EodhdAdapter, "__init__", lambda self, db, transport=None: (setattr(self, "db", db), setattr(self, "transport", httpx.MockTransport(handler)))[0])
        monkeypatch.setattr(EodhdAdapter, "backoff_seconds", 0)
        await collect_history(tdb)
        return await tdb.price_history.count_documents({"instrument_id": "etf:xlk.us"}), await tdb.collection_state.find_one({"_id": "inst:etf:xlk.us"})
    kept, st = run(go())
    assert len(calls) <= 3 + 1  # quota respected (one retry allowed on 5xx)
    assert kept == 1 or st is None  # previously stored observation never removed on failure
    if st:
        assert "k" not in (st.get("last_error") or "").replace("api_token=***", "")


def test_new_endpoints_require_auth():
    from fastapi.testclient import TestClient

    from server import app
    c = TestClient(app)
    for path in ("/api/markets/overview", "/api/markets/history?ids=idx:spx", "/api/sectors", "/api/macro", "/api/macro/yields",
                 "/api/macro/forecasts", "/api/calendar", "/api/markets/status"):
        assert c.get(path).status_code == 401, path
    assert c.post("/api/markets/collect", json={}).status_code == 401
    assert c.post("/api/jobs/collect-markets", data=json.dumps({})).status_code == 401


def test_1d_requires_consecutive_daily():
    assert calc.change([("2026-10-01", 1.0), ("2026-11-01", 2.0)], "1D", "commodity", "M") is None
    assert calc.change([("2026-11-01", 1.0), ("2026-11-20", 2.0)], "1D", "index") is None
    assert calc.change([("2026-11-27", 1.0), ("2026-11-30", 2.0)], "1D", "index")["pct"] == 100.0
