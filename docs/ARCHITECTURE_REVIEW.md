# MarketIQ — Architecture & Planning Review (Section 17)

Status: AWAITING APPROVAL. No implementation started. All Master Specification requirements preserved.

## 1. Technologies
| Layer | Choice | Note |
|---|---|---|
| Frontend | React 19 (CRA/craco), Tailwind, shadcn/ui, Recharts, TanStack-style sortable tables | TypeScript adopted for new code where the template build allows; otherwise JS + JSDoc types (substitution for strict TS) |
| Backend | Python 3.11, FastAPI, Pydantic v2, httpx (async provider calls) | |
| Database | MongoDB (Motor async driver) | Substitution for PostgreSQL — the only persistent DB Emergent supports |
| AI | OpenAI via Emergent universal key (default) or user's own OpenAI key (Settings switch) | Structured JSON validated by Pydantic; model chosen in Phase 3 via integration playbook |
| Jobs | Emergent scheduled tasks (`.emergent/crons.yml`) → secured `/api/jobs/*` webhooks | No always-on workers on platform |
| Exports | CSV (stdlib) + Excel (openpyxl) | |

## 2. Authentication & security
- Emergent-managed auth, email + password. Single owner allowlist: ekabanga21@gmail.com. Sign-up disabled; any other identity rejected server-side.
- Every private endpoint depends on a backend session-token verification dependency; no client-side-only gating.
- Secrets only in server environment / platform secret store; `.env.example` with placeholders; keys never returned by APIs or logged.
- CORS restricted to app origin; request rate limiting per route; Pydantic input validation; security headers (CSP, HSTS, X-Frame-Options, nosniff); MongoDB queries built from typed parameters only (no raw user operators).
- Log redaction filter (keys, tokens, emails, Authorization headers).
- Cron webhooks protected by bearer secret.
- AI: external content wrapped as untrusted data, no instruction following, no tool execution from model output, schema validation rejects off-spec responses.
- HTTPS provided by Emergent deployment.

## 3. Folder structure
```
/app
├── backend/
│   ├── server.py                 # entrypoint (supervisor-managed)
│   ├── app/
│   │   ├── core/                 # config, security headers, rate limit, logging+redaction
│   │   ├── auth/                 # token verification, owner allowlist
│   │   ├── api/routers/          # one router per module
│   │   ├── providers/            # base adapter + finnhub, alphavantage, fred, sec_edgar, treasury, registry
│   │   ├── ingestion/            # collectors (Phase 2+)
│   │   ├── normalization/        # standard schemas, dedup, URL normalization
│   │   ├── ai/                   # schemas, prompts, analyzer, cache (Phase 3+)
│   │   ├── calculations/         # deterministic finance math
│   │   ├── db/                   # models (BaseDocument/PyObjectId), indexes, repositories
│   │   ├── jobs/                 # cron webhook handlers
│   │   ├── exports/              # csv/xlsx
│   │   └── usage/                # API usage + budget guard
│   ├── migrations/               # numbered, idempotent migration scripts
│   ├── scripts/                  # backup/restore helpers
│   └── tests/
├── frontend/src/
│   ├── app/                      # router, layout, sidebar, topbar, providers
│   ├── features/<module>/        # overview, news, markets, ..., settings
│   ├── components/ui|charts|tables|data/   # data/ = DataBadge, SourceStamp, ProxyBadge
│   ├── lib/                      # api client, formatters, timezone
│   └── theme/
├── docs/                         # README, ARCHITECTURE, ENVIRONMENT, MIGRATIONS, BACKUP_RESTORE,
│                                 # TESTING, ROADMAP, CHANGELOG, KNOWN_ISSUES, DATA_SOURCES
└── .emergent/crons.yml           # from Phase 2
```

## 4. Database & persistence
- Collections added only in the phase that needs them. Phase 1: `user_preferences`, `dashboard_layouts`, `provider_configs`, `api_usage`, `budgets`, `app_logs` (audit), `notifications`, `schema_migrations`.
- Later: assets, asset_classifications, market_observations, historical_prices, economic_observations, calendar_events, articles, news_events, article_event_links, ai_analyses, watchlists, watchlist_items, model_portfolios, portfolio_positions, research_notes, note_versions, research_references, briefings, alerts, alert_history, background_jobs.
- IDs: ObjectId exposed as string `id`. Relationships by ID reference; unique indexes enforce constraints (e.g. normalized_url, content_hash, (provider, symbol, date)).
- All timestamps stored UTC; displayed in user time zone.
- Every observation carries `source`, `observed_at`, `published_at`, `retrieved_at`, `data_status` (live/delayed/eod/historical/stale/missing/demo) and optional `proxy_for`.
- Demo data isolated with `is_demo=true` and never mixed into real queries; visible banner.
- Migrations: numbered Python scripts tracked in `schema_migrations`, run on startup, idempotent.
- Backup: `mongodump`/`mongorestore` procedure + export of notes/portfolios to CSV/XLSX; production backup options verified at deployment.

## 5. Roadmap (confirmed unchanged)
1 Foundation · 2 News ingestion/dedup/grouping · 3 AI news intelligence · 4 Market & macro data · 5 Asset Explorer, watchlists, model portfolios · 6 Notebook, filings, AI assistant · 7 Briefings, alerts, automation · 8 Integration, security review, performance, deployment. Each phase: scope, implementation, tests, security tests, acceptance criteria, docs, known limitations, approval gate.

