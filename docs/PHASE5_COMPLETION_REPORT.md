# Phase 5 Completion Report — Asset Research & Portfolio Intelligence (v0.5.0, 2026-12-02)

## Implemented
- **Asset Explorer** (`/assets`): cached US instrument directory (31,400 instruments from SEC `company_tickers_exchange` + Finnhub US symbol list; stable ids `eq:aapl.us`, `etf:spy.us`; CIK, FIGI, MIC kept) plus the Phase 4 benchmark universe; debounced local search (no provider calls), asset-class filter, explicit **Load data / Refresh data** per asset; side-by-side comparison of up to 4 instruments; plain-vanilla bond calculator.
- **Asset profile**: overview (Finnhub profile + SEC submissions), annual and quarterly financial statements from SEC XBRL (28 mapped line items, latest-filed value per period so amendments win, standalone quarters derived from year-to-date facts and flagged, missing values never zero, concept/form/accession on hover), calculated ratios (documented formulas, NM for unsuitable denominators, N/A for banks/insurers/REITs by SIC), simplified valuation (methodology shown), performance chart (Phase 4 chart reused), EPS consensus vs actual and upcoming earnings (Finnhub), SEC filing references with links, stored company news, owner research assumptions (separate category), ETF manual verified data (single entry + CSV import with validation and provenance).
- **Watchlists** (`/watchlists`): multiple named lists, high/normal/low priority, add/remove (duplicates rejected), tags, notes, research status, filters, cached price/1D change/status/news count/next earnings. Soft delete.
- **Company news**: watchlist equities → Finnhub `company-news` → existing Phase 2 ingestion (dedup, grouping, classification); new market job every 3 h, high-priority lists first, max 25 symbols/run.
- **Model portfolios** (`/portfolios`): create/edit/duplicate/delete; weights validated (never normalized); allocation by asset class/sector/country/currency incl. cash; largest positions, HHI, drift (when current values entered); hypothetical buy-and-hold simulation on common dates (≥60 observations), volatility, max drawdown, Sharpe (3M T-bill), beta, correlation, tracking error, information ratio; hypothetical scenario shocks by asset class.
- **Bond analytics**: price ⇄ YTM (bisection, convergence-checked), current yield, Macaulay/modified duration, convexity, DV01, cash flows, ±200 bp sensitivity, simple maturity-matched spread vs the Phase 4 Treasury curve (labelled not OAS).
- **Overview**: Watchlist Developments widget (instruments, news counts, upcoming earnings, portfolio count).

## Reused
Phase 4 instrument shape, price store, `instrument_row`, history/compare charts and return calculations; ProviderAdapter (retries, usage tracking, allowance); Phase 2 `store_item` news pipeline; market collection job + lock + cron; audit log; owner auth; design system.

## Provider coverage matrix
| Data | Status | Source |
|---|---|---|
| US instrument directory (equities, ETFs) | Operational (live) | SEC + Finnhub |
| Non-US instrument discovery | Unavailable (no authorized directory on current plans) | — |
| US financial statements (10-K/10-Q XBRL) | Operational (live, e.g. AAPL 6 years / 8 quarters) | SEC EDGAR |
| Company profile, market cap | Operational | Finnhub profile2 |
| Equity price history | Operational on demand (~100 days, unadjusted) | Alpha Vantage (4 requests/day reserved for Phase 4) |
| Intraday quote | Operational | Finnhub |
| EPS estimate vs actual (last 4 quarters), upcoming EPS/revenue estimates | Operational | Finnhub (free) |
| Analyst count, high/low, EBITDA/FCF estimates, revision history | **Unavailable** (Finnhub `eps-estimate` → 403) | — |
| Dividends, splits, corporate actions | **Unavailable** (Finnhub `dividend2` → 403; EODHD quota reserved) | — |
| ETF profile, holdings, exposures, NAV, yields | **Unavailable via API** (Finnhub `etf/profile` → 403) — owner-entered verified data supported | Manual |
| Individual bond data | Unavailable — owner-entered terms only | Manual |
| Company news (watchlist) | Operational (live: AAPL 248 articles) | Finnhub |

## Quota protection
EODHD is not used by Phase 5 (Phase 4 rotation keeps its 18/day). Alpha Vantage research loads stop when fewer than 4 daily requests remain. SEC: 0.2 s spacing (<10 req/s) and a declared User-Agent with the owner contact. Finnhub calls only on explicit loads and the 3-hourly company-news job.

## Tests
Backend pytest **64 passed, 0 failed** (Phase 5: restatement handling, missing ≠ zero, YTD quarter derivation, NM ratios and financial-industry suppression, bond reference values (5y 5% par → price 100, Macaulay 4.5460; 10y 6% s.a. at 5% → 107.7946 and inverse), buy-and-hold common dates, max drawdown, auth on new endpoints). Live: directory, AAPL SEC statements/ratios/valuation, Finnhub profile/earnings/calendar/quote, Alpha Vantage history, company news, watchlist and portfolio API flows (test records soft-deleted).

## External requests (this phase)
SEC ≈ 6 · Finnhub ≈ 15 (incl. 7 endpoint checks) · Alpha Vantage 2 · OpenAI 0 · EODHD 0. Cost $0.

## Known limitations
Valuation uses latest fiscal year (not TTM) and a simplified EV (no preferred/NCI/leases). TTM not shown. Non-US issuers lack statements. ETF look-through unavailable. Performance uses price returns only; benchmark metrics need overlapping benchmark history (SPY fills via the EODHD rotation). Licensing: SEC data is public; Finnhub and Alpha Vantage free tiers are personal non-commercial use — not provider-confirmed for this deployment.

## Outstanding from earlier phases
Phase 3 live OpenAI validation (owner credits) — pending. Phase 4: economic consensus unavailable; calendar does not reconcile rescheduled dates; sector/gold/silver history filling via rotation.

## Manual verification
1. Asset Explorer → search "Apple" → open → Load data → Financial statements / Ratios & valuation / Filings.
2. Add to a watchlist → Watchlists → Collect company news.
3. Model Portfolios → New → `eq:aapl.us=60` and `idx:spx=40` → analytics.
4. Asset Explorer → Bond calculator → defaults → Calculate.
