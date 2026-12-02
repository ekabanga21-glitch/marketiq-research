# Phase 5.1 Correction Report — final targeted pass (2026-12-02)

**Status: ACCEPTED — v0.5.1. Phase 5 complete.** All critical corrections are implemented and verified, including the final spot-commodity correction (section 8).

## 1. Test-account quota isolation
**Root cause.** The preview QA identity was confined to the sandbox database, but its requests still reached the real provider and OpenAI credentials. Usage was written to the sandbox counters, so the owner's quota tracking never saw it.

**Fix (implemented at the outbound boundary)**
- `core/db.assert_external_allowed()` raises `SandboxBlocked` (HTTP 403) whenever a sandbox request is active. It is called in:
  - `ProviderAdapter.request`, which covers all providers, including SEC, Finnhub, EODHD, Alpha Vantage, FRED and provider verification;
  - the SEC/Finnhub redirect download;
  - the OpenAI client.
- Background tasks started by a sandbox request inherit the same block.
- Endpoints that queue jobs or change scheduling now use `require_true_owner`:
  - `/markets/collect`
  - `/news/collect`
  - `/assets/{id}/refresh`
  - `/assets/directory/refresh`
  - `PATCH /providers/{id}`
  - all `/ai/*` and themes routes
- Cron webhooks run without a sandbox context, so the owner's scheduled collection is unaffected.

**Live verification.** With the QA token, all five job and AI endpoints returned 403. The owner's API usage was unchanged (0 new requests) and the sandbox's API usage stayed at 0. The QA identity remains rejected in production.

## 2. Portfolio instrument and currency validation
- **Holdings and benchmarks.** Yields, spreads, FX rates, volatility indices and economic indicators are rejected when a portfolio is created or edited (422). Live check: a `ust:10` holding returned 422.
- **Existing portfolios** that already contain such series show a warning and their performance is disabled. Stored records are never modified.
- **Currency.** Performance is disabled when an instrument's currency differs from the portfolio's base currency, or when its currency is unknown.
  - Master records without currency metadata are no longer assumed to be USD (all 31,400 current records do carry a currency).
  - Benchmarks follow the same rules.
  - Static allocation analysis stays available.
  - No FX rates are assumed. Full currency-adjusted performance is a future enhancement.
- **Index and commodity exposure** is labelled as hypothetical (not directly investable).

## 3. Return calculations
**Root cause.** The shared reader `series_for` returned raw closes with no corporate-action check. Pass 1 then substituted adjusted closes, which the review showed was unsafe.

**Final behaviour of `clean_series`**
- Observations are sorted with one per date. Missing and non-positive price levels are dropped; negative yields and oil prices remain valid.
- Stored values are never rewritten, and adjusted closes are never substituted.
- **Provider consistency:** when a series holds rows from more than one provider, only rows from the provider of the latest observation are used, with a note.
- **Asset refresh** no longer writes Alpha Vantage closes over a catalog series collected by another provider (for example SPY from EODHD).
- **Unverified discontinuities:** for stocks, ETFs and other listed securities, a one-session move of −19% or more, or +24% or more, is kept only when the provider's adjusted close shows the same move. Otherwise it is marked as an unverified price discontinuity and:
  - returns across that date are suppressed;
  - the note states the actual start date of the valid history.
- This threshold covers 5:4 and larger splits. It does not detect every split or special dividend.
- Formulas confirmed:
  - Return = End/Start − 1
  - Normalized value = 100 × P/P₀
  - Comparisons use the common dates only, with no filling.

## 4. Benchmark and sector alignment
- Sector excess return now requires the same **start and end** observation dates as SPY. Otherwise it is shown as n/a (covered by a test).
- Portfolio benchmarks need an observation on every simulation date, so start and end always match. Relative metrics are omitted otherwise, with a note.

## 5. Portfolio risk
- **Irregular intervals:** a return only counts as a one-session return when at most one weekday (a holiday) is missing between the two observations. Risk metrics are suppressed with a note when fewer than 59 such returns exist or when more than 5% of intervals are irregular.
- **Valid zeros:** zero volatility and zero tracking error are shown as 0. Sharpe and information ratio are not shown when their denominator is zero.
- **Duplicate positions** are combined for analysis with a note; stored positions are not changed.
- **Cash-only portfolios** are supported at a constant nominal value, with no interest assumed.

## 6. Warning propagation
Price-series notes now appear in:
- Markets tables ("Data limitation" label plus the note text)
- the Overview market widgets
- Sectors rows and the Overview sector widget
- asset and comparison charts (via history warnings)
- portfolios, including when performance is unavailable

## 7. Sector ETF collection
**Root cause:** the scheduled job name `market-data-collection` was 22 characters, over the 21-character limit. The cron installer rejected the file every minute and kept only the news job, so scheduled market collection had **never run**. All Phase 4 market data came from manual runs.

**Fix:** the job was renamed `market-collection`, and the installer now reports "installed 2 cron line(s)". The existing quota-aware rotation (18 EODHD requests a day, never-collected instruments first) will fill sector ETF history over the next few days. No bulk download was started.

## Numerical reconciliation (live stored data)

