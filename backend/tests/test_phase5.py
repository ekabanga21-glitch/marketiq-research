"""Phase 5: XBRL normalization, ratios, bonds, portfolio math, auth. Isolated fixtures only."""
import pytest
from fastapi.testclient import TestClient

from marketiq.research import analytics as an
from marketiq.research.sources import statements


def _fact(start, end, val, filed, form="10-K", fp="FY"):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": form, "fp": fp, "accn": "x"}


FACTS = {"facts": {"us-gaap": {
    "Revenues": {"units": {"USD": [_fact("2024-01-01", "2024-12-31", 100, "2025-02-01"), _fact("2024-01-01", "2024-12-31", 110, "2025-06-01", "10-K/A"),
                                   _fact("2025-01-01", "2025-12-31", 121, "2026-02-01")]}},
    "NetIncomeLoss": {"units": {"USD": [_fact("2024-01-01", "2024-12-31", 10, "2025-02-01"), _fact("2025-01-01", "2025-12-31", 12, "2026-02-01")]}},
    "StockholdersEquity": {"units": {"USD": [_fact(None, "2024-12-31", -5, "2025-02-01"), _fact(None, "2025-12-31", -3, "2026-02-01")]}},
    "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
        _fact("2025-01-01", "2025-03-31", 5, "2025-05-01", "10-Q", "Q1"), _fact("2025-01-01", "2025-06-30", 12, "2025-08-01", "10-Q", "Q2"),
        _fact("2025-01-01", "2025-12-31", 30, "2026-02-01")]}},
}}}
for k in ("StockholdersEquity",):
    for f in FACTS["facts"]["us-gaap"][k]["units"]["USD"]:
        f.pop("start")


def test_statements_restatement_and_missing_not_zero():
    s = statements(FACTS, True, 6)
    assert s["periods"] == ["2024-12-31", "2025-12-31"]
    assert s["metrics"]["revenue"]["2024-12-31"]["value"] == 110  # amended filing wins
    assert "gross_profit" not in s["metrics"]  # missing stays missing (never 0)


def test_quarterly_ytd_derivation():
    from marketiq.research.sources import _derived_quarters
    q = {**_derived_quarters(FACTS["facts"]["us-gaap"]["NetCashProvidedByUsedInOperatingActivities"]["units"]["USD"]),
         "2025-03-31": {"value": 5, "derived": None}}
    assert q["2025-06-30"]["val"] == 7 and q["2025-06-30"]["derived"]
    assert q["2025-03-31"]["value"] == 5 and not q["2025-03-31"]["derived"]


def test_ratios_nm_and_growth():
    r = an.ratios(statements(FACTS, True, 6))
    assert r["2025-12-31"]["roe"] == an.NM  # negative average equity
    assert round(r["2025-12-31"]["revenue_growth"], 6) == 10.0 and round(r["2025-12-31"]["net_margin"], 4) == round(12 / 121 * 100, 4)
    assert an.ratios(statements(FACTS, True, 6), sic="6022")["2025-12-31"]["current_ratio"] == "N/A for industry"


def test_bond_known_values():
    b = an.bond_analytics(100, 5, 1, 5, ytm=5)
    assert b["price"] == pytest.approx(100, abs=1e-9) and b["macaulay_duration"] == pytest.approx(4.5460, abs=1e-4)
    assert b["modified_duration"] == pytest.approx(4.3295, abs=1e-4)
    assert an.bond_analytics(100, 6, 2, 10, ytm=5)["price"] == pytest.approx(107.7946, abs=1e-4)
    assert an.bond_analytics(100, 6, 2, 10, price=107.7946)["ytm_pct"] == pytest.approx(5.0, abs=1e-4)
    assert an.bond_analytics(1000, 0, 1, 2, ytm=10)["price"] == pytest.approx(1000 / 1.21, abs=1e-6)


def test_buy_and_hold_and_risk():
    a = [(f"2026-01-{d:02d}", 100 + d) for d in range(1, 11)]
    b = [(f"2026-01-{d:02d}", 50.0) for d in range(1, 11) if d != 5]
    bh = an.buy_and_hold({"a": a, "b": b}, {"a": 60, "b": 30}, 10, 1000)
    assert "2026-01-05" not in bh["dates"] and bh["values"][0] == pytest.approx(1000)
    assert an.max_drawdown([100, 120, 90, 130]) == pytest.approx(-25.0)


def test_research_endpoints_require_auth():
    from server import app
    c = TestClient(app)
    for m, path in (("get", "/api/assets/search?q=a"), ("get", "/api/assets/eq:aapl.us"), ("post", "/api/assets/directory/refresh"), ("get", "/api/watchlists"),
                    ("get", "/api/portfolios"), ("post", "/api/bonds/analyze")):
        assert getattr(c, m)(path).status_code == 401, path
