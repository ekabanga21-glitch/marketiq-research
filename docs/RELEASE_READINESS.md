# Release Readiness (2026-12-03)

**Decision: v1.0.0 is NOT prepared. The accepted version is still v0.5.1.**
Five HIGH-severity integrity defects remain in enabled functionality (briefings, alerts, research outputs and evidence snapshots), so the release criterion "no unresolved critical defect in enabled functionality" is not met. Nothing has been deployed.

## Capability status

| Capability | Status | Notes |
|---|---|---|
| Owner sign-in and authorization | **Verified** | Checked live on the preview: unauthenticated requests get 401; a signed-in non-owner gets 403 on every private route tested; owner registration is closed. |
| Preview QA sandbox isolation | **Verified** | The sandbox uses a separate database; collection and directory refresh return 403 for it. The sandbox identity is never honoured in live (`environment()=="live"` turns it off). |
| Scheduler endpoints | **Verified** | All three cron endpoints return 401 without the secret or with a wrong one. Runs are deduplicated by run id; job names are valid and unique; locks expire. |
| Secrets in the repository | **Verified** | No `.env` file tracked or present in git history. No key patterns in tracked files. No secrets in the backend logs. |
| News, Markets, Macro, Calendar | Available with limitations | SPY, sector ETF, gold and silver histories are missing; ICE BofA spreads blocked (403). |
| Asset Explorer, Watchlists | Available with limitations | Covered by regression tests. |
| Model portfolios | Available with limitations | Only verified security types are accepted. Daily risk only on US sessions. Price returns only. |
| Research Workspace and evidence integrity | Available with limitations | Covered by backend tests. **The browser verification requested in this phase was not confirmed.** R-BUG-264 and R-BUG-282 are open. |
| Supply chain | Available with limitations | Archive and source-index fixes are in. R-BUG-282 is open. |
| Corporate filings | Available with limitations | Sanitized, bounded, validated SEC destinations. |
| Briefings | **Release blocker** | R-BUG-281, R-BUG-291 and R-BUG-297. |
| Alerts | **Release blocker** | R-BUG-281. The other alert findings are MEDIUM. |
| AI features | Disabled pending validation | Release gate is on; no live AI requests. |
| Professional or client-facing use | Not approved | Licensing restrictions apply. |

## Remaining work for v1.0.0
1. Fix the five HIGH findings listed in `KNOWN_LIMITATIONS.md`.
2. Retest the evidence workflows in the browser.
3. Owner acceptance.
4. Deployment, which requires separate owner authorization.
