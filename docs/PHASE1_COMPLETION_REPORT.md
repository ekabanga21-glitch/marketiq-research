# Phase 1 Completion Report — MarketIQ v0.1.2 (2026-12-02)

Status: **Implemented — awaiting owner approval.** Phase 2 has not started.

## 1. Technical architecture
- **Frontend:** React 19 (CRA + craco, JavaScript), Tailwind + shadcn/ui, TanStack Query, Recharts, dnd-kit, IBM Plex Sans/Mono, dark (spec palette) and light themes.
- **Backend:** Python 3.11, FastAPI, Motor. Package `backend/marketiq/`: `core` (config, db, models, logging redaction, security middleware), `auth` (owner check, registration closure), `api/routers`, `providers` (registry, adapter contract), `usage` (tracking, budget guard), `markets` (exchange schedules), `ai` (inactive engine contract), `migrations`, `exports`.
- **Database:** MongoDB (Emergent-supported substitute for PostgreSQL), unique indexes and numbered migrations.
- **Auth:** Emergent-managed Clerk (email + password) + server-side single-owner authorization.
- **External dependencies at runtime:** Clerk (identity) only. No financial-data or AI provider is called.

## 2. Implemented functionality (verification status)
| Area | Functionality | Verified by |
|---|---|---|
| Access | Owner-only sign-in, sign-out, server-side owner check on every private route, 15-min re-verification, denied-access audit | API tests, UI review |
| Registration | Sign-up UI removed; Clerk allowlist; relay blocks sign-up (403); auto-retry until applied; one-time owner-setup page only on a fresh environment without the owner | API test, UI check; fresh-deployment path **untested** (needs a real deployment) |
| Recovery | "Forgot password"; server-only one-time sign-in link script | Script reviewed; **reset email flow not executed** (would change your password) |
| Shell | Sidebar (18 modules, 3 sections, collapsible), command palette, notifications, theme switch, user menu, last-data-update indicator, clock, disclaimer, demo banner | UI e2e |
| Market hours | NYSE, LSE, Xetra, TSE, HKEX, SSE: local time, Open/Closed, session, next open/close, early close, holidays, DST, lunch breaks; labelled "Scheduled hours" | 9 fixed-instant pytest cases + live UI comparison |
| Overview | 13 widgets: reorder (drag/keyboard/arrows), hide, restore, reset; persisted; honest MISSING states; proxy previews; System Status | UI e2e |
| Scheduled modules | 14 unbuilt modules incl. Market Themes (P3) and Supply Chains (P6) show "Scheduled for Phase N", no actions | UI e2e |
| Settings | Time zone, number format, theme, AI key mode, AI engine status, interval, daily AI limit, monthly budget (cap $30), warning %, demo mode, audit log | API + UI |
| Data Sources | 9-provider registry, activation (approved only), daily limits, CSV export, 8-label Data Status Legend incl. Proxy | API + UI |
| API Usage | Spend estimate, projection, budget guard (warning/suspension), AI daily meter, provider table, chart, history | pytest (isolated DB) + UI |
| AI engine | Tiers, structured-output validation, cache, token/cost tracking, limits, untrusted-content wrapper — **inactive** | pytest with fake client only (no real model) |

## 3. Requested confirmations
- **Data Status Legend:** implemented on Data Sources (Live, Delayed, End-of-day, Historical, Stale, Missing, Demo, Proxy).
- **Proxy labels:** `ProxyBadge` ("Proxy · SPY" with "Proxy for X via Y" tooltip), `proxy_for` on the `Observation` model, previews on Overview widgets.
- **Enabled data providers:** **none.** Finnhub was switched on during automated testing and has been switched back off (recorded in the audit log).
- **External API requests:** **zero** financial-data or AI requests (`api_usage` is empty, no adapter is implemented, AI engine switched off). Only identity-provider (Clerk) calls for sign-in and registration settings were made. The Emergent universal key is present on the server but unused.
- **Public registration:** disabled after the owner account (ekabanga21@gmail.com, verified) was created.
- **Unfinished modules:** all are labelled "Scheduled for Phase N" in the sidebar (P-number) and on their pages.
- **Simulated data:** none. All market widgets show MISSING; demo mode only shows a banner (no demo datasets).

