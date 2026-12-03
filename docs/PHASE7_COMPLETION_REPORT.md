# Phase 7 Completion Report — Briefings, Alerts and Automation

**Status:** Phase 7 is implemented, but acceptance is pending. **The accepted release version is still v0.5.1.** Phase 6 acceptance is still pending, and this release is not production-ready.

## Implemented functionality

### P0 — Briefings (done)
- **Daily and weekly briefings** are built by deterministic rules from stored data only (`backend/marketiq/automation.py`).
- **Covered period**
  - A daily briefing covers the 24 hours ending at the configured briefing time (default 07:00, America/New_York).
  - A weekly briefing covers the 7 days ending at that time.
  - A manual "latest" briefing covers the window ending at the moment it is generated.
  - A backdated briefing uses only observations dated on or before its period end. Later data never leaks in.
- **Sections**
  - Material news: owner override, then AI classification, then rule-based classification. Shown as "not verified market impact".
  - Global equities.
  - Treasury yields and credit, shown in basis points.
  - Commodities, currencies and volatility.
  - US sector ETF proxies.
  - Macro releases, selected by publication date, with the previous value.
  - Watchlist news and filings.
  - SEC filings.
  - Research activity.
  - Stored weekly themes (weekly briefings only). No new themes are generated.
  - Upcoming medium- and high-importance FRED releases. These have a scheduled date only; no time of day and no consensus.
- **Calculations** reuse the existing `service.series_for` (discontinuity and provider safeguards) and `calc.change`.
  - Stale observations are omitted and listed under limitations. Older data is never substituted.
  - Missing data is listed under limitations and never shown as zero.
- **Each observation** carries its observation date and a source reference: an in-app link, plus the SEC URL for filings.
- **Each briefing** records its generation time, covered period, trigger (manual or scheduled) and data limitations.
- **Portfolio performance is omitted entirely**, because unverified security types are an open defect. Earnings dates and consensus figures are not available on current plans.
- **Snapshots:** each briefing is stored as a dated snapshot and is never rewritten. A unique `period_key` stops duplicate scheduled briefings for the same period. Manual briefings are separate snapshots labelled "manual".
- **UI (`/briefings`):**
  - Generate daily or weekly.
  - History with type and date filters.
  - Detail view.
  - Copy as Markdown and download a `.md` file.

### P1 — Alerts (done)
- **Rules:** create, enable or disable, and remove. At most 50 rules.
- **Watchlist news:** notifies on newly stored material (or material plus emerging) events involving instruments on a watchlist.
- **Price**
  - Modes: one-day move of at least ±%, close at or above a level, close at or below a level.
  - Uses the latest valid stored close.
  - Not evaluated when data is stale, missing, or crosses a gap or discontinuity; the reason is shown on the rule.
  - Notifies when the condition starts to hold, and resets once it no longer holds.
  - Percentage-change mode is rejected for yields and spreads.
  - Instruments with no stored prices are rejected; no provider request is made.
- **Event**
  - Reminders for releases within N days. Dates are labelled as provider-scheduled, not independently confirmed.
  - Notifies on newly stored SEC filings for watchlist instruments.
- **System**
  - Failed or errored news-collection runs.
  - Repeated provider errors (`collection_state.error_count` ≥ 3).
  - Daily provider quota at or above 80%.
- **Notification centre (`/alerts`)**
  - Each notification shows its type, rule, entity, triggering observation date, source link, creation time, and read/unread status.
  - You can filter by type or unread, mark one as read or unread, mark all as read, and evaluate now.
- **Deduplication:** a unique `dedupe_key` (rule plus event, filing, observation date or release id) means the same trigger never notifies twice.

### P2 (done)
- **Research monitoring:** newly stored events and filings for instruments in active research projects. These are worded as "potentially relevant — not a verified change to any thesis". Research and supply-chain records are never modified.
- **Scheduling**
  - One shared cron job, `automation` (`*/15 * * * *` → `POST /api/jobs/automation`), reusing the existing webhook-secret and `cron_runs` dedupe pattern.
  - A lock in `job_locks` prevents overlapping runs.
  - Settings: daily time, weekly day, time zone, enabling briefings and alerts, and the alert interval (15 minutes or more).
  - The status panel shows the last run, next daily and weekly times, status and last error.
