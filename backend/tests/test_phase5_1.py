"""Phase 5.1: owner-only isolation and historical return integrity (deterministic, no network)."""
from marketiq.core import config
from marketiq.core.db import _active, db, owner_db, sandbox_db, use_sandbox
from marketiq.markets import calc
from marketiq.markets.service import clean_series
from marketiq.research import analytics as an


def rows(pairs, adj=None):
    return [{"date": d, "value": v, "adj_close": (adj or {}).get(d)} for d, v in pairs]


D = ["2026-01-02", "2026-01-05", "2026-01-06", "2026-01-07"]


def pct(s):
    return (s[-1][1] / s[0][1] - 1) * 100


def test_simple_returns():
    assert round(pct(clean_series("idx:x", rows([(D[0], 100), (D[1], 120)]))), 10) == 20
    assert round(pct(clean_series("idx:x", rows([(D[0], 100), (D[1], 80)]))), 10) == -20
    assert pct(clean_series("idx:x", rows([(D[0], 100), (D[1], 100)]))) == 0


def test_reverse_order_duplicates_and_invalid():
    s = clean_series("eq:x.us", rows([(D[2], 110), (D[0], 100), (D[1], 0), (D[1], None), (D[2], 110)]))
    assert s == [(D[0], 100), (D[2], 110)]  # sorted, duplicates collapsed, zero/None dropped (never a return of -100%)
    assert clean_series("ust:tips10", rows([(D[0], -0.5), (D[1], 0.2)])) == [(D[0], -0.5), (D[1], 0.2)]  # negative yields are valid


def test_normalized_starts_at_100_and_change_formula():
    s = clean_series("idx:spx", rows([(D[0], 50), (D[1], 55), (D[2], 60)]))
    assert calc.normalize([v for _, v in s]) == [100, 110.00000000000001, 120]
    ch = calc.change(s, "1D", "index")
    assert round(ch["pct"], 6) == round((60 / 55 - 1) * 100, 6)


def test_jumps_never_rewrite_values():
    # 2:1 split or special dividend (adjusted close flat) -> ambiguous -> withheld, stored closes untouched
    s = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 102), (D[2], 51)], adj={D[0]: 50, D[1]: 51, D[2]: 51}))
    assert s == [(D[2], 51)] and "Unverified price discontinuity" in s.notes[0] and "valid history starts 2026-01-06" in s.notes[0]
    # 3:2 split detected
    assert clean_series("eq:x.us", rows([(D[0], 120), (D[1], 80)])) == [(D[1], 80)]
    # genuine -50% confirmed by adjusted close -> loss kept
    g = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 50)], adj={D[0]: 100, D[1]: 50}))
    assert round(pct(g), 6) == -50 and not g.notes


def test_unconfirmed_split_withholds_prior_history():
    s = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 100), (D[2], 50), (D[3], 51)]))
    assert s == [(D[2], 50), (D[3], 51)] and "suppressed" in s.notes[0]
    assert calc.change(s, "1W", "equity") is None  # spanning return unavailable, not a fabricated -50%


def test_genuine_large_move_on_index_kept():
    s = clean_series("idx:x", rows([(D[0], 100), (D[1], 40)]))
    assert round(pct(s), 6) == -60 and not s.notes  # negative returns are never removed


def test_alignment_and_buy_and_hold_example():
    a = [(D[0], 100), (D[1], 110), (D[2], 121)]
    b = [(D[0], 50), (D[2], 40), (D[3], 45)]
    dates, vals, dropped = calc.align({"a": a, "b": b})
    assert dates == [D[0], D[2]] and dropped == {"a": 1, "b": 1}
    bh = an.buy_and_hold({"a": a, "b": b}, {"a": 50, "b": 40}, 10, 1000)
    assert bh["values"] == [1000, 500 * 1.21 + 400 * 0.8 + 100]  # 925.0


def test_risk_metrics_from_valid_returns_only():
    m = an.risk_metrics([100, 110, 99, 108.9], None, None)
    assert m["observations"] == 4 and round(m["max_drawdown_pct"], 6) == -10 and round(m["cumulative_return_pct"], 6) == 8.9