## 4. Files created / modified
Backend (created): `server.py` (rewritten), `clerk_auth.py`, `marketiq/core/{config,db,models,logging,security}.py`, `marketiq/auth/{owner,registration}.py`, `marketiq/api/__init__.py`, `marketiq/api/routers/{workspace,sources}.py`, `marketiq/providers/{registry,base}.py`, `marketiq/usage/service.py`, `marketiq/markets/hours.py`, `marketiq/ai/{config,engine}.py`, `marketiq/preferences.py`, `marketiq/audit.py`, `marketiq/migrations/runner.py`, `marketiq/exports/csv_export.py`, `scripts/owner_recovery.py`, `tests/test_phase1.py`, `tests/clerk_token.py`, `.env.example`; modified `requirements.txt`, `.env` (owner/CORS/rate-limit keys).
Frontend (created): `src/App.js`, `src/App.css`, `src/index.css`, `public/index.html` (rewritten), `src/app/{AppShell,Sidebar,TopBar,CommandPalette,NotificationsPopover,Banners,MarketHoursStrip}.jsx`, `src/app/navigation.js`, `src/context/{ThemeContext,WorkspaceContext}.jsx`, `src/components/auth/ClerkAuthProvider.jsx`, `src/components/data/{DataBadge.jsx,statuses.js}`, `src/lib/{api,format}.js`, `src/features/auth/{AuthPages,AccessGate}.jsx`, `src/features/overview/{OverviewPage,WidgetCard,SystemStatusBody}.jsx`, `widgets.js`, `src/features/scheduled/ScheduledPage.jsx`, `src/features/data-sources/{DataSourcesPage,DataStatusLegend}.jsx`, `src/features/usage/ApiUsagePage.jsx`, `src/features/settings/{SettingsPage,AuditLog,AiEngineStatus}.jsx`; modified `tailwind.config.js`, `package.json`.
Root: `README.md`, `docs/*` (ARCHITECTURE, ARCHITECTURE_REVIEW, ENVIRONMENT, MIGRATIONS, BACKUP_RESTORE, TESTING, DATA_SOURCES, PRICE_HISTORY_RESEARCH, ROADMAP, CHANGELOG, KNOWN_ISSUES, this report), `scripts/{backup,restore}.sh`, `.gitignore`.

## 5. Database entities
| Collection | Purpose | Key indexes |
|---|---|---|
| `schema_migrations` | Applied migrations | `migration_id` unique |
| `owner_identity` | Verified owner per environment | (`user_id`,`env`) unique |
| `user_preferences` | Settings | `user_id` unique |
| `dashboard_layouts` | Widget order/visibility | `user_id` unique |
| `provider_configs` | Activation + daily limits | `provider_id` unique |
| `api_usage` | Request/token/cost records | `occurred_at`, (`provider_id`,`occurred_at`) |
| `notifications` | In-app notifications | (`user_id`,`created_at`) |
| `app_logs` | Audit log (redacted) | `created_at` |
| `ai_analyses` | AI cache (empty until Phase 3) | `cache_key` unique, (`task`,`created_at`) |

## 6. Backend endpoints (all under `/api`)
Public: `GET /health`, `GET /clerk/config`, `GET /auth/registration`, `/__clerk/*` (production relay; sign-up blocked).
Owner-only: `GET /me`; `GET|PUT /preferences`; `GET|PUT|DELETE /dashboard/layout`; `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`; `GET /system/status`; `GET /audit`; `GET /markets/hours`; `GET /providers`, `PATCH /providers/{id}`, `GET /providers/export.csv`; `GET /usage/summary`; `GET /ai/status`.

