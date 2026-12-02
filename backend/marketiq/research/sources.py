"""SEC EDGAR + Finnhub research adapters, instrument directory and XBRL statement normalization."""
import asyncio
from datetime import date, datetime, timedelta, timezone

import httpx

from marketiq.core.db import assert_external_allowed

from marketiq.core.models import utcnow
from marketiq.providers.base import ProviderAdapter

D, I = "duration", "instant"
# metric: (statement, kind, unit, [us-gaap concepts in priority order])
CONCEPTS = {
    "revenue": ("income", D, "USD", ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"]),
    "cost_of_revenue": ("income", D, "USD", ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"]),
    "gross_profit": ("income", D, "USD", ["GrossProfit"]),
    "operating_expenses": ("income", D, "USD", ["OperatingExpenses", "CostsAndExpenses"]),
    "operating_income": ("income", D, "USD", ["OperatingIncomeLoss"]),
    "interest_expense": ("income", D, "USD", ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"]),
    "pretax_income": ("income", D, "USD", ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                                           "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"]),
    "income_tax": ("income", D, "USD", ["IncomeTaxExpenseBenefit"]),
    "net_income": ("income", D, "USD", ["NetIncomeLoss"]),
    "eps_basic": ("income", D, "USD/shares", ["EarningsPerShareBasic"]),
    "eps_diluted": ("income", D, "USD/shares", ["EarningsPerShareDiluted"]),
    "shares_basic": ("income", D, "shares", ["WeightedAverageNumberOfSharesOutstandingBasic"]),
    "shares_diluted": ("income", D, "shares", ["WeightedAverageNumberOfDilutedSharesOutstanding"]),
    "cash": ("balance", I, "USD", ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"]),
    "current_assets": ("balance", I, "USD", ["AssetsCurrent"]),
    "total_assets": ("balance", I, "USD", ["Assets"]),
    "current_liabilities": ("balance", I, "USD", ["LiabilitiesCurrent"]),
    "short_term_debt": ("balance", I, "USD", ["DebtCurrent", "LongTermDebtCurrent", "ShortTermBorrowings"]),
    "long_term_debt": ("balance", I, "USD", ["LongTermDebtNoncurrent", "LongTermDebt"]),
    "total_liabilities": ("balance", I, "USD", ["Liabilities"]),
    "equity": ("balance", I, "USD", ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]),
    "operating_cash_flow": ("cash_flow", D, "USD", ["NetCashProvidedByUsedInOperatingActivities"]),
    "investing_cash_flow": ("cash_flow", D, "USD", ["NetCashProvidedByUsedInInvestingActivities"]),
    "financing_cash_flow": ("cash_flow", D, "USD", ["NetCashProvidedByUsedInFinancingActivities"]),
    "capex": ("cash_flow", D, "USD", ["PaymentsToAcquirePropertyPlantAndEquipment"]),
    "depreciation_amortization": ("cash_flow", D, "USD", ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"]),
    "dividends_paid": ("cash_flow", D, "USD", ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"]),
    "share_repurchases": ("cash_flow", D, "USD", ["PaymentsForRepurchaseOfCommonStock"]),
}
ANNUAL_FORMS, QUARTER_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F"}, {"10-Q", "10-Q/A"}


def _days(f):
    return (date.fromisoformat(f["end"]) - date.fromisoformat(f["start"])).days if f.get("start") else None


def _pick(facts: list[dict], kind: str, annual: bool) -> dict:
    """Latest-filed fact per period (restatements win). Returns {end or (start,end): fact}."""
    out = {}
    for f in facts:
        if kind == D:
            d = _days(f)
            ok = d is not None and ((330 <= d <= 380) if annual else (80 <= d <= 100))
            if not ok:
                continue
        elif (f.get("form") not in (ANNUAL_FORMS if annual else ANNUAL_FORMS | QUARTER_FORMS)) or (annual and f.get("fp") != "FY"):
            continue
        k = f["end"]
        if k not in out or f["filed"] > out[k]["filed"]:
            out[k] = f
    return out


NON_ADDITIVE = {"eps_basic", "eps_diluted", "shares_basic", "shares_diluted"}


def _derived_quarters(facts: list[dict]) -> dict:
    """Standalone quarter = YTD(end) − YTD(previous end) sharing the same fiscal-year start (cash-flow style reporting)."""
    by_start: dict = {}
    for f in facts:
        if f.get("start") and 80 <= (_days(f) or 0) <= 380:
            cur = by_start.setdefault(f["start"], {})
            if f["end"] not in cur or f["filed"] > cur[f["end"]]["filed"]:
                cur[f["end"]] = f
    out = {}
    for start, ends in by_start.items():
        seq = sorted(ends.values(), key=lambda x: x["end"])
        for prev, cur in zip(seq, seq[1:]):
            if 80 <= (date.fromisoformat(cur["end"]) - date.fromisoformat(prev["end"])).days <= 100:
                out[cur["end"]] = {**cur, "val": cur["val"] - prev["val"], "derived": f"{cur['end']} YTD − {prev['end']} YTD"}
    return out


def statements(companyfacts: dict, annual: bool, limit: int) -> dict:
    gaap = (companyfacts.get("facts") or {}).get("us-gaap", {})
    metrics, ends = {}, set()
    for m, (stmt, kind, unit, concepts) in CONCEPTS.items():
        for c in concepts:
            facts = ((gaap.get(c) or {}).get("units") or {}).get(unit)
            if not facts:
                continue
            picked = _pick(facts, kind, annual)
            if not annual and kind == D and m not in NON_ADDITIVE:
                picked = {**_derived_quarters(facts), **picked}
            for e, f in picked.items():  # higher-priority concept wins per period; others fill periods it lacks
                metrics.setdefault(m, {}).setdefault(e, {"value": f["val"], "concept": c, "accn": f.get("accn"), "form": f.get("form"),
                                                         "filed": f.get("filed"), "start": f.get("start"), "derived": f.get("derived")})
            ends |= set(picked)
    periods = sorted(ends)[-limit:]
    # only keep period ends supported by a core income or balance metric (avoids stray partial periods)
    core = set(metrics.get("revenue", {})) | set(metrics.get("net_income", {})) | set(metrics.get("total_assets", {}))
    periods = [p for p in periods if p in core][-limit:]
    return {"periods": periods, "metrics": {m: {p: v.get(p) for p in periods} for m, v in metrics.items()},
            "statement_of": {m: CONCEPTS[m][0] for m in CONCEPTS}, "unit_of": {m: CONCEPTS[m][2] for m in CONCEPTS}}


def shares_outstanding(companyfacts: dict) -> dict | None:
    facts = (((companyfacts.get("facts") or {}).get("dei", {}).get("EntityCommonStockSharesOutstanding") or {}).get("units") or {}).get("shares") or []
    if not facts:
        return None
    f = max(facts, key=lambda x: (x["end"], x["filed"]))
    return {"value": f["val"], "as_of": f["end"], "filed": f["filed"], "accn": f.get("accn"), "concept": "dei:EntityCommonStockSharesOutstanding"}


async def sec_user_agent(db) -> str:
    owner = await db.owner_identity.find_one({}) or {}
    return f"MarketIQ private research {owner.get('email') or 'owner'}"


class SecAdapter(ProviderAdapter):
    provider_id, base_url, max_retries = "sec_edgar", "https://data.sec.gov", 1

    def __init__(self, db, user_agent: str, transport=None):
        super().__init__(db, transport)
        self.ua = user_agent

    def default_headers(self):
        return {"User-Agent": self.ua, "Accept-Encoding": "gzip, deflate"}

    async def _json(self, path, op):
        await asyncio.sleep(0.2)  # well under SEC's 10 requests/second fair-access limit
        r = await self.request(path, None, op)
        if not r.is_success:
            raise ValueError(f"SEC HTTP {r.status_code}")
        return r.json()

    async def submissions(self, cik: int):
        return await self._json(f"/submissions/CIK{cik:010d}.json", "submissions")

    async def companyfacts(self, cik: int):
        return await self._json(f"/api/xbrl/companyfacts/CIK{cik:010d}.json", "companyfacts")

    async def tickers(self):
        r = await self.request("https://www.sec.gov/files/company_tickers_exchange.json", None, "company_tickers")
        if not r.is_success:
            raise ValueError(f"SEC HTTP {r.status_code}")
        return r.json()["data"]


class FinnhubResearch(ProviderAdapter):
    provider_id, base_url, max_retries = "finnhub", "https://finnhub.io/api/v1", 1

    def default_headers(self):
        import os
        return {"X-Finnhub-Token": os.environ["FINNHUB_API_KEY"]}

    async def symbols_us(self) -> list[dict]:
        r = await self.request("/stock/symbol", {"exchange": "US"}, "symbol_directory")
        if r.status_code in (301, 302) and r.headers.get("location"):
            assert_external_allowed()
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as c:
                r = await c.get(r.headers["location"])
        if not r.is_success:
            raise ValueError(f"Finnhub HTTP {r.status_code}")
        return r.json()

    async def profile(self, symbol):
        return await self.get_json("/stock/profile2", {"symbol": symbol}, operation="profile")

    async def earnings(self, symbol):
        return await self.get_json("/stock/earnings", {"symbol": symbol}, operation="earnings_surprises")

    async def earnings_calendar(self, symbol):
        today = date.today()
        return (await self.get_json("/calendar/earnings", {"symbol": symbol, "from": (today - timedelta(days=30)).isoformat(),
                                                           "to": (today + timedelta(days=120)).isoformat()}, operation="earnings_calendar")).get("earningsCalendar") or []

    async def company_news(self, symbol, days: int = 7):
        today = date.today()
        return await self.get_json("/company-news", {"symbol": symbol, "from": (today - timedelta(days=days)).isoformat(), "to": today.isoformat()},
                                   operation="news:company")


def ts(epoch) -> datetime:
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc)


def now_iso() -> str:
    return utcnow().isoformat()
