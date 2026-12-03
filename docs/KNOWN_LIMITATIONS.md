# Known Limitations and Defect Backlog (Phases 1–8)

## Unresolved implementation defects (found in the review on 2026-12-03, iteration 12)

**HIGH**
1. **Briefings and price alerts:** a one-day change is accepted when the gap between observations is up to five calendar days. NYSE session adjacency is not verified (R-BUG-281).
2. **Supply-chain relationships:** when a relationship is demoted, the evidence snapshot keeps the old "documented" status. A later restore could rely on stale text (R-BUG-282).
3. **Delayed scheduled briefings:** if a run is delayed, the market cut-off is compared by calendar date only. A delayed run can include closes from after the stated cut-off (R-BUG-291).
4. **Briefing macro section:** the FRED "realtime start" (vintage) date is treated as the release date. Older data can look newly published (R-BUG-297).
5. **Research output editor:** the warning about suspended records appears only in the Markdown export (R-BUG-264).

**MEDIUM** (summary)
- Weekly briefings never show stored themes: the briefing looks for a run status that theme generation never stores.
- In-app source links use query parameters that the News, Markets and Research pages ignore.
- Markdown exports drop in-app links.
- One alert query ignores AI and owner quality overrides.
- A commodity with a zero base price breaks briefing formatting.
- Events added to an existing news group do not trigger alerts.
- No alert fires when an economic release is published (only upcoming reminders).
- The header notification bell and the Alerts inbox are separate.
- Price-threshold deduplication is keyed by date, so a second crossing on the same date is missed.
- Duplicate alert rules are possible, and removing a rule asks for no confirmation.
- Several indexes are missing for alert, briefing and filing date queries.
- The benchmark is validated only after the history-length check.
- Market-collection failures produce no immediate system alert.
- Catalog instruments on watchlists are not resolved to tickers.
- The new pages do not show error states.
- The scheduling status does not refresh automatically.
- DAX and Ibovespa are labelled "price return", but they are total-return indices.
- The themes page does not show the AI release gate.

## Fixed in Phase 8
- **Security types:** portfolio holdings and benchmarks from the instrument directory now need a positively verified type: Common Stock, ADR or REIT for equities, ETP for ETFs.
  - Missing, generic, unknown or unsupported types (warrants, rights, units, preference shares, "PUBLIC", and 813 records with no type) are rejected.
  - Existing portfolios are kept; their simulations are disabled with an explanation.
- **International risk:** daily risk figures (volatility, beta, Sharpe ratio, tracking error, information ratio) are suppressed unless every series trades on verified NYSE-session venues.
  - Non-US catalog indices, and directory listings on OTC or unknown venues, are excluded.
  - Period price return and drawdown are still shown.
- **Archived relationships:** archiving a documented relationship now demotes the research evidence that cites it and suspends the dependent facts.
- **Exposure sources:** a quantitative exposure that cites a newly added replacement source now points at the correct source (the index was being shifted twice).
- **Price alerts:** a rule is no longer evaluated when the latest stored close is invalid, or when there is an unverified discontinuity in the last 30 days.
- **AI release gate:** AI requests are refused unless `AI_LIVE_VALIDATION_AUTHORIZED=true` is set.
- **Intermittent test failures:** the root cause was the preview MongoDB crashing (fassert after "Too many open files"; soft limit of 1024 file descriptors; 120 crashes logged).
  - The limit was raised at runtime to 65536. **This resets if the preview pod restarts.**
  - Leftover test databases are now dropped at the end of each test session.
  - This was an environment fault, not an application defect.

## Accepted data limitations
- **Exchange calendars:** only the NYSE calendar is available. International daily risk is unavailable.
- **Missing histories:** SPY, the 11 sector ETFs, gold and silver have **0 stored observations**. The EODHD free plan allows about 18 requests/day, which goes to other instruments first. Sector figures and the SPY benchmark are therefore unavailable.
- **Credit spreads:** the ICE BofA spread series return FRED HTTP 403 (licensing restriction).
- **History depth:** the free plans give about 1 year (EODHD) and about 100 days (Alpha Vantage) of history.
- **Price basis:** prices are unadjusted. Returns are price returns, not total returns. No currency conversion is applied.
- **Not available on current plans:** consensus estimates, earnings dates and ETF holdings look-through.
- **AI:** not live-validated and disabled by the release gate.
- **Licensing:** personal use only (see `PROVIDER_LICENSING.md`).