def test_preview_qa_identity_is_not_an_owner(monkeypatch):
    monkeypatch.setenv("OWNER_EMAIL", "owner@example.com")
    monkeypatch.setenv("PREVIEW_TEST_EMAILS", "qa@example.com")
    assert config.allowed_owner_emails() == {"owner@example.com"}
    monkeypatch.setenv("CLERK_PUBLISHABLE_KEY", "pk_live_x")
    assert config.sandbox_test_emails() == set()  # never honoured in production


def test_sandbox_routing_isolated():
    tok = _active.set(None)
    try:
        assert db["watchlists"].database.name == owner_db.name
        use_sandbox()
        assert db["watchlists"].database.name == sandbox_db.name != owner_db.name
    finally:
        _active.reset(tok)


# ---------------- Final 5.1: quota isolation, portfolio validation, alignment, intervals ----------------
import asyncio
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from marketiq.core.db import SandboxBlocked, client


def test_mixed_provider_histories_not_spliced():
    r = [{"date": D[0], "value": 100, "provider": "eodhd"}, {"date": D[1], "value": 50, "provider": "alpha_vantage"},
         {"date": D[2], "value": 102, "provider": "eodhd"}]
    s = clean_series("etf:spy.us", r)
    assert s == [(D[0], 100), (D[2], 102)] and "another provider excluded" in s.notes[0]


def test_unadjusted_and_adjusted_never_mixed():
    s = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 101)], adj={D[0]: 95, D[1]: 96}))
    assert [v for _, v in s] == [100, 101]  # stored closes only; adjusted values never substituted


def _app_as(sandbox: bool):
    from server import app
    from marketiq.auth.owner import require_owner

    async def fake():
        if sandbox:
            use_sandbox()
        return {"user_id": "u", "email": "e", "env": "preview", "sandbox": sandbox}
    app.dependency_overrides[require_owner] = fake
    return app


@pytest.mark.parametrize("method,path,body", [("post", "/api/markets/collect", {}), ("post", "/api/news/collect", None),
                                              ("post", "/api/assets/eq:aapl.us/refresh", None), ("post", "/api/assets/directory/refresh", None),
                                              ("patch", "/api/providers/eodhd", {"enabled": True}), ("get", "/api/ai/status", None),
                                              ("post", "/api/ai/approve", {})])
def test_sandbox_cannot_trigger_external_work(method, path, body):
    app = _app_as(True)
    try:
        r = getattr(TestClient(app), method)(path, **({"json": body} if body is not None else {}))
        assert r.status_code == 403, (path, r.status_code)
    finally:
        app.dependency_overrides.clear()


def test_provider_boundary_blocks_sandbox_without_network():
    from marketiq.markets.adapters import EodhdAdapter
    calls = []
    transport = httpx.MockTransport(lambda req: calls.append(req) or httpx.Response(200, json=[]))

    async def go():
        tok = _active.set(sandbox_db)
        try:
            with pytest.raises(SandboxBlocked):
                await EodhdAdapter(sandbox_db, transport=transport).request("/eod/SPY.US", {}, "t")
        finally:
            _active.reset(tok)
    asyncio.run(go())
    assert calls == []  # no request left the process, so no quota consumed


def test_openai_boundary_blocks_sandbox():
    from marketiq.ai.openai_client import OpenAIResponsesClient
    calls = []
    transport = httpx.MockTransport(lambda req: calls.append(req) or httpx.Response(500))

    async def go():
        tok = _active.set(sandbox_db)
        try:
            with pytest.raises(SandboxBlocked):
                await OpenAIResponsesClient(transport=transport).complete_json(model="m", system="s", user="u", schema_name="x", schema={}, max_output_tokens=1,
                                                                   timeout_s=1, reasoning_effort="low", max_retries=0)
        finally:
            _active.reset(tok)
    asyncio.run(go())
    assert calls == []


