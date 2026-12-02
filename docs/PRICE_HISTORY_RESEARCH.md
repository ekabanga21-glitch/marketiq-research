# Historical price source research (pre-Phase 4)

Status: research only — no subscription, no integration. Paid plans require explicit owner approval.
Prices below were gathered December 2026 from vendor pages and comparison sources; verify on the vendor's own pricing and licence pages before deciding.

## Why this is needed
Free tiers do not cover global historical prices: Finnhub free excludes historical candles; Alpha Vantage free allows ~25 requests/day.

## Options
| Vendor | Plan (approx.) | Coverage | Licence notes | Fit |
|---|---|---|---|---|
| EODHD | ~$19.99/mo ("EOD Historical Data – All World") or ~$199/yr | 150k+ tickers, 60+ exchanges, 30+ yrs EOD, ETFs, indices, FX | Personal-use licence; no redistribution/display to others; commercial ~$399/mo | **Best global breadth for budget** |
| Tiingo | ~$30/mo Power (personal) | US + China equities, ETFs, mutual funds, 30+ yrs | Personal use; ~$50/mo for internal commercial | Strong US quality, weak global |
| Financial Modeling Prep | ~$19–29/mo Starter | Prices + deep fundamentals (US-strong, some global) | Separate display/licensing agreement for redistribution | Good if fundamentals matter most |
| Twelve Data | ~$24–29/mo Grow | Stocks, ETFs, FX, crypto; credit-based limits | Basic free plan for testing only | Cross-asset, credit model |

## Recommendation (for approval at Phase 4)
EODHD "All World" EOD plan (~$20/month) as the historical price provider, used only for end-of-day/historical data and labelled accordingly.

## Budget impact
| Item | Monthly |
|---|---|
| EODHD | ~$20 |
| AI (estimate) | ~$8–17 |
| **Total** | **~$28–37** |
This sits at or slightly above the $15–30 target. Ways to stay within: annual billing (~$16.6/mo), tighter AI limits, or deferring the purchase until Phase 5 when portfolios need history.

## Free fallback
US-only history from Alpha Vantage (25/day, slow back-fill), clearly labelled; non-US history marked MISSING rather than substituted.
