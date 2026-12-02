# Phase 1 Completion Report — MarketIQ v0.1.1 (2026-12-02)

## 1. Implemented functionality
- Owner-only access: Emergent-managed Clerk (email + password); backend `require_owner` on every private route; owner email re-verified against Clerk every 15 minutes; denied attempts audit-logged.
- Registration closed: no sign-up UI (`/sign-up` → `/sign-in`); Clerk allowlist restricts sign-up to `OWNER_EMAIL`; production relay rejects sign-up calls (403) once the owner exists. A fresh deployment (owner not yet created in the live identity instance) opens a one-time owner-setup page limited to the allowlisted email, which closes automatically after the owner signs in.
- Owner recovery: "Forgot password" (email code); server-only `backend/scripts/owner_recovery.py` one-time sign-in link; documented in `BACKUP_RESTORE.md`.
- Workspace shell: collapsible three-section sidebar (16 modules), command palette, notification center, dark/light themes, user menu, last-data-update indicator, owner-time-zone clock, disclaimer strip, demo-mode banner.
- Market-hours strip: New York (NYSE), London (LSE), Tokyo (TSE) — local time, Open/Closed, session (pre-market, after-hours, auctions, morning/afternoon, lunch break), next open/close countdown, early-close flag; DST, weekends, holidays and half-days from `exchange_calendars`; labelled "Scheduled hours"; stale indicator on refresh failure; registry-based for future exchanges.
- Overview: 13 widgets, drag/keyboard/arrow reorder, hide, restore, reset (persisted); honest MISSING states; proxy label previews; System Status widget (phase, environment, providers, migrations, registration state, roadmap).
- Scheduled-phase views for 12 unbuilt modules (scope from master spec, no actions).
- Settings: time zone, number format, theme, AI key mode, collection interval, daily AI limit, monthly budget, warning threshold, demo mode; saves only edited fields; audit-log viewer.
- Data Sources: registry of 9 providers (coverage, freshness, limits, licensing, cost, key status, phase), manual activation, per-provider daily limits, approval locks, CSV export, 8-label data-status legend incl. Proxy.
- API Usage: usage records, monthly spend estimate and projection, budget guard (warning + automatic suspension), daily AI meter, per-provider table, daily chart, history.
- Provider adapter contract (standard `Observation` with data status + `proxy_for`, retries with backoff, request tracking, allowance check).
- Security baseline: CORS restriction, per-IP rate limiting, security headers, Pydantic validation, log redaction, OpenAPI docs disabled, CSV formula-injection guard.
- Persistence: MongoDB collections with indexes, numbered migrations, backup/restore scripts.

## 2. Architecture
React 19 + Tailwind + shadcn/ui + TanStack Query + Recharts + dnd-kit → FastAPI (`/api`, `marketiq/` package: core, auth, api, providers, usage, markets, migrations, exports) → MongoDB. Details: `ARCHITECTURE.md`.

## 3. Database persistence verification
| Check | Result |
|---|---|
| Preferences saved via PUT survive reload / new session | Pass (API + UI) |
| Dashboard layout order/visibility persisted; DELETE restores default | Pass |
| Provider activation + daily limits persisted; audit + notification written | Pass |
| Migrations idempotent (`0001_provider_configs` applied once) | Pass (pytest) |
| Usage records aggregate into summary; suspension enforced | Pass (pytest, isolated DB) |
| Backup script produces archive | Pass (`/app/backups/marketiq-*.archive.gz`) |

## 4. Tests performed and results
- Backend pytest `tests/test_phase1.py`: **23 passed** (redaction, rate limiter, budget math, CSV injection, preference validation, migrations, adapter retry/tracking/daily-limit, budget suspension, 401 on 8 private endpoints, security headers, market-hours fixed-instant cases incl. DST/holiday/weekend/half-day/lunch/auction, sign-up relay 403).
- Manual API checks: owner 200, non-owner 403, unauthenticated 401, NewsAPI activation 409, invalid time zone 422, sign-up relay 403, `registration: closed`.
- Direct Clerk sign-up attempt from a script: rejected (403).
- Automated end-to-end review: iteration 1 and 2 (UI + API). Findings fixed: query cache cleared on sign-out; Settings no longer overwrites other changes; Settings retry state; owner re-verification; production owner-lockout risk; market status wording (Open/Closed + session); stale market-hours indicator.

## 5. Security findings (open, accepted for Phase 8 review)
- Session tokens remain valid until expiry (~60 s) after sign-out.
- Rate limiter keys on the first `X-Forwarded-For` value (spoofable).
- Owner re-verification window is 15 minutes.
- Preview environment honours one QA identity (`PREVIEW_TEST_EMAILS`); ignored in production.

## 6. Outstanding limitations
See `KNOWN_ISSUES.md`: MongoDB substitution, JavaScript frontend, no external data yet, UTC usage periods, schedule-based market status, production backup options to confirm, historical price provider deferred, ChatGPT model/key decision pending, monthly budget input allows up to $500.

## 7. Estimated operating-cost implications
Phase 1 adds **$0/month** in external costs (no external API calls; exchange calendars are an open-source library). Emergent hosting is billed separately.

## 8. Manual verification (owner)
1. Open the app → sign-in page, no sign-up link; visiting `/sign-up` returns to sign-in.
2. Sign in with ekabanga21@gmail.com → Overview.
3. Market strip: compare New York/London/Tokyo status with the exchanges' published hours.
4. Overview: hide a widget, reload, restore via "Manage widgets", reset layout.
5. Toggle theme, reload — it persists.
6. Ctrl+K → type "usage" → open API Usage.
7. Data Sources: activate Finnhub → notification appears; NewsAPI shows "Locked"; legend shows 8 labels; export CSV.
8. Settings: change time zone → timestamps update; open Security & audit log.
9. User menu → Sign out → returns to sign-in.
10. Sign-in → "Forgot password" flow is available (do not need to complete).
