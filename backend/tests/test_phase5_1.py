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
    assert round(pct(clean_series("eq:x.us", rows([(D[0], 100), (D[1], 120)]))), 10) == 20
    assert round(pct(clean_series("eq:x.us", rows([(D[0], 100), (D[1], 80)]))), 10) == -20
    assert pct(clean_series("eq:x.us", rows([(D[0], 100), (D[1], 100)]))) == 0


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
    assert s == [(D[2], 51)] and "withheld" in s.notes[0]
    # 3:2 split detected
    assert clean_series("eq:x.us", rows([(D[0], 120), (D[1], 80)])) == [(D[1], 80)]
    # genuine -50% confirmed by adjusted close -> loss kept
    g = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 50)], adj={D[0]: 100, D[1]: 50}))
    assert round(pct(g), 6) == -50 and not g.notes


def test_unconfirmed_split_withholds_prior_history():
    s = clean_series("eq:x.us", rows([(D[0], 100), (D[1], 100), (D[2], 50), (D[3], 51)]))
    assert s == [(D[2], 50), (D[3], 51)] and "withheld" in s.notes[0]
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
