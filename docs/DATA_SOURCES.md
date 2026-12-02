# Data sources

The authoritative registry is `backend/marketiq/providers/registry.py`, shown in the app under **System → Data Sources** (exportable to CSV).

| Provider | Phase | Approved | Key | Notes |
|---|---|---|---|---|
| Finnhub | 2 | Yes | `FINNHUB_API_KEY` | 60/min; many datasets premium |
| Alpha Vantage | 4 | Yes | `ALPHAVANTAGE_API_KEY` | 25/day |
| FRED | 4 | Yes | `FRED_API_KEY` | Terms review before caching design |
| SEC EDGAR | 6 | Yes | `SEC_USER_AGENT` | 10 req/s, contact User-Agent |
| OpenAI | 3 | Yes | universal or own key | Budget-guarded |
| US Treasury | 4 | Awaiting approval | none | Free |
| BLS | 4 | Awaiting approval | `BLS_API_KEY` | Free |
| BEA | 4 | Awaiting approval | `BEA_API_KEY` | Free |
| NewsAPI | — | Not approved | — | Free plan forbids deployed use; ~$449/mo |

Provider states: Disabled → Awaiting key → Awaiting phase → Ready. Activation is manual; nothing is fetched in Phase 1.

## Data-status labels
Live · Delayed · End-of-day · Historical · Stale · Missing · Demo · Proxy — definitions are shown in the in-app legend (Data Sources page) and in `frontend/src/components/data/statuses.js`.
Proxy rule: an ETF or other instrument representing an index, commodity or asset class is always shown as "Proxy for X via Y".
