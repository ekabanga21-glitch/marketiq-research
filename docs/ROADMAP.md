# Roadmap

Each phase: defined scope → implementation → functional & security testing → acceptance criteria → documentation → known limitations → owner approval before the next phase.
Budget: total operating cost $15–30/month (excluding Emergent development costs). No paid data subscription without explicit owner approval.

| Phase | Original scope (master specification) | Approved additions (2026-12-02) | Status |
|---|---|---|---|
| 1 | Application foundation | Market-hours strip (6 exchanges), registration closure, AI engine contract (inactive) | Complete (approved 2026-12-02) |
| 2 | Financial news ingestion, caching, search, event grouping | News quality assessment; market-noise filtering; source credibility; information novelty; financial materiality; duplicate detection; event grouping; confirmed reporting vs speculation vs commentary | Implemented — awaiting owner review |
| 3 | AI news intelligence & analysis | **Market Themes & Narratives module**: daily/weekly/monthly/annual themes; global/regional/sector/industry filters; emerging, accelerating, established, fading and structural narratives; supporting evidence and counterarguments; direct and indirect financial implications. AI model selection, pricing and key configuration | Not started |
| 4 | Market & macroeconomic data | Economic consensus estimates; economic forecasts; forecast revisions; economic surprises; historical price provider evaluation (EODHD candidate, deferred); compact market dashboard refinement | Not started |
| 5 | Asset Explorer, watchlists, model portfolios | Corporate consensus estimates; revenue and EPS forecasts; earnings revisions; management guidance; estimate dispersion; forward valuation metrics | Complete (v0.5.1, incl. 5.1 corrections); estimate dispersion/revisions/guidance unavailable on current provider plans |
| 6 | Research notebook, filings, AI research assistant | **Supply Chains module**: upstream suppliers; downstream customers; industry and geographic dependencies; supply disruptions; direct and indirect financial implications; evidence-supported company relationships; historical narrative analysis | Implemented, acceptance pending (see PHASE6_COMPLETION_REPORT.md) |
| 7 | Briefings, alerts, scheduled automation | Emerging market-theme alerts; significant consensus-revision alerts; supply-chain disruption alerts; daily and weekly intelligence briefings | Implemented (core); acceptance pending. Deferred: theme, consensus-revision and supply-disruption alerts, quiet hours, earnings-date alerts |
| 8 | Integration, security review, performance testing, deployment | Data-quality validation; AI analytical-reliability testing; security review; performance optimisation; production deployment | Not started |

Notes
- Consensus estimates and forecasts (Phases 4–5) generally require licensed data; free coverage is limited. Provider options will be assessed with costs before implementation.
- Market Themes (P3) and Supply Chains (P6) appear in the sidebar as clearly labelled scheduled modules.

## Release backlog (carried forward, unresolved)
- Missing/unknown verified security types may still qualify for portfolio simulations (Phase 5/6 defect).
- International daily risk metrics unavailable without verified non-US exchange calendars (NYSE calendar applied to all).
- Four corrected Phase 6 evidence-integrity browser workflows need focused retesting.
- Live OpenAI validation deferred.
- Intermittent test `test_phase6.py::test_supply_chain_identity_relationships_quant_graph` (fails ~1 in 4 runs under parallel execution; test isolation issue, not investigated in Phase 7).

## Phase 8 (2026-12-03)
Checkpoint reached; v1.0.0 blocked by 5 HIGH findings (docs/KNOWN_LIMITATIONS.md). Previous backlog items for security types, international risk and the flaky test are resolved/root-caused.
