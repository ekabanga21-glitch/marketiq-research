"""Data-source registry: documented coverage, freshness, limits, licensing and cost.

Facts verified December 2026; re-verify on the provider's own pages before enabling collection.
"""
from typing import Optional

from pydantic import BaseModel


class ProviderDefinition(BaseModel):
    id: str
    name: str
    category: str
    coverage: str
    regions: str
    freshness: str
    rate_limit: str
    default_daily_request_limit: int
    licensing: str
    deployment_notes: str
    cost: str
    key_env: Optional[str]
    key_label: str
    planned_phase: int
    approved: bool
    approval_note: str
    docs_url: str
    last_verified: str = "2026-12"


PROVIDERS: list[ProviderDefinition] = [
    ProviderDefinition(
        id="finnhub", name="Finnhub", category="News · Quotes · Calendars",
        coverage="Company & general market news (general, forex, crypto, merger categories), US stock quotes, earnings and IPO calendars, basic company profiles. Many datasets (historical candles, standardized financials, most international data) are premium.",
        regions="Primarily US on the free tier", freshness="Quotes real-time or delayed depending on exchange licensing; news near real-time",
        rate_limit="60 calls/min; 30 calls/s burst (all plans)", default_daily_request_limit=2000,
        licensing="Free tier for personal use; redistribution/commercial use requires a paid plan",
        deployment_notes="Private single-user deployment; confirm terms before enabling", cost="$0 (free tier)",
        key_env="FINNHUB_API_KEY", key_label="Finnhub API key", planned_phase=2, approved=True,
        approval_note="Approved by owner for initial phases", docs_url="https://finnhub.io/docs/api",
    ),
    ProviderDefinition(
        id="official_rss", name="Official releases (RSS)", category="Central banks · Statistics · Regulators",
        coverage="Press releases from the Federal Reserve Board, European Central Bank, Bank of England, U.S. BLS and U.S. SEC (headline, publisher summary, link)",
        regions="United States, Euro area, United Kingdom", freshness="As published by each institution; polled at the collection interval",
        rate_limit="Public feeds; HTTP caching (ETag/Last-Modified) and one request per feed per run", default_daily_request_limit=500,
        licensing="Public-sector publications; links and short excerpts with attribution to the publishing institution",
        deployment_notes="No key. SEC requires a declared User-Agent with contact email", cost="$0",
        key_env=None, key_label="No key required", planned_phase=2, approved=True,
        approval_note="Free official sources (Phase 2)", docs_url="https://www.federalreserve.gov/feeds/feeds.htm",
    ),
    ProviderDefinition(
        id="alpha_vantage", name="Alpha Vantage", category="Supplementary EOD prices",
        coverage="Verified 2026-12-02 (free key): GLOBAL_QUOTE and TIME_SERIES_DAILY (compact, ~100 days, unadjusted). Used only for global ETF proxies (ACWI, EFA, EEM). Adjusted series, full history and precious-metal rates not available on this key.",
        regions="US-listed ETFs used here", freshness="End-of-day",
        rate_limit="25 requests/day (~5/min)", default_daily_request_limit=20,
        licensing="Free key; Alpha Vantage terms — personal, non-commercial use; no redistribution",
        deployment_notes="Fills a quota gap left by EODHD's 20 requests/day; 3 requests/day", cost="$0 (free tier)",
        key_env="ALPHA_VANTAGE_API_KEY", key_label="Alpha Vantage API key", planned_phase=4, approved=True,
        approval_note="Approved by owner for initial phases", docs_url="https://www.alphavantage.co/documentation/",
    ),
    ProviderDefinition(
        id="fred", name="FRED (St. Louis Fed)", category="Macroeconomic series",
        coverage="Verified 2026-12-02: ~100 curated series — US indices (S&P 500, Nasdaq 100, DJIA; licensed ~10-year history), Treasury yields, TIPS, breakevens, ICE BofA credit spreads, VIX, EIA oil/gas spot, Fed H.10 FX, broad dollar index, Coinbase BTC/ETH, US macro, selected international rates/unemployment; FRED release calendar (dates only)",
        regions="US-centric; selected international", freshness="Per-series schedule; latest vintage only (no historical vintages stored)",
        rate_limit="120 requests/min", default_daily_request_limit=1500,
        licensing="Free API key for non-commercial use under FRED terms; some series (S&P/Dow Jones, ICE BofA, CBOE) are third-party copyrighted — private research display only, no redistribution",
        deployment_notes="Private single-user research use; attribution shown per series", cost="$0",
        key_env="FRED_API_KEY", key_label="FRED API key", planned_phase=4, approved=True,
        approval_note="Approved by owner for initial phases", docs_url="https://fred.stlouisfed.org/docs/api/fred/",
    ),
    ProviderDefinition(
        id="sec_edgar", name="SEC EDGAR", category="Regulatory filings",
        coverage="US issuer filings (10-K, 10-Q, 8-K, Form 4, 13F) and XBRL company facts",
        regions="US-listed issuers", freshness="Filings available shortly after acceptance",
        rate_limit="10 requests/s; declared User-Agent with contact email required", default_daily_request_limit=5000,
        licensing="US government public data", deployment_notes="No API key; requires a contact User-Agent string",
        cost="$0", key_env="SEC_USER_AGENT", key_label="Contact User-Agent (e.g. 'MarketIQ you@example.com')",
        planned_phase=6, approved=True, approval_note="Approved by owner for initial phases",
        docs_url="https://www.sec.gov/search-filings/edgar-application-programming-interfaces",
    ),
    ProviderDefinition(
        id="openai", name="OpenAI (owner's own key)", category="AI analysis",
        coverage="Structured news analysis, briefings, research assistant", regions="n/a",
        freshness="n/a (analysis of stored data only)", rate_limit="Governed by daily AI limit and monthly budget",
        default_daily_request_limit=150, licensing="Usage-based billing",
        deployment_notes="Paid requests only after owner approval of model, prices and limits (Settings → AI engine); key stored server-side only",
        cost="Usage-based; app-side caps default $0.25/day and $5/month", key_env="OPENAI_API_KEY", key_label="OpenAI API key", planned_phase=3, approved=True,
        approval_note="Approved by owner", docs_url="https://platform.openai.com/docs",
    ),
    ProviderDefinition(
        id="us_treasury", name="US Treasury (Fiscal Data & yield curve)", category="Rates · Fiscal",
        coverage="Daily Treasury par yield curve rates, auctions, debt and fiscal statements",
        regions="US", freshness="Daily (end-of-day)", rate_limit="No published hard limit; be conservative",
        default_daily_request_limit=200, licensing="US government public data", deployment_notes="No key required",
        cost="$0", key_env=None, key_label="No key required", planned_phase=4, approved=False,
        approval_note="Free, no key — awaiting owner approval", docs_url="https://fiscaldata.treasury.gov/api-documentation/",
    ),
    ProviderDefinition(
        id="bls", name="BLS (Bureau of Labor Statistics)", category="Labor · Prices",
        coverage="CPI, employment, payrolls, wages, PPI", regions="US", freshness="Per release schedule",
        rate_limit="v2: 500 queries/day with free registration key", default_daily_request_limit=400,
        licensing="US government public data", deployment_notes="Free registration key", cost="$0",
        key_env="BLS_API_KEY", key_label="BLS registration key", planned_phase=4, approved=False,
        approval_note="Free — awaiting owner approval", docs_url="https://www.bls.gov/developers/",
    ),
    ProviderDefinition(
        id="bea", name="BEA (Bureau of Economic Analysis)", category="National accounts",
        coverage="GDP, PCE, personal income, trade", regions="US", freshness="Per release schedule",
        rate_limit="100 requests/min; 100 MB/min", default_daily_request_limit=400,
        licensing="US government public data", deployment_notes="Free registration key", cost="$0",
        key_env="BEA_API_KEY", key_label="BEA user ID", planned_phase=4, approved=False,
        approval_note="Free — awaiting owner approval", docs_url="https://apps.bea.gov/api/",
    ),
    ProviderDefinition(
        id="eodhd", name="EODHD", category="Historical prices · Indices · FX",
        coverage="Verified 2026-12-02: FREE plan — end-of-day only, history limited to the last 1 year, 20 API requests/day. Indices (.INDX), US ETFs with adjusted close, forex. Economic calendar, intraday, fundamentals and bulk endpoints NOT available (HTTP 403).",
        regions="Global exchanges (end-of-day)", freshness="End-of-day",
        rate_limit="20 requests/day (free plan)", default_daily_request_limit=18,
        licensing="Free plan for personal use per EODHD terms; no redistribution",
        deployment_notes="27 instruments rotated within the 18/day app cap (oldest first); upgrade only with owner approval", cost="$0 (free plan)",
        key_env="EODHD_API_KEY", key_label="EODHD API token", planned_phase=4, approved=True,
        approval_note="Owner's existing free plan", docs_url="https://eodhd.com/financial-apis/",
    ),
    ProviderDefinition(
        id="imf", name="IMF World Economic Outlook (DataMapper)", category="Official forecasts",
        coverage="Real GDP growth, inflation and unemployment by country and aggregate, historical values and IMF projections (annual)",
        regions="Global", freshness="Updated with each WEO edition (April/October)", rate_limit="Public API; 3 requests per weekly run",
        default_daily_request_limit=30, licensing="IMF data — free use with attribution (IMF copyright and usage terms)",
        deployment_notes="No key. Edition label is not supplied by the API; retrieval date recorded as vintage", cost="$0",
        key_env=None, key_label="No key required", planned_phase=4, approved=True,
        approval_note="Free official source (Phase 4)", docs_url="https://www.imf.org/external/datamapper/api/help",
    ),
    ProviderDefinition(
        id="newsapi", name="NewsAPI", category="General news",
        coverage="Headlines and descriptions from many publishers", regions="Global",
        freshness="Free tier delayed 24h", rate_limit="Free: 100 requests/day (development only)",
        default_daily_request_limit=0, licensing="Free Developer plan prohibits production/deployed use",
        deployment_notes="Paid Business plan (~$449/month) needed for deployed use — exceeds budget",
        cost="~$449/month for deployed use", key_env="NEWSAPI_API_KEY", key_label="NewsAPI key",
        planned_phase=2, approved=False, approval_note="Not approved: licensing/cost incompatible with budget",
        docs_url="https://newsapi.org/pricing",
    ),
]

PROVIDER_MAP = {p.id: p for p in PROVIDERS}
