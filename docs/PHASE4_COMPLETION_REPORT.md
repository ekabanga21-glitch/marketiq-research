# Phase 4 Completion Report — Global Markets, Sectors, Macro, Calendar & Forecasts (v0.4.0, 2026-12-02)

## Implemented
- **Normalized data layer**: stable instrument ids (`idx:spx`, `etf:xlk.us`, `ust:10` …) with provider codes kept separately; `price_history` (instrument, date, unadjusted close used for price returns, adjusted close stored only, provider, retrieval time), `quotes`, `econ_series` (FRED metadata: units, frequency, SA, release), `econ_observations` (observation date, first-publication date `realtime_start`, retrieval time, superseded values kept in `revisions`), `econ_calendar`, `econ_forecasts` (vintage + revision history), `collection_state` (per target last success / last error / unavailable flag).
- **Collection** (`.emergent/crons.yml` every 30 min → `/api/jobs/collect-markets`; manual "Collect now"): quotes 30 min (only while NYSE is open), history daily, macro 12 h, calendar daily, forecasts weekly. Incremental windows, FRED throttled under 120/min, EODHD rotated within an 18/day cap (never-collected first, then oldest, then priority), bounded retries, shared job lock, partial-failure handling, previously stored data never removed, secrets redacted from all stored errors. Page loads never call providers.
- **Markets page**: Overview / Equities / Fixed Income / Commodities / FX / Volatility / Digital Assets; latest value, 1D/1W/1M/YTD/1Y change (bp for yields/spreads), unit, currency, base/quote currency, source, as-of date, retrieval time, status badge, proxy badge; history chart 1D–5Y (periods without enough stored history disabled), multi-instrument comparison rebased to 100 on common dates only.
- **Sectors page**: 11 Select Sector SPDR proxies vs SPY on a common as-of date; heatmap, ranked table, absolute and excess (pp) returns, prior-period rank change, sector-vs-SPY chart, related stored news and cached themes (no AI calls).
- **Macroeconomics page**: 50 curated FRED indicators across all 11 categories with country/category filters, latest/previous/change/exact-date Y/Y, frequency, units, SA, observation/publication/retrieval dates, chart (1–25 years); Treasury curve (latest vs 1W/1M/1Y on all-tenor dates, bp changes), 10Y−2Y and 10Y−3M spreads + history, real yields, breakevens, IG/HY OAS; IMF forecasts table (projections vs historical clearly marked).
- **Calendar page**: today / tomorrow / this week / next week / past 2 weeks / next 60 days; region, category, importance, status filters; released results with reference period, actual and previous from FRED vintages; consensus and surprise shown as Unavailable.
- **Overview**: Global Equity Indices, Treasury Yields, Commodities, Currencies, Volatility, Sector Performance, Market Performance Charts, Important Economic Releases and Upcoming Catalysts now show stored data (layout, visibility, Top Stories, Themes, market-hours strip untouched).
- **Data Sources**: verified plan facts per provider, last successful collection and last error.

## Reused
Provider registry/configs, `ProviderAdapter` (retries, allowance, usage tracking), budget guard, job locks, cron webhook pattern, audit log, data-status legend (+ Unavailable, Estimated, Forecast), StatusPill/ProxyBadge, Overview widget framework, recharts, owner auth.

## Credential verification (no secrets shown)
| Provider | Key | Verified plan / access |
|---|---|---|
| FRED | ✅ valid | Free key; all 101 tested series reachable; 120 req/min (403 when exceeded — throttling added) |
| EODHD | ✅ valid | **Free plan: EOD only, 1-year history, 20 requests/day**; economic calendar, intraday, fundamentals, bulk → 403 |
| Alpha Vantage | ✅ valid | Free: GLOBAL_QUOTE, TIME_SERIES_DAILY compact (~100 days, unadjusted), ~1 req/s burst; precious-metal FX call rejected |
| Finnhub (reused) | ✅ valid | Free: US quotes OK; economic calendar → 403 |
| IMF DataMapper | n/a (public) | WEO indicators for all countries |