- **Overview:** the existing "Daily Intelligence Briefing" widget slot now shows the latest daily briefing, the unread alert count, recent alerts and upcoming known events.

## Deferred
- Alerts for market themes, consensus revisions and supply-chain disruptions.
- Quiet hours.
- Earnings-date reminders (no authorized earnings calendar).
- Email, SMS and push notifications (out of scope).

## Existing infrastructure reused
News events and their quality classification, the markets service and its calculations, the catalog, FRED calendar assembly, the macro observation store, watchlists, the instrument master, SEC filings, research projects and activity, theme runs, usage summary, `collection_state`, ingestion runs, `job_locks`, the cron webhook pattern, `require_owner`, the scoped sandbox database, and the existing UI components (`PageHead`, `Pick`, the overview widget card).

## Files
- **New**
  - `backend/marketiq/automation.py`
  - `backend/marketiq/api/routers/automation.py`
  - `backend/tests/test_phase7.py`
  - `frontend/src/features/briefings/{BriefingsPage,AlertsPage,BriefingWidget}.jsx`
- **Modified**
  - `backend/marketiq/api/__init__.py`
  - `backend/marketiq/core/db.py` (indexes)
  - `.emergent/crons.yml`
  - `frontend/src/app/{AppShell.jsx,navigation.js}`
  - `frontend/src/features/overview/{widgets.js,WidgetCard.jsx}`
  - `README.md`, `docs/ROADMAP.md`, `docs/CHANGELOG.md`

## Verification
- **Phase 7 tests: 11 passed.** These use isolated pytest databases and block network access. They cover:
  - Briefing sections, source references and limitations.
  - Daily and weekly reporting periods, and backdated cut-off.
  - Missing and stale data handling.
  - Scheduled deduplication and snapshot preservation.
  - Overlap lock.
  - Threshold crossing and reset.
  - Rejection of stale and discontinuous prices.
  - Watchlist, research, event and system alerts, and their deduplication.
  - Scheduler name validity and uniqueness.
  - Every endpoint enforcing owner access, and the cron endpoint rejecting unauthenticated calls (401).
  - Rule validation.
- **Full backend regression: 138 passed** on 2 of 3 runs. In the other run, the existing Phase 6 test `test_supply_chain_identity_relationships_quant_graph` failed intermittently under parallel execution. It has been added to the backlog and was not investigated.
- **Scheduler:** the `automation` job is registered and ran on the owner database at 2026-12-03 01:15 UTC.
  - Status: success.
  - It created one scheduled daily briefing for 2026-12-02 and evaluated alerts (no rules yet).
  - It made 0 provider requests.
- **Focused browser check** with the QA sandbox account:
  - The Briefings page showed history, a 12-section detail view, and the observation date and source on each item.
  - The Alerts page showed rule creation, the toggle and the scheduling panel.
  - The Overview widget showed the latest briefing and the unread count.
  - The sandbox briefing was written only to the sandbox database. The owner database was untouched apart from its own scheduled job.
- **One issue was found and fixed during the check:** a manual "Generate daily" covered the previous scheduled window, which made today's news look empty. It now covers the 24 hours ending at the moment it is generated.

## External requests and cost
Phase 7 made **0** provider requests and **0** OpenAI requests. Additional API spend: **$0**.

## Known limitations
- Upcoming events come from the FRED release calendar only: a date with no time of day and no consensus.
- Sector rows are empty until SPY and sector ETF history is collected.
- Next run times are the next eligible 15-minute scheduler tick at or after the configured time.
- The QA sandbox has no copy of the economic calendar, so its upcoming-events list is empty.

## Outstanding critical defects (unresolved, carried forward)
- Missing or unknown verified security types may still qualify for portfolio simulations. Phase 7 omits portfolio data entirely for this reason.
- International daily risk metrics are unavailable without verified non-US exchange calendars.
- Four corrected Phase 6 evidence-integrity browser workflows still need focused retesting.
- Live OpenAI validation is deferred.