def test_kind_and_currency_rules():
    from marketiq.api.routers.research import currency_issue, kind_issue
    from marketiq.markets.catalog import INSTRUMENT_MAP as M
    assert kind_issue(M["ust:10"]) and kind_issue(M["spr:hy"]) and kind_issue(M["fx:eurusd"]) and kind_issue(M["vol:vix"])
    assert kind_issue(M["idx:spx"]) is None and kind_issue(M["etf:spy.us"]) is None
    assert "EUR" in currency_issue(M["idx:dax"], "USD") and currency_issue(M["idx:spx"], "USD") is None
    assert "unknown" in currency_issue({**M["idx:spx"], "currency": None}, "USD")


def test_risk_irregular_intervals_suppressed_and_valid_zero():
    days = [(date(2026, 1, 5) + timedelta(days=7 * i)).isoformat() for i in range(80)]  # weekly gaps
    m = an.risk_metrics([100 + i for i in range(80)], None, 0.0001, dates=days)
    assert m["annualized_volatility_pct"] is None and "suppressed" in m["risk_note"]
    import exchange_calendars as xc
    daily = [d.date().isoformat() for d in xc.get_calendar("XNYS").sessions_in_range("2025-01-02", "2025-06-30")][:80]
    flat = [100.0] * 80
    z = an.risk_metrics(flat, flat, 0.0001, dates=daily)
    assert z["annualized_volatility_pct"] == 0 and z["tracking_error_pct"] == 0 and "sharpe" not in z and z["information_ratio"] is None


# -------- endpoint-level portfolio analytics on an isolated pytest database --------
from motor.motor_asyncio import AsyncIOMotorClient

from marketiq.core.config import MONGO_URL

LOOP = asyncio.new_event_loop()
TEST_DB = AsyncIOMotorClient(MONGO_URL, io_loop=LOOP)["marketiq_pytest_isolated"]


def _run(coro):
    async def go():
        tok = _active.set(TEST_DB)
        try:
            return await coro()
        finally:
            _active.reset(tok)
    return LOOP.run_until_complete(go())


def _seed(series):
    async def go():
        await TEST_DB.price_history.delete_many({})
        await TEST_DB.model_portfolios.delete_many({})
        docs = [{"instrument_id": k, "date": d, "value": v, "provider": "fred"} for k, s in series.items() for d, v in s]
        if docs:
            await TEST_DB.price_history.insert_many(docs)
    return go