## Provider coverage matrix
| Data | Status | Source |
|---|---|---|
| S&P 500, Nasdaq 100, DJIA (actual indices, ~10y) | Operational | FRED |
| STOXX 600, DAX, CAC 40, Nikkei, Hang Seng, Shanghai, KOSPI, TSX, ASX 200, Nifty 50, Ibovespa (1 year) | Operational | EODHD |
| Russell 2000, FTSE 100 | **Unavailable** (EODHD free returned no rows) | — |
| Global / developed / EM equities (ACWI, EFA, EEM proxies, ~100 days) | Operational (proxy) | Alpha Vantage |
| Frontier markets | Unavailable (no authorized source) | — |
| Treasury 1M–30Y, TIPS 10Y, 10Y breakeven, IG/HY OAS | Operational | FRED |
| International government bond yields | Unavailable on current plans | — |
| WTI, Brent, Henry Hub (spot), copper (monthly) | Operational | FRED |
| Gold, silver spot | **Pending** — queued in EODHD rotation (quota used today) | EODHD |
| Futures / continuous contracts / commodity indices | Unavailable | — |
| EUR, GBP, JPY, CHF, CAD, AUD, CNY vs USD; broad dollar index (DXY proxy) | Operational (H.10 ~1-week lag) | FRED |
| VIX, VXEEM, OVX (actual indices) | Operational | FRED |
| Bitcoin, Ethereum | Operational | FRED (Coinbase) |
| 11 GICS sector ETFs + SPY (unadjusted price returns, 1 year) | **Pending first collection** (rotation; ~1–2 days to fill within quota) | EODHD |
| Intraday ETF quotes | Implemented; runs only during NYSE hours — live verified via one quote call | Finnhub |
| US macro (50 series, all 11 categories) | Operational | FRED |
| International macro (ECB rate, EA HICP/GDP, UK/JP/CA/DE unemployment, GB/JP/AU/IN/BR policy-rate proxies) | Operational | FRED |
| Economic calendar (dates, status, actual/previous) | Operational — dates only, no time of day | FRED |
| Economic consensus & surprises | **Unavailable** — model, calculation and UI built; no authorized provider | — |
| Official forecasts (GDP, inflation, unemployment; 11 economies + World/AE/EMDE) | Operational | IMF WEO |
| OECD / World Bank / central-bank forecasts | Not integrated (IMF covers the priority set) | — |

## Tests
- Backend pytest: **57 passed, 0 failed** (Phase 4: % and bp changes, period availability and gaps, date alignment without forward fill, normalization, same-date spreads, exact-date Y/Y, surprise comparability, release status never assumed, proxy labelling, secret redaction, FRED missing-value validation, EODHD quota rotation + failure keeps stored data, auth on all new endpoints). Fixtures are isolated test databases only.
- Live verified: FRED, EODHD (13 indices), Alpha Vantage (3 ETFs), IMF, FRED calendar, Finnhub quote. Implemented but not yet live-observed: Finnhub quote collection during market hours, sector ETF and gold/silver history (quota rotation).

## External requests (this phase)
FRED ≈ 460 (incl. 101 metadata checks; 39 rate-limit 403s during the first burst, since fixed) · EODHD 18 (daily cap) · Alpha Vantage 7 · Finnhub 2 verification (+ existing news) · IMF 5 · **OpenAI 0**. All $0 — free plans; no subscription purchased or upgraded.

## Known limitations
- EODHD free plan: 1-year depth, 20 calls/day → 27 instruments refresh about every 1.5 days; 3Y/5Y periods available only for FRED series. Sector data fills over the next 1–2 scheduled days.
- Alpha Vantage ETF history starts ~100 trading days ago (unadjusted close).
- FRED stores the latest vintage only; earlier vintages are not reconstructed. FX (H.10) lags about one week.
- Calendar has no time of day, no postponed/cancelled flags, US-centric coverage; consensus unavailable.
- IMF API does not state the WEO edition; vintage = first retrieval date.
- No common-currency conversion of returns in this phase (local-currency price returns, disclosed).
- Licensing: FRED third-party series (S&P, ICE BofA, CBOE) and Finnhub/EODHD/Alpha Vantage free tiers are limited to personal, non-commercial use without redistribution. Private single-user display is assumed compatible but is **not** confirmed by the providers — please review their terms.

## Critical outstanding issues
None blocking. Phase 3 live OpenAI validation remains pending (insufficient OpenAI credits) — unchanged.

## Required owner configuration
None. Optional: an EODHD paid plan would provide full history and more requests (owner decision; not purchased).

## Manual verification
1. Markets → Equities: values, sources, proxy badges on ACWI/EFA/EEM; click rows to compare (rebased to 100).
2. Macroeconomics → Yield curve & credit: curve, bp changes, 10Y−2Y / 10Y−3M.
3. Macroeconomics → Official forecasts: IMF projections in violet.
4. Calendar → Past 2 weeks: released GDP/PCE results with actual and previous values; consensus shows Unavailable.
5. Sectors: populated after the next scheduled EODHD runs.
