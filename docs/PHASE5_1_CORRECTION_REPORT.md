# Phase 5.1 Correction Report (2026-12-02)

**Status: partially accepted. Version stays at v0.5.0.** Correction A (owner-only access) passed its checks. Correction B (historical returns) fixed the split defect, but the second acceptance review found further return-accuracy defects (listed below), so v0.5.1 has not been applied.

## A. Owner-only access
**Root cause:** `allowed_owner_emails()` added `PREVIEW_TEST_EMAILS` to the owner allowlist in preview. The QA identity therefore passed `require_owner` and read and wrote the single shared owner database.

**Correction**
- `allowed_owner_emails()` now returns `OWNER_EMAIL` only.
- In preview, QA identities (`sandbox_test_emails()`) are authenticated but sent to a separate database, `<DB_NAME>_qa_sandbox`. This is done by a request-scoped database proxy (`core/db.py`, `_ScopedDB`/`use_sandbox`) that is set inside `require_owner`.
- QA identities are rejected entirely in live.
- AI endpoints, which involve paid usage, require `require_true_owner`, so the sandbox gets 403 there.
- The sandbox was seeded once with a copy of public market prices, the instrument directory and collection state only. It contains no owner records.
- Owner data was not changed or deleted.

**Verification (live API plus a direct database check)**

| Check | Result |
|---|---|
| Unauthenticated `/api/watchlists` | 401 |
| Non-owner (`intruder`) `/api/portfolios` | 403 |
| QA `/api/watchlists` | 200, empty sandbox list |
| QA creates a watchlist | Written to the sandbox (owner DB count stayed at 2; sandbox count became 1) |
| QA `/api/ai/status` | 403 |
| Owner access | The code path is unchanged (`OWNER_EMAIL`). Not tested by a live login, because the owner password is private. |

The same rule applies in preview and production. In production the QA identity is rejected.

## B. Historical returns
**Root cause:** the shared reader (`markets/service.py: series_for`) returned raw unadjusted closes and applied no corporate-action check. A stock split (for example 2:1, $100 to $50) was therefore reported as a −50% return in:
- Markets and Sectors
- Asset charts and comparisons
- Portfolio simulations

My first fix also rewrote earlier closes using the provider's adjusted close. The review showed this approach was wrong:
- It confused special dividends with splits.
- It missed 3:2 splits.
- It dropped genuine losses.
- It replaced stored price levels.

**Final correction (`clean_series`)**
- Observations are sorted, kept to one per date, and missing or non-positive price levels are dropped. Negative yields and negative oil prices remain valid.
- Stored values are never rewritten.
- For `eq:`, `etf:` and `oth:` instruments, a one-session move of −28% or more, or +39% or more, is accepted only when the provider's adjusted close shows the same move.
- Otherwise, the history before that date is withheld from return calculations and an explicit note is shown. The note is surfaced in:
  - chart warnings
  - Sectors (`series_notes`)
  - portfolio `data_notes`
- Formulas confirmed:
  - Return = End/Start − 1
  - Normalized = 100 × P/P₀
  - Dates are aligned on common dates only, with no filling.

**Stored data impact:** none of the 50 stored instruments trigger a note, so no existing displayed figure changed. Derived results are calculated on demand, so nothing stored needed invalidation.

## Live reconciliation (stored data, no new provider requests)

| Instrument | Provider | Period | Start | End | Expected | App | Result |
|---|---|---|---|---|---|---|---|
| AAPL (`eq:aapl.us`) | Alpha Vantage | 3M | 2026-09-02, 324.96 | 2026-12-02, 350.95 | +7.9979% | +7.9979% | Pass |
| EEM (`etf:eem.us`) | Alpha Vantage | 1M | 2026-11-02, 61.11 | 2026-12-02, 59.98 | −1.8491% | −1.8491% | Pass |
| S&P 500 (`idx:spx`) | FRED | 1Y | 2025-12-01, 6812.63 | 2026-12-01, 7404.20 | +8.6834% | +8.6834% | Pass |
| AAPL vs S&P 500 comparison | — | 3M | 2026-09-02 | 2026-12-01 | normalized 108.0718 / 96.5774 | same | Pass |
| Portfolio: 60% AAPL / 40% S&P 500, $100k | — | — | 2026-07-13 | 2026-12-01 | $105,814.82 | $105,814.82 | Pass |

Sector ETFs (XL*) have no stored history yet: the EODHD rotation hasn't collected them. EEM was used as the ETF example.

## Tests
- Backend pytest: **74 passed, 0 failed**.
- New tests (`tests/test_phase5_1.py`) cover:
  - prices moving 100→120, 100→80 and unchanged
  - reverse-ordered input and duplicate dates
  - invalid observations
  - negative yields
  - normalized values starting at 100
  - ambiguous 2:1 and 3:2 jumps being withheld
  - a genuine loss confirmed by the adjusted close
  - a genuine move on an index
  - alignment on common dates
  - a known buy-and-hold example (925.0)
  - drawdown
  - QA identity not being an owner
  - QA identity never honoured in live
  - sandbox routing

## External provider requests
SEC 0 · Finnhub 0 · Alpha Vantage 0 · EODHD 0 · OpenAI 0.

## Unresolved findings from acceptance review (iteration 8) — still open
**Return accuracy**
- Portfolios mix currencies without FX conversion (DAX in a USD portfolio).
- Treasury yields are accepted as portfolio holdings or benchmarks and treated as prices.
- Risk is annualized with √252 even when common dates have gaps.
- Sector excess returns check matching start dates but not matching end dates.
- Returns can be spliced across providers when SPY is refreshed from Alpha Vantage.
- Older stored portfolios with duplicate positions are calculated incorrectly.
- Zero tracking error or zero volatility shows as n/a.
- A 100%-cash portfolio cannot be simulated.
- Split notes are not shown in the Markets table, the Overview widget, or in early "insufficient history" responses.

**Security and quotas**
- The QA sandbox can still trigger provider data collection, which shares the owner's provider quota but records usage in the sandbox.

**Tests**
- Endpoint-level isolation tests are not yet written.
- Tests for mixed adjusted and unadjusted data and for benchmark-date compatibility are not yet written.

## Remaining limitations (unchanged backlog)
- Phase 3 live OpenAI validation.
- Economic consensus unavailable.
- Calendar does not reconcile rescheduled dates.
- Provider licensing is personal-use only.
- International asset coverage is limited.
- ETF holdings and individual bond data are unavailable via API.