def _bdays(n, start=date(2026, 1, 5)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _analytics(doc):
    from marketiq.api.routers import research as r

    async def go():
        await _seed(SEED)()
        res = await TEST_DB.model_portfolios.insert_one({"name": "t", "initial_value": 1000, "base_currency": "USD", "deleted_at": None, **doc})
        return await r.portfolio_analytics(str(res.inserted_id), owner={})
    return _run(go)


B = _bdays(70)
SEED = {"idx:spx": [(d, 100 + i) for i, d in enumerate(B)], "idx:ndx": [(d, 200 + 2 * i) for i, d in enumerate(B)],
        "idx:dax": [(d, 50.0) for d in B], "ust:10": [(d, 4 + i / 100) for i, d in enumerate(B)]}


def test_existing_portfolio_with_yield_disabled_not_modified():
    out = _analytics({"cash_weight": 0, "positions": [{"instrument_id": "ust:10", "target_weight": 100}]})
    assert out["performance"] is None and "not a supported security price" in out["performance_reason"]


def test_mixed_currency_rejected():
    out = _analytics({"cash_weight": 0, "positions": [{"instrument_id": "idx:spx", "target_weight": 50}, {"instrument_id": "idx:dax", "target_weight": 50}]})
    assert out["performance"] is None and "no currency conversion" in out["performance_reason"]


def test_yield_benchmark_rejected():
    out = _analytics({"cash_weight": 0, "benchmark_id": "ust:10", "positions": [{"instrument_id": "idx:spx", "target_weight": 100}]})
    assert out["performance"]["benchmark_values"] is None and "not a supported security price" in out["performance"]["benchmark_note"]


def test_duplicates_combined_and_known_example():
    out = _analytics({"cash_weight": 0, "benchmark_id": "idx:ndx", "positions": [{"instrument_id": "idx:spx", "target_weight": 30},
                                                                               {"instrument_id": "idx:spx", "target_weight": 30},
                                                                               {"instrument_id": "idx:ndx", "target_weight": 40}]})
    perf = out["performance"]
    exp = 1000 * (0.6 * 169 / 100 + 0.4 * 338 / 200)
    assert abs(perf["values"][-1] - exp) < 1e-6 and any("Duplicate" in n for n in out["notes"])
    assert perf["start"] == B[0] and perf["end"] == B[-1] and len(perf["benchmark_values"]) == len(perf["dates"])
    assert round(perf["risk"]["benchmark_return_pct"], 6) == 69.0


def test_cash_only_portfolio():
    out = _analytics({"cash_weight": 100, "positions": []})
    assert out["performance"]["risk"]["cumulative_return_pct"] == 0 and "no interest" in out["performance"]["type"]


def test_sector_excess_requires_same_end_date():
    from marketiq.markets import service
    from marketiq.markets.catalog import INSTRUMENTS
    sec = [i["id"] for i in INSTRUMENTS if i["group"] == "sectors" and i["id"] != service.SECTOR_BENCHMARK]
    b = _bdays(30)

    async def go():
        await TEST_DB.price_history.delete_many({})
        docs = [{"instrument_id": service.SECTOR_BENCHMARK, "date": d, "value": 100 + i, "provider": "eodhd"} for i, d in enumerate(b)]
        docs += [{"instrument_id": sec[0], "date": d, "value": 50 + i, "provider": "eodhd"} for i, d in enumerate(b) if d != b[-2]]  # lacks the as-of date
        docs += [{"instrument_id": sec[1], "date": d, "value": 50 + i, "provider": "eodhd"} for i, d in enumerate(b[:-1])]  # sets as-of = b[-2]
        await TEST_DB.price_history.insert_many(docs)
        return await service.sectors(TEST_DB, "1W")
    res = _run(go)
    rows = {r["id"]: r for r in res["rows"]}
    assert rows[sec[1]]["excess_pp"] is not None
    assert rows[sec[0]]["excess_pp"] is None  # different effective end date -> no excess return


def test_equity_large_move_confirmed_kept():
    s = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 80)], adj={D[0]: 99, D[1]: 79.2}))
    assert round(pct(s), 6) == -20 and not s.notes


def test_four_for_three_split_suppressed():
    s = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 75)]))
    assert s == [(D[1], 75)] and s.notes


def test_mon_to_thu_gap_is_not_one_session():
    assert an.missed_weekdays("2026-01-05", "2026-01-08") == 2 and an.missed_weekdays("2026-01-09", "2026-01-12") == 0
    assert an.missed_weekdays("2026-01-09", "2026-01-13") == 1  # weekend + one holiday allowed


def test_master_without_currency_is_unknown():
    from marketiq.api.routers.research import as_instrument, currency_issue
    inst = as_instrument({"_id": "eq:z.us", "name": "Z", "asset_class": "equity", "ticker": "Z"})
    assert inst["currency"] is None and "unknown" in currency_issue(inst, "USD")


def test_portfolio_eligibility_allowlist():
    from marketiq.api.routers.research import as_instrument, kind_issue
    from marketiq.markets.catalog import INSTRUMENT_MAP as M
    for i in ("cmd:wti", "cmd:brent", "cmd:natgas", "cmd:copper", "cry:btc"):
        assert kind_issue(M[i]), i
    gold = [i for i in M if i.startswith("cmd:") and "gold" in i]
    assert all(kind_issue(M[g]) for g in gold)
    gld = as_instrument({"_id": "etf:gld.us", "name": "SPDR Gold Shares", "asset_class": "etf", "ticker": "GLD", "currency": "USD", "security_type": "ETP"})
    assert kind_issue(gld) is None  # commodity ETF is an investable security
    assert kind_issue({"id": "new:x", "name": "X", "kind": "mystery"}) and kind_issue({"id": "idx:x", "name": "X", "kind": None})


def test_existing_spot_commodity_portfolio_disabled():
    SEED["cmd:wti"] = [(d, 70.0) for d in B]
    out = _analytics({"cash_weight": 0, "positions": [{"instrument_id": "cmd:wti", "target_weight": 100}]})
    assert out["performance"] is None and "spot commodity" in out["performance_reason"]


