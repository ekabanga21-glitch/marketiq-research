# Changelog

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
