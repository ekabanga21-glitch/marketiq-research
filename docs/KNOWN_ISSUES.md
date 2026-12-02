# Known issues & limitations (Phase 1)

| # | Item | Impact | Plan |
|---|---|---|---|
| 1 | Clerk's sign-up page can create an account for any email | Such accounts are refused (403) by the backend and audit-logged; no data is exposed | Accepted; owner needs sign-up once |
| 2 | Frontend is JavaScript, not TypeScript | Spec preference partly unmet | Introduce TS for new modules if build setup allows |
| 3 | MongoDB instead of PostgreSQL | Platform constraint | Unique indexes + migrations emulate relational guarantees |
| 4 | Rate limiter is in-memory, per backend process | Resets on restart | Adequate for single user |
| 5 | Usage/budget periods use UTC day and UTC calendar month | Labelled in UI | — |
| 6 | No external data collected | All market widgets show MISSING | By design until Phases 2/4 |
| 7 | Production database backup options not yet confirmed | Risk of data loss before Phase 8 | Confirm at first deployment |
| 8 | `PREVIEW_TEST_EMAILS` QA identity exists in the preview environment only | Ignored in production | Remove from preview before go-live if desired |
| 9 | Global historical prices require a paid source | Phase 4–5 blocker | See `PRICE_HISTORY_RESEARCH.md` |
