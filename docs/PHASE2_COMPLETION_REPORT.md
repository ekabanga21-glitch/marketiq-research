# Phase 2 Completion Report — Financial News Engine (v0.2.0, 2026-12-02)

Phase 1 was marked complete on the basis of existing passing tests (owner-only auth, backend authorization, closed registration, DB and settings persistence). Phone Market Details and Exchange Holiday View → Phase 8 backlog.

## Implemented
- Adapters: `RssAdapter` (official releases) and `FinnhubNewsAdapter` (general news, incremental via `minId`) on the shared provider contract (retry/backoff, allowance check, usage tracking).
- Collection: manual (`POST /api/news/collect`), scheduled (`.emergent/crons.yml` every 15 min → `POST /api/jobs/collect-news`, bearer secret, idempotent run IDs, honours the configured interval), ETag/Last-Modified caching, overlap lock, per-feed error capture, `ingestion_runs` records. Page loads never call providers.
- Storage: `news_articles`, `news_events`, `ingestion_runs`, `ingestion_state`, `job_locks`, `cron_runs` (UTC). Only headline, publisher description (plain text, ≤1000 chars), metadata and the original link are stored.
- Dedup/grouping: normalized URL, feed-namespaced provider IDs, content hash (within 48 h), headline similarity ≥0.5 within 48 h, cross-publisher only (same publisher only for explicit updates), differing numbers/dates block grouping. Relations: first report, independent report, update, exact duplicate.
- Rule-based classification with reasons; content type (official announcement, reported development, opinion/commentary, unconfirmed report); manual override (audited); nothing deleted.
- News Center: Prioritized / Latest / Material / Emerging / Contextual / Potential noise / Saved, search, date presets + custom range, 8 facet filters, unread filter, pagination, event sheet with all sources and reasons, read/save/override, live stats, failure and stale warnings.
- Overview "Top Market-Moving Stories" uses stored events (last 7 days), labelled "Rule-based news prioritization — not verified market impact", shows last collection.
- Events carry Phase 3 AI placeholders (`ai.status = not_analyzed`, summary/impact/entities/themes/supply_chain/confidence/evidence_refs).

## Providers
| Provider | Status | Limitations |
|---|---|---|
| Official releases RSS — Federal Reserve Board, ECB, Bank of England, U.S. BLS, U.S. SEC | **Enabled; live ingestion tested** (111 real releases) | US/EU/UK official sources only; feeds include older items; no sector/ticker metadata. Public-sector publications, used as links + short excerpts with attribution — re-confirm each institution's terms before production use |
| Finnhub general news | Implemented, **untested live** — needs `FINNHUB_API_KEY` | Free tier: personal use, 60/min; mainly US/general |
| NewsAPI | Not integrated | Free plan forbids deployed use; paid ~$449/mo |
| Alpha Vantage news | Not integrated | 25 requests/day |

## Tests
- Backend pytest: **38 passed, 0 failed** (adds URL normalization, dedup + grouping + same-company separation, classification rules, RSS parse + 304 caching + feed-namespaced IDs, overlap lock, news auth 401, cron auth 401).
- Live checks: real collection → 111 articles / 111 events; repeat runs → 0 new records (all skipped as existing); cron webhook 202 + duplicate run ID ignored + scheduled run recorded; pagination page 2 returns 30 events; API Usage shows 25 `official_rss` requests, $0.
- Automated end-to-end review (1 run): fixed pagination, time-bounded content-hash duplicates, feed-namespaced IDs, longer manual-collection timeout. Remaining review items logged in `KNOWN_ISSUES.md`/backlog.

## Blockers
None for the acceptance criteria. Finnhub requires your key to be tested.

## External API usage
Official RSS: 25 requests (cost $0). Finnhub: 0. OpenAI/AI: **0**. No paid subscription activated.

## Operating cost
$0/month added (official feeds are free). Finnhub free tier would also be $0.

## Required configuration
- Optional: add `FINNHUB_API_KEY` (free account) to enable Finnhub news.
- On a fresh production deployment: enable "Official releases (RSS)" in Data Sources once.

## Manual verification
1. News Center → Collect now → toast "Collection success: 0 new, N already stored".
2. Open an event → sources, reasons, original link (opens institution site).
3. Save an article, reload, Saved tab shows it; Mark read persists.
4. Override a classification → badge "Manual override"; audit log entry in Settings.
5. Search "rate", date preset "Last 7 days", Publisher filter.
6. Overview → Top Market-Moving Stories shows the same events.
7. API Usage → Official releases (RSS) request count increased.