def test_nonpositive_prices_block_portfolio():
    SEED["idx:spx"] = [(d, 0.0 if i == 10 else 100 + i) for i, d in enumerate(B)]
    try:
        out = _analytics({"cash_weight": 0, "positions": [{"instrument_id": "idx:spx", "target_weight": 100}]})
        assert out["performance"] is None and "Zero or negative" in out["performance_reason"]
    finally:
        SEED["idx:spx"] = [(d, 100 + i) for i, d in enumerate(B)]


def test_verified_sessions_vs_ambiguous_gaps():
    adj = an.consecutive_sessions(["2025-01-16", "2025-01-17", "2025-01-21", "2025-01-23"])  # Jan 20 = MLK (verified closure); Jan 22 missing
    assert adj == [False, True, True, False]
    assert an.consecutive_sessions(["1800-01-02", "1800-01-03"]) is None  # outside published calendar -> unverifiable


def test_other_directory_type_rejected():
    from marketiq.api.routers.research import kind_issue
    assert "other" in kind_issue({"id": "oth:x.us", "name": "X", "kind": "equity"})
    assert kind_issue({"id": "eq:x.us", "name": "X", "kind": "equity", "directory": True, "security_type": "Common Stock"}) is None


def test_directory_security_type_must_be_verified():
    from marketiq.api.routers.research import as_instrument, kind_issue
    base = {"name": "X", "asset_class": "equity", "ticker": "X", "currency": "USD", "country": "United States"}
    assert kind_issue(as_instrument({"_id": "eq:x.us", **base, "security_type": "Common Stock"})) is None
    assert kind_issue(as_instrument({"_id": "eq:x.us", **base, "security_type": "ADR"})) is None
    assert kind_issue(as_instrument({"_id": "etf:x.us", **base, "asset_class": "etf", "security_type": "ETP"})) is None
    for t in (None, "", "Equity WRT", "Right", "Unit", "PUBLIC", "Preference"):  # missing, unknown, generic or unsupported
        assert "security type" in kind_issue(as_instrument({"_id": "eq:x.us", **base, "security_type": t}))
    assert kind_issue(as_instrument({"_id": "etf:x.us", **base, "asset_class": "etf"}))  # ETF label alone is not verification
    from marketiq.markets.catalog import INSTRUMENT_MAP
    assert kind_issue(INSTRUMENT_MAP["idx:spx"]) is None and kind_issue(INSTRUMENT_MAP["etf:spy.us"]) is None  # curated catalog unchanged


def test_non_us_sessions_suppress_daily_risk():
    from marketiq.api.routers.research import nyse_issue
    from marketiq.markets.catalog import INSTRUMENTS, INSTRUMENT_MAP
    dax = next(i for i in INSTRUMENTS if i["kind"] == "index" and i.get("country") == "Germany")
    assert nyse_issue([INSTRUMENT_MAP["idx:spx"], INSTRUMENT_MAP["etf:spy.us"]]) is None
    note = nyse_issue([INSTRUMENT_MAP["idx:spx"], dax])
    assert dax["name"] in note
    m = an.risk_metrics([100 + i for i in range(80)], [100 + i for i in range(80)], 0.0001, calendar_issue=note)
    assert m["annualized_volatility_pct"] is None and "beta" not in m and "sharpe" not in m and "tracking_error_pct" not in m
    assert m["cumulative_return_pct"] == pytest.approx(79.0) and "non-US" in m["risk_note"]


def test_directory_venue_must_be_verified_us_session():
    from marketiq.api.routers.research import as_instrument, nyse_issue
    base = {"_id": "eq:x.us", "name": "X", "asset_class": "equity", "ticker": "X", "currency": "USD", "security_type": "Common Stock"}
    assert nyse_issue([as_instrument({**base, "mic": "XNAS"})]) is None
    assert nyse_issue([as_instrument({**base, "mic": "OOTC"})]) and nyse_issue([as_instrument(base)])  # OTC / unknown venue