## 6. Platform limitations / constraints
- MongoDB instead of PostgreSQL; no SQL joins (handled via aggregation/repositories).
- No persistent background workers; scheduled jobs must be short, idempotent, batched.
- Template is JavaScript; TypeScript is partial.
- Email/push alerts are future work (in-app first, as specified).
- Provider limits (verified Dec 2026, re-verified before enabling each):
  - Finnhub free: 60 calls/min, 30/s burst; ~75% of endpoints premium (historical candles, standardized financials excluded); personal-use terms.
  - Alpha Vantage free: 25 requests/day (~5/min); real-time/15-min delayed US data is premium.
  - FRED: free key, 120 req/min; terms restrict commercial use and certain storage/ML uses — terms review required before Phase 4 caching design.
  - SEC EDGAR: free, 10 req/s, declared User-Agent with contact email required.
  - US Treasury Fiscal Data / BLS / BEA: free (BLS/BEA keys), US-only.
- Global gap: non-US equities, live index levels and historical price series are largely paid. ETF/instrument proxies used where needed, always labelled PROXY.
- Historical prices source is an open risk for Phases 4–5 (Alpha Vantage 25/day is insufficient for broad history).

## 7. Operating cost estimate (estimates, not invoices)
| Item | Estimate / month |
|---|---|
| Emergent deployment (hosting + managed DB + HTTPS) | Billed in Emergent credits per deployed app — confirm exact figure in the Deploy dialog. Spec excludes Emergent subscription costs; shown separately |
| Data APIs (Finnhub, AV, FRED, EDGAR, Treasury free tiers) | $0 |
| AI news analysis (~150 events/day, small model, cached) | ~$5–10 |
| Briefings (4/day + weekly) | ~$1–2 |
| AI assistant (moderate personal use) | ~$2–5 |
| **Total external operating** | **~$8–17** |
Compatible with $15–30 target. Guards: daily AI caps, monthly budget with automatic suspension, prioritization of high-importance events, on-demand deep analysis. Upgrade risk: a paid price/global data plan (e.g. ~$50+/month) would exceed budget — only with explicit approval.

## 8. Phase 1 — Foundation
Scope:
1. Owner-only login (email+password, allowlist, sign-up disabled), sign-out, session handling, protected routes.
2. App shell: collapsible sidebar (Intelligence / Research / System, all items), top bar with global search (navigates modules/settings in Phase 1; extends to data in later phases), notification center (real in-app store, empty state), theme switcher (dark default palette from spec + light), user menu, last-data-update indicator (honestly shows "No data collected yet").
3. Unbuilt modules render a labelled "Scheduled for Phase N" state — no fake buttons.
4. Overview dashboard framework: widget grid with rearrange/hide/restore persisted server-side; widgets show honest empty states until data phases.
5. Settings: time zone, theme, AI key mode (universal / own key via secure card), collection interval defaults (30 min news), daily AI limit, monthly budget.
6. Data Sources registry: documented coverage, freshness, limits, licensing, cost, status; manual enable/disable (no fetching yet).
7. API Usage: usage-tracking infrastructure, budget guard service, usage page (zeros until Phase 2).
8. Data-integrity components: DataBadge (live/delayed/EOD/historical/stale/missing/demo), SourceStamp, ProxyBadge.
9. Demo-mode flag isolated with persistent banner; informational-use disclaimer always visible.
10. Security baseline: CORS, rate limiting, headers, validation, log redaction, audit log, health endpoint.
11. Migrations framework, backup/restore script + docs; full docs set.

Acceptance criteria:
- Only ekabanga21@gmail.com can sign in; other accounts and unauthenticated API calls get 401/403; no sign-up path exists.
- All sidebar items route; collapse state persists; dark/light toggle persists across sessions.
- Dashboard widget order/visibility survives reload and can be restored to default.
- Settings and provider toggles persist server-side; time zone changes displayed timestamps.
- No secret appears in frontend bundle, browser storage, API responses or logs (verified by grep + response inspection).
- Rate limiting returns 429 when exceeded; CORS rejects foreign origins.
- Disclaimer and demo banner visible as specified; Proxy badge component renders with "proxy for" tooltip.
- Testing agent end-to-end pass + backend security tests; docs present.

Risks:
- Auth provider configuration (owner allowlist) — mitigated by server-side check in addition to provider settings.
- Partial TypeScript adoption.
- Scope creep into data modules — strictly prevented.

## 9. Deployment approach
- Emergent deployment (HTTPS, managed MongoDB), optional custom domain.
- Entire app behind owner login; only the sign-in screen is public; no indexing (robots noindex).
- Production secrets set via platform secrets panel; separate preview vs production values.
- Scheduled tasks enabled from Phase 2; backups verified before real research data accumulates.
- Formal security review and performance testing in Phase 8 before relying on it daily.

## 10. Proxy-label rule (approved)
Whenever an ETF or other instrument represents an index, commodity or asset class (e.g. SPY → S&P 500, GLD → gold, USO → WTI, UUP → DXY), the UI shows a PROXY badge with "Proxy for X via Y" and the stored observation carries `proxy_for`. Applies to dashboards, tables, charts, briefings, AI outputs and exports.
