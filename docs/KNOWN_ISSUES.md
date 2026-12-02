# Known issues & limitations (Phase 1)

| # | Item | Impact | Plan |
|---|---|---|---|
| 1 | Registration closed (owner account created 2026-12-02) | Sign-up UI removed; Clerk allowlist restricts sign-up to owner email(s); production relay rejects sign-up calls (403); backend refuses any non-owner | Done |
| 2 | Frontend is JavaScript, not TypeScript | Spec preference partly unmet | Introduce TS for new modules if build setup allows |
| 3 | MongoDB instead of PostgreSQL | Platform constraint | Unique indexes + migrations emulate relational guarantees |
| 4 | Rate limiter is in-memory, per backend process | Resets on restart | Adequate for single user |
| 5 | Usage/budget periods use UTC day and UTC calendar month | Labelled in UI | — |
| 6 | Market data not collected | Market widgets show MISSING | Phase 4 |
| 17 | Official RSS feeds carry many items older than 7 days | Classified with reduced freshness (mostly Contextual) | By design |
| 18 | Sector/industry/ticker tags only from provider metadata | Empty for official feeds; filters show "no values" | Phase 3 entity identification |
| 19 | Keyword rules can misclassify | Reasons shown; manual override available | Phase 3 semantic assessment |
| 7 | Production database backup options not yet confirmed | Risk of data loss before Phase 8 | Confirm at first deployment |
| 8 | `PREVIEW_TEST_EMAILS` QA identity exists in the preview environment only | Ignored in production | Remove from preview before go-live if desired |
| 9 | Global historical prices require a paid source | Phase 4–5 blocker | Deferred by owner; see `PRICE_HISTORY_RESEARCH.md` |
| 10 | Market-hours strip is schedule-based (exchange_calendars) | Unscheduled halts/closures not reflected; NYSE extended hours shown as generic 04:00–20:00 ET; future ad-hoc holidays depend on library updates | Labelled "Scheduled hours" in UI |
| 11 | Signed-out session tokens remain valid until expiry (~60 s Clerk default) | Small window | Revisit in Phase 8 security review |
| 12 | Rate limiter keys on first X-Forwarded-For value | Spoofable behind ingress | Revisit in Phase 8 |
| 14 | Fresh production deployment | Owner must create the account once via the owner-setup page (allowlisted email only); it closes automatically | Documented |
| 13 | AI engine inactive by design; model/key/pricing chosen in Phase 3 | No AI functionality | Phase 3 |
| 15 | Shanghai (SSE) holidays are published yearly; exchange_calendars currently covers to 2026-12-31 | Strip shows "Schedule unavailable" for SSE from 2027 until the library is updated | Update `exchange_calendars` when SSE publishes the 2027 calendar |
| 16 | Monthly budget hard-capped at $30 | Raising the cap requires a code change (owner approval) | By design |
| 20 | Phase 2 review backlog | Edited-release refresh, multi-write consistency, failed-request usage records, retry on connection errors, lock renewal, Unclassified tab, error states in event sheet/Top Stories, extra field indexes, per-feed licensing notes | Next maintenance pass |
| 21 | Phase 3 review backlog | Finnhub per-ticker company news (needs Phase 5 watchlists), theme filtering within saved runs, theme regenerate-with-same-evidence, article-level AI sector facets, lock renewal for long batches, token-based input estimate | Next maintenance pass |
| 22 | Phase 4 review backlog | See PRD Phase 4 backlog line (calendar reconciliation, custom ranges, keyboard selection, URL state, freshness indicator, nested job status, IMF designation, quote as-of) | Next maintenance pass |
