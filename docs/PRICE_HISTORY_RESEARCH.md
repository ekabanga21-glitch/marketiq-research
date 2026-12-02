# Historical price provider — comparative assessment (pre-Phase 4)

**Decision status: DEFERRED by owner.** EODHD is kept as a candidate. Nothing is purchased or activated.
Budget constraint: total MarketIQ operating cost $15–30/month (excluding Emergent development costs).
Sources: vendor pricing pages and independent comparisons gathered December 2026. Re-verify every figure on the vendor's own pricing and terms pages before approval — prices and licence terms change.

## Why a paid source is needed
Free tiers cannot support global history: Finnhub free excludes historical candles; Alpha Vantage free allows ~25 requests/day; FRED covers macro, not securities.

## Comparison
| Criterion | EODHD "EOD Historical Data – All World" | Tiingo Power | FMP Starter | Twelve Data Grow | Massive (ex-Polygon) Stocks Starter | Marketstack Basic | Alpha Vantage (free) |
|---|---|---|---|---|---|---|---|
| Price / month | ~$19.99 (~$16.6 billed annually) | ~$30 ($300/yr) | ~$29 ($19 annual) | from ~$29 | ~$29 | ~$9.99 | $0 |
| Global coverage | 60+ exchanges, 150k+ tickers incl. ETFs, indices, FX | US + China equities, ETFs, funds | US only on Starter; global from Premium (~$69) | Global stocks/ETFs/FX (credit-based) | US only | 70+ exchanges (EOD), depth varies | Global tickers, uneven |
| History depth | 30+ yrs (US), varies by exchange | 30+ yrs | 5 yrs on Starter | Varies by plan | Several years on Starter (verify) | Up to 15+ yrs on higher plans (verify) | 20+ yrs, rate-limited |
| Adjusted prices | Yes (split & dividend adjusted close) | Yes | Yes | Yes | Yes | Yes (adj fields) | Adjusted series premium-only (verify) |
| Dividends & splits | Separate endpoints included | Included | Included | Included (plan-dependent) | Included | Included | Limited |
| Latency | End-of-day (after exchange close) | EOD + IEX intraday | EOD/real-time limited | Real-time/delayed by market | 15-min delayed | EOD + intraday on higher tiers | EOD |
| API limits | 100k calls/day (weighted: EOD = 1) | 100k requests/day | 300 calls/min | ~55 credits/min | Unlimited calls | Monthly request quota | 25/day |
| Licence (private hosted, single user) | Personal-use licence; no redistribution/display to others; commercial internal ~$399/mo | Personal use; internal commercial ~$50/mo | Personal; display/redistribution needs agreement | Individual plans: personal use | Individual: non-commercial | Basic states commercial use allowed | Personal/educational |

## Fit for MarketIQ
- **EODHD** — best global breadth per dollar. Under $20/month it covers the spec's US/European/Asian/EM equities, ETFs and indices end-of-day. Main risks: personal-use licence terms must explicitly allow a privately hosted, single-viewer web app (confirm in writing with EODHD); EOD only.
- **Tiingo** — high US data quality, weak outside US/China; ~$30 alone uses the whole budget.
- **FMP** — strong fundamentals, but global history requires ~$69/month (over budget).
- **Twelve Data** — cross-asset and global, credit limits make bulk back-fill slow; licence for individual plans is personal use.
- **Massive** — US-only on Starter; not a global solution.
- **Marketstack** — cheapest paid option; coverage depth and data quality for non-US history need a trial evaluation.
- **Alpha Vantage free** — fallback only; non-US history would be marked MISSING rather than substituted.

## Budget scenarios (estimates, not invoices)
| Scenario | Data | AI (est.) | Total |
|---|---|---|---|
| Free only (Alpha Vantage back-fill, US-focused) | $0 | $8–17 | $8–17 |
| Marketstack Basic | ~$10 | $8–17 | $18–27 |
| EODHD annual | ~$16.6 | $8–17 | $25–34 |
| EODHD monthly | ~$20 | $8–13 (tighter AI limits) | $28–33 |
Staying within $30 with EODHD requires annual billing and/or a daily AI limit around 100 analyses.

## Recommended next step (at Phase 4 planning)
1. Use free trials/demo keys (EODHD demo key, Marketstack free tier) to evaluate coverage of your actual research universe (sample: 30 tickers across US/EU/Asia/EM plus key ETFs and indices).
2. Confirm licence wording for private hosted single-user use with the shortlisted vendor.
3. Decide between Marketstack (cost) and EODHD (breadth). The adapter architecture allows switching providers later without changing modules.
