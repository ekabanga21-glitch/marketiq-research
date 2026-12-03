# Changelog

## Phase 8 — final checkpoint (2026-12-03) — accepted version unchanged (v0.5.1)
- Verified-security-type portfolio eligibility; NYSE-venue gate for daily risk; archive/relationship evidence demotion; replacement-source index fix; price-alert invalid/discontinuity guard; AI release gate; mongod fd-exhaustion root cause of flaky tests + test DB cleanup; release, operating, limitations and licensing docs. See docs/PHASE8_COMPLETION_REPORT.md.

## Phase 7 — implemented, acceptance pending (2026-12-03) — accepted version unchanged (v0.5.1)
- Rule-based daily/weekly briefings from stored data (source-linked, dated snapshots, limitations, history, filters, copy/Markdown); in-app alerts (watchlist news, price thresholds with crossing/reset, economic/filing events, research monitoring, system); shared `automation` cron job with lock, dedupe and status; Overview widget. No provider or AI requests. See docs/PHASE7_COMPLETION_REPORT.md.

## Phase 6 — implemented, acceptance pending (2026-12-03)
- Final corrections: fact/relationship evidence-integrity suspension, `oth:` portfolio rejection, verified NYSE-session risk intervals, edit controls, excerpt validation, graph source filter, project timestamps.
- Research Workspace (projects, labelled records, evidence library with server-side provenance and snapshots, activity, outputs + Markdown), Corporate Filings (on-demand SEC discovery/retrieval, sanitized reader, search), Supply Chain Intelligence (entities, evidence-gated relationships, risks, bounded graph), AI assistant infrastructure (mock-tested; live requests gated off).
- See docs/PHASE6_COMPLETION_REPORT.md.

## 0.5.1 — Phase 5.1 corrective release, accepted (2026-12-02)
- Security: preview QA identity no longer treated as owner; confined to an isolated sandbox database (preview only, rejected live).
- Returns: shared price-series reader sorts, de-duplicates, drops invalid price levels and withholds history before unconfirmed split-like jumps (stored values never rewritten). AI endpoints blocked for the sandbox.
- Sandbox outbound-request block; portfolio eligibility allowlist (spot commodities, crypto, rates, FX, volatility and unknown types rejected); currency validation; provider-consistent series; aligned sector/benchmark periods; interval-aware risk; market cron fixed.
- See docs/PHASE5_1_CORRECTION_REPORT.md.

## 0.5.0 — Phase 5: Asset research & portfolio intelligence (2026-12-02)
- Asset Explorer with cached SEC/Finnhub US directory, explicit per-asset loads, comparison (up to 4), bond calculator.
- SEC EDGAR XBRL statements (annual/quarterly, restatement-aware, missing ≠ zero), ratios with NM/N/A rules, simplified valuation, filings.
- Finnhub profile, EPS estimate vs actual, earnings calendar, watchlist company news (3-hourly job, Phase 2 pipeline).
- Watchlists, owner research assumptions, ETF manual verified data (CSV import), hypothetical model portfolios with risk metrics and scenarios.
- See docs/PHASE5_COMPLETION_REPORT.md.

## 0.2.0 — Phase 2: Financial news engine (2026-12-02)
- Providers: Official releases RSS (Fed, ECB, BoE, BLS, SEC; no key, enabled) and Finnhub general news adapter (needs `FINNHUB_API_KEY`). NewsAPI not integrated (free plan forbids deployed use).
- Collection: manual "Collect now" and scheduled (`.emergent/crons.yml`, every 15 min, honours the configured interval); ETag/Last-Modified caching, Finnhub `minId` incremental, overlap lock, retry/backoff, per-feed error capture, run records, usage tracking.
- Storage: `news_articles`, `news_events`, `ingestion_runs`, `ingestion_state`, `job_locks`, `cron_runs`; plain-text headline + publisher description only; UTC timestamps.
- Dedup & grouping: normalized URL, provider ID, content hash, headline similarity (≥0.5), 48 h window, cross-publisher only (same publisher only for explicit updates), differing numbers/dates block grouping; relations original / independent report / update / exact duplicate.
- Rule-based quality (Material, Emerging, Contextual, Potential noise, Unclassified) with reasons; content type (official, reported, opinion, unconfirmed); manual override (audited).
- News Center: prioritized events, latest, per-quality tabs, saved, search, date presets/custom range, facet filters, read/bookmark, event source sheet, stats, collection warnings.
- Overview "Top Market-Moving Stories" activated (rule-based prioritization label). Last-data-update shows last successful news collection.
- Event documents carry Phase 3 AI placeholders (`ai.status = not_analyzed`).

## 0.1.2 — Final Phase 1 enhancements (2026-12-02)
- Market-hours strip expanded to Frankfurt (Xetra), Hong Kong (HKEX) and Shanghai (SSE); compact codes on narrower screens; "schedule unavailable" state when an exchange calendar is not yet published.
- AI engine contract (inactive): model tiers, structured outputs, caching, token/cost tracking, limits; `GET /api/ai/status`; status panel in Settings.
- Budget limits now read from the owner's preferences only; monthly budget capped at the approved $30.
- Scheduled modules added: Market Themes (Phase 3), Supply Chains (Phase 6). Roadmap expanded.
- Finnhub activation made during automated testing reverted to disabled.

## 0.1.1 — Phase 1 approved enhancements (2026-12-02)
- Market-hours strip (New York, London, Tokyo): local time, scheduled status, session (pre-market/after-hours, auctions, lunch break), next open/close, early-close flag; exchange_calendars (holidays, DST, half-days); extensible market registry; `GET /api/markets/hours`.
- Registration closed: sign-up UI removed (`/sign-up` → `/sign-in`), Clerk sign-up link hidden, Clerk allowlist applied at backend startup, production Clerk relay rejects `/v1/client/sign_ups` with 403, registration state shown in System Status.
- Owner recovery: Clerk "Forgot password" + server-only `backend/scripts/owner_recovery.py`.
- Post-review fixes: query cache cleared on sign-out; Settings saves only changed fields and has a retry state; owner email re-verified every 15 minutes; log redaction no longer breaks access-log formatting.
- Historical price provider comparative assessment (deferred decision).

## 0.1.0 — Phase 1: Application foundation (2026-12-02)
- Owner-only sign-in (Emergent-managed Clerk, email + password) with server-side owner verification and audit logging.
- Workspace shell: collapsible three-section sidebar, command palette (Ctrl/⌘K), notification center, dark/light themes, user menu, last-data-update indicator, live clock in owner time zone, disclaimer strip, demo-mode banner.
- Overview dashboard: 13 widgets with drag/keyboard reorder, hide, restore and reset (persisted server-side); honest empty states; proxy label previews.
- "Scheduled for Phase N" views for unbuilt modules.
- Settings: time zone, number format, theme, AI key mode, collection interval, daily AI limit, monthly budget, warning threshold, demo mode; audit log viewer.
- Data Sources registry with manual activation, per-provider daily limits, CSV export, data-status legend (incl. Proxy).
- API Usage: usage tracking, budget guard with warning and automatic suspension, daily chart, history.
- Provider adapter contract with retries/backoff and request tracking.
- Security baseline: CORS restriction, rate limiting, security headers, input validation, log redaction, disabled API docs.
- Migrations framework, backup/restore scripts, documentation set, automated tests.
