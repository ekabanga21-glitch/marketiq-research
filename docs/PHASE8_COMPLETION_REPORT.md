# Phase 8 Completion Report

**Outcome:** Phase 8 is implemented and stopped at a stable checkpoint. **v1.0.0 has not been prepared; the accepted version is still v0.5.1.** Five HIGH defects remain (see `RELEASE_READINESS.md`). Nothing has been deployed.

## Corrections implemented
1. **Portfolio security types:** directory holdings and benchmarks now need a verified security type (`VERIFIED_TYPES` in `research.py`). Existing portfolios are kept; affected simulations are disabled with an explanation.
2. **International risk:** `nyse_issue` suppresses daily volatility, beta, Sharpe ratio, tracking error and information ratio for non-US indices and for directory listings on unverified venues (anything not on a NYSE-session MIC).
3. **Evidence integrity:**
   - Archiving a documented relationship now demotes the research evidence that cites it and revalidates the dependent facts.
   - The source index for a new replacement source is no longer shifted twice.
4. **Price alerts:** rules are skipped when the latest stored close is invalid or recent history has a discontinuity.
5. **AI release gate:** `AI_LIVE_VALIDATION_AUTHORIZED` must be set before any AI request can run.
6. **Intermittent test (`test_supply_chain_identity_relationships_quant_graph`):** the root cause was environmental. The preview mongod aborted 120 times with "Too many open files" (file limit 1024), dropping connections mid-test.
   - The limit was raised at runtime to 65536; it resets if the preview pod restarts.
   - Throwaway test databases are now dropped at the end of each session.
   - No assertion was weakened.

## Files modified
- `backend/marketiq/api/routers/research.py`
- `backend/marketiq/research/analytics.py`
- `backend/marketiq/api/routers/supply.py`
- `backend/marketiq/automation.py`
- `backend/marketiq/ai/engine.py`
- `frontend/src/features/supply/SupplyChainPage.jsx`
- Tests: `tests/conftest.py`, `tests/test_phase3.py`, `tests/test_phase5_1.py`, `tests/test_phase6.py`, `tests/test_phase7.py`
- Docs: the four Phase 8 documents, `PROVIDER_LICENSING.md`, README, roadmap, changelog

## Verification
- **Backend regression: 144 passed, 0 failed, 0 skipped**, on 5 consecutive full runs. The previously intermittent test passed 5 out of 5 times in isolation.
  - All backend tests run against isolated pytest databases. Providers and AI are mocked, and network access is blocked in the Phase 7 tests.
- **Security:** checked live on the preview, with no secret values printed.
  - Unauthenticated requests get 401.
  - A signed-in non-owner gets 403 on 8 private routes.
  - The sandbox gets 403 on the 3 collection and refresh routes.
  - The 3 cron endpoints return 401 without the secret or with a wrong one.
  - No tracked secrets; no secrets in logs; no `.env` in git history.
- **Scheduler:** `automation` ran successfully on the owner database at 01:15 and 01:30 UTC. One scheduled briefing was created per period, with 0 provider requests.
- **Focused review (iteration 12):** this was a code review. It reported 9 HIGH and 27 MEDIUM findings.
  - 4 were fixed: R-BUG-265, R-BUG-280, R-BUG-283 and R-BUG-286. The requested documents were also created.
  - **The browser verification of the evidence workflows was not confirmed by this run**, so it remains outstanding.

## Provider and scheduler status
- **No market history yet:**
  - SPY and the 11 sector ETFs: 0 observations.
  - Gold and silver: 0 observations. EODHD's daily quota is used up by other instruments.
- **Blocked:** FRED ICE BofA spreads return 403.
- **News collection:** 1 failed news ingestion run recorded.
- **Market collection:** runs are on schedule.
- **Quotas:** enforced (`check_allowance`).

## External requests and cost
Phase 8 made **0** provider requests and **0** OpenAI requests. Additional API spend: **$0**.

## Remaining blockers and deferred work
- **HIGH:** R-BUG-281, R-BUG-282, R-BUG-291, R-BUG-297 and R-BUG-264.
- **Not yet done:** browser retest of the evidence workflows; owner acceptance; deployment.
- **MEDIUM items** are listed in `KNOWN_LIMITATIONS.md`.