| Instrument | Provider | Period | Start | End | Expected | App | Result |
|---|---|---|---|---|---|---|---|
| AAPL | Alpha Vantage | 3M | 2026-09-02, 324.96 | 2026-12-02, 350.95 | +7.9979% | +7.9979% | Pass |
| EEM | Alpha Vantage | 1M | 2026-11-02, 61.11 | 2026-12-02, 59.98 | −1.8491% | −1.8491% | Pass |
| S&P 500 | FRED | 1Y | 2025-12-01, 6812.63 | 2026-12-01, 7404.20 | +8.6834% | +8.6834% | Pass |
| AAPL vs S&P 500 comparison | — | 3M | 2026-09-02 | 2026-12-01 | 108.0718 / 96.5774 | same | Pass |
| Portfolio: 60% AAPL / 40% S&P 500, $100k | — | — | 2026-07-13 | 2026-12-01 | $105,814.82 | $105,814.82 | Pass |

None of the 50 stored instruments currently has a discontinuity or provider-mix note.

## Tests
**Backend pytest (before section 8): 97 passed, 0 failed.** Live API checks were run against the preview database. The deterministic tests use an isolated pytest database and do not touch the owner's data. They cover:
- sandbox 403 on job, refresh, provider and AI endpoints;
- the provider and OpenAI boundaries making 0 outbound calls;
- yield, spread, FX and volatility series being rejected;
- mixed and unknown currency;
- an existing yield-only portfolio being disabled;
- a yield benchmark being rejected;
- duplicate positions, with a known 60/40 example;
- cash-only portfolios;
- irregular intervals, including a Monday-to-Thursday gap;
- valid zero volatility and tracking error;
- mixed-provider and adjusted-close handling;
- 2:1, 3:2 and 4:3 discontinuities;
- genuine confirmed losses being kept;
- sector start and end date alignment;
- basic return formulas.

**Browser:** checked Markets, Sectors, the comparison chart and portfolio analytics, including cash-only, with the QA sandbox identity.

## External requests during this pass
SEC 0 · Finnhub 0 · Alpha Vantage 0 · EODHD 0 · OpenAI 0. The only provider traffic is the owner's scheduled cron, now active.

## 8. Final correction: portfolio eligibility allowlist (resolved)
`kind_issue` in `api/routers/research.py` is now the single backend eligibility check for portfolio holdings **and** benchmarks. It is applied on create/edit (422) and to saved portfolios (warning; performance disabled; records untouched). It uses an explicit allowlist of (id prefix, kind) pairs with a supported price-return methodology:

| Allowed | Examples |
|---|---|
| `eq:` equity | listed stocks |
| `oth:` equity | other listed securities |
| `etf:` etf | ETFs, including commodity ETFs such as GLD |
| `idx:` index | labelled as hypothetical index exposure |

Everything else is rejected by default:
- spot commodities: WTI, Brent, natural gas, gold, silver, copper
- crypto spot prices
- yields and spreads
- FX rates
- volatility indices
- economic indicators
- unknown instrument types

Commodity market data, charts and macro pages are unchanged; the rule applies only to portfolio calculations.

**Invalid observations.** If any holding or the benchmark has a stored zero or negative price, portfolio performance is disabled with an explicit reason. Those observations are not dropped to produce a return.

**Verification**
- Live, QA sandbox:
  - a `cmd:wti` holding returned 422 with the reason above;
  - an `etf:spy.us` holding returned 200 (the test record was soft-deleted afterwards).
- Tests on the isolated pytest database:
  - spot commodities and crypto rejected;
  - the GLD commodity ETF accepted;
  - unknown types rejected;
  - a saved WTI portfolio disabled without being modified;
  - a stored zero price blocking the calculation.
- **Backend pytest: 100 passed, 0 failed.**

**Scheduler.** The scheduler is registered: the installer log shows "installed 2 cron line(s)", the live crontab contains `*/30 market-collection`, and the applied hash matches `crons.yml`. Its first scheduled run is due at the next half-hour mark. Sector ETF history will then fill through the existing quota-aware rotation; the release does not wait for it.

## Noncritical follow-ups (backlog, not implemented)
- The Sectors page does not show SPY's own discontinuity note, or the reason when a sector has mismatched dates.
- Diagnostics for why an individual sector ETF has no data are not shown.
- The QA sandbox sees 403 on cached Themes.
- Collection buttons stay visible for the QA identity.
- Global ETFs (ACWI, EFA, EEM) are labelled "equity (index)" in allocation.
- An invalid saved benchmark is not reported for cash-only or short-history portfolios.

## Backlog preserved (not implemented)
- Phase 3 OpenAI funding and live validation
- Economic consensus coverage
- Calendar rescheduling
- International company financial statements
- ETF holdings and dividend data
- Analyst estimate revisions
- Currency-adjusted performance
- Advanced portfolio analytics
- Data licensing verification

## Owner verification
1. Sign in with your owner account. Check that your watchlists and portfolios appear and that "Collect now" works.
2. After the next half-hour mark, Settings → API usage should show scheduled EODHD requests.
3. Push to GitHub using **Save to GitHub** in the chat input (I can't push to `ekabanga21-glitch/marketiq-research` from here).
