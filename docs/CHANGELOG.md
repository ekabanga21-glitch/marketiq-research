# Changelog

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