## 7. Tests actually executed
- **Backend pytest (`tests/test_phase1.py`): 31 run — 31 passed, 0 failed.** Covers log redaction, rate limiter, budget math, CSV formula-injection guard, preference validation (time zone, interval, $30 budget cap), idempotent migrations, adapter retry + usage tracking + daily-limit suspension, owner-scoped monthly-budget suspension, AI engine (inactive refusal; cache hit; token/cost record; schema-invalid output rejected; untrusted-content wrapper), 11 private endpoints → 401, security headers, 13 market-hours cases (DST, pre-market, holiday, weekend, half-days, Tokyo/HK lunch breaks, London auction, Xetra holiday, SSE beyond published calendar), sign-up relay → 403.
- **Manual API checks:** owner 200; non-owner 403; unauthenticated 401; unapproved provider activation 409; invalid time zone 422; registration `closed`; providers enabled 0; usage history 0.
- **Automated end-to-end review (UI + API + code review): 3 iterations.** Findings fixed across iterations: cache cleared on sign-out; Settings no longer overwrites other changes (theme/demo apply immediately, edits during save preserved); Settings retry state; owner re-verification; production owner-lockout risk; registration retry with backoff; market status wording; stale market-hours indicator; access-log formatting.

## 8. Security findings (open)
| Finding | Risk | Plan |
|---|---|---|
| Session token valid ~60 s after sign-out | Low | Phase 8 |
| Rate limiter keys on first `X-Forwarded-For` | Medium (limit evasion) | Phase 8 |
| Owner re-verification window 15 min | Low | Phase 8 |
| Preview environment honours one QA identity | Preview only; ignored in production | Remove before go-live if desired |
| Fresh deployment: setup page state is read once at page load | Low (reload fixes) | Phase 8 |

## 9. Authentication verification
Unauthenticated → 401 on all 11 private endpoints (pytest). Non-owner verified account → 403 + audit entry. Owner/QA owner → 200. Direct sign-up via relay → 403. `/sign-up` → redirects to `/sign-in`; no sign-up link.

## 10. Database persistence verification
Preferences, dashboard layout, provider activation/limits, notifications read state and audit entries persist across reloads and new sessions (API + UI). Migrations idempotent. Backup archive created by `scripts/backup.sh`.

## 11. External API usage & operating cost
External financial/AI requests: **0**. Phase 1 adds **$0/month** in external costs. Emergent hosting is billed separately. No paid subscription purchased or activated.

## 12. Known limitations
MongoDB instead of PostgreSQL; JavaScript frontend; no external data collected; usage periods in UTC; market status is schedule-based (unscheduled halts not shown; SSE calendar published yearly — shows "Schedule unavailable" from 2027 until the library is updated); production backup options to confirm at deployment; historical price provider deferred; AI inactive until Phase 3; budget hard-capped at $30; Excel exports from Phase 5. Full list: `KNOWN_ISSUES.md`.

## 13. Outstanding issues
- Smaller UI items from the automated review (phone tap for market-hours details, AI status panel error state, Shanghai closing-call label) are logged for later.
- Fresh-deployment owner-setup path and password-reset email path not executed end-to-end.

## 14. Manual verification instructions
1. Open the app → sign-in page; no sign-up link; `/sign-up` returns to sign-in.
2. Sign in with ekabanga21@gmail.com.
3. Market strip: check New York, London, Frankfurt, Tokyo, Hong Kong, Shanghai against the exchanges' published hours; hover a market for details.
4. Overview: hide a widget, reload, restore via "Manage widgets", "Reset layout".
5. Theme switch in the top bar, reload — persists.
6. Ctrl+K → "themes" → Market Themes shows "Scheduled for Phase 3".
7. Data Sources: all providers show Disabled; NewsAPI/Treasury/BLS/BEA show Locked; legend lists 8 labels; Export CSV.
8. API Usage: $0.00 spend, empty history.
9. Settings: AI engine "Inactive — activation in Phase 3"; try a monthly budget of 31 → rejected; change time zone → timestamps update; open the audit log.
10. User menu → Sign out → back to sign-in.
