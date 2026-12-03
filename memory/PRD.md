# MarketIQ — Planning Document (pre-Phase 1)

Status: PLANNING ONLY. Phase 1 not yet authorized. No application code written.

## Original problem statement
Private, single-user financial intelligence terminal "MarketIQ" (Bloomberg/FactSet-inspired). Full master specification provided by user (12 modules, 8 phases, $15–30/month operating budget, dark/light themes, owner-only auth, provider-independent adapters, AI-assisted (not AI-driven) research, strict data-integrity labelling).

## User decisions (captured)
- Sign-in: Email + password, single owner: ekabanga21@gmail.com, public sign-up disabled.
- AI key: support BOTH — Emergent universal key (default) and user's own OpenAI key (switchable in Settings, key entered via secure secrets card, never in chat).
- Initial providers: FRED, SEC EDGAR, Finnhub, Alpha Vantage. (NewsAPI excluded — free tier forbids deployed use.)

## Architecture (Emergent-supported substitutions)
| Spec preference | Used | Reason |
|---|---|---|
| React + TypeScript | React (CRA template). TypeScript introduced for new modules in Phase 1 if build tooling allows; otherwise JS + JSDoc types | Template is JS; mixed TS supported by CRA |
| FastAPI | FastAPI | Native |
| PostgreSQL | MongoDB | Only supported persistent DB on platform. Uniqueness via unique indexes, relationships via ID references, versioned migration scripts in /backend/migrations |
| Background scheduler | Platform cron (.emergent/crons.yml) calling secured /api/jobs/* webhooks | No long-running workers on platform |
| Secure auth | Emergent-managed auth (email+password), owner-email allowlist, backend token verification on every private route |
| Charts | Recharts |
| OpenAI structured outputs | JSON-schema prompts + Pydantic validation, cached by content hash + model version |

## Layers / folder structure
backend/: app/main.py, core/(config, security, logging w/ redaction, rate_limit), auth/, api/routers/, providers/(base.py, finnhub.py, alphavantage.py, fred.py, sec_edgar.py, treasury.py, registry.py), ingestion/, normalization/, ai/(schemas, prompts, analyzer, cache), calculations/(returns, weights, concentration — deterministic), db/(models, indexes, repositories), jobs/, exports/(csv, xlsx), migrations/, tests/
frontend/src/: app/(routing, layout, sidebar, topbar), features/<module>/, components/(ui, charts, tables, data-badges), lib/(api client, formatters, timezone), theme/
docs/: README, ARCHITECTURE, ENVIRONMENT, MIGRATIONS, BACKUP_RESTORE, TESTING, ROADMAP, CHANGELOG, KNOWN_ISSUES, DATA_SOURCES

## Roadmap (confirmed, 8 phases)
1 Foundation (auth, layout/sidebar, theming, settings, provider registry, API-usage tracking, demo-mode isolation, disclaimer, docs)
2 News ingestion, cache, dedup (URL normalize, content hash, headline similarity), event grouping, search
3 AI news intelligence (structured JSON, caching, budget limits)
4 Market + macro data
5 Asset Explorer, watchlists, model portfolios
6 Notebook, filings, AI research assistant
7 Briefings, alerts, scheduled automation
8 Integration, security review, performance, deployment

## Key limitations / risks
- Global coverage on free tiers is mostly US; non-US equities/indices largely paid. Index levels may require ETF proxies (labelled "proxy").
- Alpha Vantage free: ~25 req/day — usable only for low-frequency FX/EOD.
- Finnhub free: 60 req/min, personal/non-commercial terms; news mostly US-company/general.
- SEC EDGAR: 10 req/s, requires declared User-Agent with email.
- No consensus estimates on free tiers for most macro releases.
- Cron minimum granularity and webhook timeouts — jobs must be short and idempotent.
- MongoDB backups: documented mongodump/mongorestore procedure; verify production DB backup options at deploy.

## Approved enhancements
- Proxy-label rule: any ETF/instrument used as proxy for an index, commodity or asset class is labelled PROXY ("Proxy for X via Y") everywhere, stored as `proxy_for`.

## Full review
See /app/docs/ARCHITECTURE_REVIEW.md (awaiting approval).

## Phase 1 — implemented 2026-12-02 (awaiting owner approval)
Owner-only Clerk login + server owner check, app shell (sidebar, command palette, notifications, themes, user menu, last-update indicator, disclaimer, demo banner), Overview widget framework (reorder/hide/restore, honest empty states, proxy previews), scheduled-phase views, Settings + audit log, Data Sources registry + data status legend + CSV export, API Usage + budget guard, adapter contract, security baseline, migrations, backup scripts, docs, 17 pytest tests.
Post-test fixes: query cache cleared on sign-out, Settings saves only changed fields, Settings error/retry state, owner email re-verified every 15 min.
Open review items: Clerk sign-up page can create accounts (refused server-side), token revocation window (~60s Clerk token life), X-Forwarded-For rate-limit keying, own-OpenAI-key entry (Phase 3), XLSX/usage/audit exports, layout PUT serialization, duplicate provider notifications, UTC option in tz picker.
Price history research: docs/PRICE_HISTORY_RESEARCH.md (EODHD ~$20/mo recommended, needs approval).

## Phase 1 enhancements — 2026-12-02
Market-hours strip (NYSE/LSE/TSE, exchange_calendars), registration closed (UI removed, Clerk allowlist, relay 403, owner-setup page only when owner absent in env), owner recovery script, completion report docs/PHASE1_COMPLETION_REPORT.md. EODHD deferred; comparative assessment in docs/PRICE_HISTORY_RESEARCH.md. ChatGPT integration request pending (user did not answer model/scope question).

## Final Phase 1 enhancements — 2026-12-02
6 exchanges in market strip (XNYS, XLON, XETR, XTKS, XHKG, XSHG); AI engine contract inactive (marketiq/ai, GET /api/ai/status); owner-scoped budgets, $30 cap; scheduled modules Market Themes (P3) and Supply Chains (P6); expanded roadmap docs/ROADMAP.md; registration retry; settings save fixes. 31/31 pytest pass. Report: docs/PHASE1_COMPLETION_REPORT.md. Phase 2 NOT started — awaiting owner approval.

## Backlog
P0: Phase 1 (awaiting authorization)
P1: Phases 2–4
P2: Phases 5–8, email/push alerts, Python research integration

## Phase 2 — 2026-12-02
News engine implemented (official RSS live, Finnhub adapter awaiting key), News Center, Top Stories widget, cron collection. Phase 8 backlog: Phone Market Details, Exchange Holiday View.

## Phase 3 (2026-12-02) — v0.3.0
- AI event analysis + Market Themes (OpenAI gpt-5.4-mini, own key, approval-gated, budget-capped, manual only). Finnhub general news live. See docs/PHASE3_COMPLETION_REPORT.md.
- Phase 8 backlog: Unclassified Review Tab, Phone Market Details, Exchange Holiday View.
- Status: OpenAI live test pending owner approval. Phase 4 not started.

## Phase 4 (2026-12-02) — v0.4.0
- Markets, Sectors, Macroeconomics (indicators, yield curve & credit, IMF forecasts), Calendar, Overview market widgets on FRED/EODHD(free 20/day, 1y)/Alpha Vantage/Finnhub/IMF. See docs/PHASE4_COMPLETION_REPORT.md.
- Pending: Phase 3 live OpenAI validation (owner credits). Sector ETF + gold/silver history fill via EODHD rotation.
- Backlog (Phase 4 review): calendar reconciliation of removed dates, custom date ranges, keyboard row selection, URL-persisted views, market-data freshness in top bar, nested job failure status, IMF actual/forecast designation, quote as-of freshness.
- Phase 5 not started.

## 2026-12-02 — Phase 5 complete (v0.5.0)
Asset Explorer, SEC EDGAR statements/ratios/valuation, Finnhub profile/earnings/company news, watchlists, ETF manual data, bond calculator, comparison, hypothetical model portfolios. Report: docs/PHASE5_COMPLETION_REPORT.md. Post-review fixes: portfolio weights+cash must equal 100%, quarterly EPS/share averages no longer derived from YTD, missing short-term debt no longer treated as 0, bond maturity must be whole coupon periods.
Open review points: preview QA identity (PREVIEW_TEST_EMAILS) has owner access in preview by design (never in live); other smaller review suggestions in iteration_7 report.
Next: wait for explicit Phase 6 authorization. Phase 3 live OpenAI validation still deferred.

## 2026-12-02 — Phase 5.1 corrective (in progress, version kept 0.5.0)
Done: QA identity isolated to <DB_NAME>_qa_sandbox (not owner; rejected live); AI routes require_true_owner; clean_series split guard (withhold, never rewrite). Report: docs/PHASE5_1_CORRECTION_REPORT.md.
Open (iteration_8): sandbox can consume provider quotas; portfolio FX/rates-as-prices/gap annualization; sector end-date match; provider splicing; legacy duplicate positions; notes in Markets table/widget.

## 2026-12-02 — Phase 5.1 final targeted pass (version still 0.5.0)
Done: sandbox outbound block (assert_external_allowed in ProviderAdapter/SEC/OpenAI; require_true_owner on job/AI routes); portfolio kind/currency validation; provider-consistent clean_series, discontinuity suppression (0.81/1.24); sector start+end alignment; weekday-gap risk; cash-only; duplicates; market cron renamed market-collection (was never installed). 97 tests pass.
Open blocker for v0.5.1: reject spot commodities (cmd:) as portfolio holdings/benchmarks. Noncritical list in docs/PHASE5_1_CORRECTION_REPORT.md.

## 2026-12-02 — v0.5.1 accepted, Phase 5 COMPLETE
Portfolio eligibility allowlist (eq/oth equity, etf, idx index only); non-positive stored prices block portfolio performance. 100 tests pass. Market cron registered. Wait for explicit Phase 6 authorization.

## 2026-12-03 — Phase 6 implemented (acceptance pending, version 0.5.1)
Routers notebook.py/filings.py/supply.py; frontend features/notebook, filings, supply. 121 tests. Live AI gated (RESEARCH_ASSISTANT_LIVE unset). Open: fact revalidation on evidence delete (HIGH), Phase5 'oth' eligibility + holiday gap (HIGH), MEDIUM list in docs/PHASE6_COMPLETION_REPORT.md.

## 2026-12-03 — Phase 6 final corrections (version 0.5.1, acceptance pending)
Done: revalidate_facts, rel evidence_review, oth: reject, XNYS sessions, edits, excerpt expected_text/doc_version, graph source filter. 127 tests. Blockers: non-US calendar for risk (suppress unless all US), eq: unknown security_type eligibility.

## 2026-12-03 — Phase 7 implemented (accepted version stays 0.5.1)
- Briefings (automation.py build_briefing/to_markdown; /api/briefings*), alerts (alert_rules, alerts with dedupe_key; /api/alerts, /api/alert-rules, /api/automation/*), shared cron `automation` -> /api/jobs/automation (owner_db, job_locks lock). Frontend /briefings, /alerts, Overview daily_briefing widget.
- Tests: tests/test_phase7.py (11). Full suite 138; intermittent Phase 6 test flake under xdist logged in ROADMAP backlog.
- Deferred: theme/consensus/supply-disruption alerts, quiet hours, earnings reminders.

## 2026-12-03 — Phase 8 checkpoint (v0.5.1 retained)
Fixed: VERIFIED_TYPES, nyse_issue+US_MICS, archive demotion, quant index, price alert invalid guard, AI_LIVE_VALIDATION_AUTHORIZED gate, flaky test root cause = mongod fd limit (prlimit runtime). 144 tests. Open HIGH: R-BUG-281/282/291/297/264. Docs: PHASE8_COMPLETION_REPORT, RELEASE_READINESS, OPERATING_GUIDE, KNOWN_LIMITATIONS, PROVIDER_LICENSING.
