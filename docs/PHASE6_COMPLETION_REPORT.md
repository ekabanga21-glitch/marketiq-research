# Phase 6 Completion Report — Research Workspace, Corporate Filings, Supply Chain Intelligence (2026-12-03)

**Status: implemented; development acceptance pending. The version stays at v0.5.1** until the open HIGH findings below are resolved, as the authorization requires. Phase 7 has not been started.

## Implemented, by priority
**P0 — Research Workspace** (`/notebook`)
- **Projects**
  - Seven project types and five statuses.
  - Fields: question, objectives, scope, linked instruments (validated), sectors, industries, regions, tags, notes and conclusions.
  - Search, type and status filters. Archiving via status; soft delete.
- **Structured records**
  - Thesis, supporting and contradictory evidence, assumptions, observations, drivers, catalysts, risks, open questions and conclusions.
  - Each record is labelled **fact / owner assumption / interpretation / AI-generated**.
  - A *fact* must link a primary or secondary source from the same project. An assumption cannot become a fact without one.
  - AI-generated records can only come from an accepted assistant draft.
- **Activity history:** a timestamped project activity log.
- **Evidence library**
  - Reference types: news articles, news events, SEC filings, filing excerpts, XBRL statement values, FRED observations, market closes, asset profiles, supply-chain relationships, asset assumptions, watchlist notes, research notes, owner-entered external sources.
  - Provenance (title, organization, URL, date, entity, excerpt) is **resolved server-side from the stored record**; client-supplied titles are ignored.
  - Market, macro, statement and excerpt values are saved as dated **snapshots**; asset profiles are **references** to current data.
  - Classifications: primary, secondary, owner assumption, unverified, AI interpretation. Rules: notes and events can never be primary, and AI interpretations cannot be reclassified as sources.
  - Stance: supports, contradicts or context.
  - External URLs must be http(s).
- **Add to research** (a shared dialog that picks the project):
  - News articles and events
  - Asset profile (the asset and its latest close)
  - Macro indicator rows
  - Filing list and the filing reader (search hits and text selection)
  - Supply-chain relationships

**P0 — Corporate Filings** (`/filings`, linked from the Workspace and the Asset profile Filings tab)
- **Discovery:** on-demand SEC discovery reuses the existing `SecAdapter`, CIK mapping, fair-access headers, rate spacing and usage tracking.
  - Forms: 10-K, 10-Q, 8-K, their /A amendments, 20-F and 6-K.
  - Originals and amendments are stored as **separate records**; rediscovery never overwrites them.
- **Retrieval:** only on request, and cached (a repeat request makes no download).
  - URLs are built only from stored CIK, accession and document name. Document names are validated, and non-primary documents must appear in the SEC index. There is no free-form fetching.
  - Limits: 12 MB per download, 2.5 M characters of text.
- **Reader:** sanitized plain text (scripts, styles and hidden XBRL headers are removed; nothing renders as HTML), pagination, best-effort "Item" section navigation (labelled as such), keyword search with excerpts, and add-excerpt or add-selection to research.
- **Exhibits:** the backend endpoint for an SEC index listing and exhibit retrieval exists, but there is **no UI for 8-K exhibits** (deferred).

**P1 — Supply Chain Intelligence** (`/supply-chains`)
- **Entities**
  - Kinds: listed company (must link an existing instrument; one entity per instrument), private company, industry, commodity, region, infrastructure, product.
  - Duplicate-name detection, with an explicit "confirm distinct" step for disambiguation.
- **Directional relationships**
  - Ten types; status documented, hypothesis, unverified, historical or contradicted.
  - **Documented** requires a primary or secondary source.
  - Sources are resolved through the same provenance resolver, and existing evidence is kept when a relationship is edited (with change history).
  - Quantitative exposure is accepted only with unit, denominator and period, **and** either a cited primary/secondary source or an explicit owner-assumption label. Nothing is estimated.
  - Review and archive actions.
- **Views:** upstream and downstream tables, plus geographic, commodity and industry groupings; status and source filters; relationship detail.
- **Graph:** bounded SVG graph, one level by default and at most two, 40 nodes maximum. Second-level links are marked as indirect, context only.
- **Risks:** owner risk records in nine categories with mechanism, assessment and limitations. There are no numerical scores.

**P2 — AI Research Assistant** (Workspace tab) **and Research Outputs**
- **Assistant**
  - Reuses the Phase 3 `AIEngine`: approval, token limits (event limit), daily and monthly budgets, reservations, usage recording, cache, strict structured output.
  - Seven tasks; at most 12 sources selected by the owner, excerpts capped at 1,500 characters. Only the selected sources are sent; notes are not included.
  - Context is wrapped as untrusted content.
  - **Citation validation:** statements citing sources that were not supplied are dropped, and facts must rest on a supplied primary or secondary source.
  - Results are saved as drafts; accepting one saves the records labelled AI-generated.
  - **Live requests are blocked by a Phase 6 gate** (`RESEARCH_ASSISTANT_LIVE`, unset): the status shows "Live AI requests are not authorized in Phase 6" and Run returns 409.
- **Outputs**
  - Six templates: company note, investment memo, industry note, supply chain brief, earnings review, macro note.
  - Create, edit, save, copy and soft delete. Markdown export includes the evidence register.
  - No AI is needed to use them.

## Deferred / not implemented
- 8-K exhibit browsing in the UI.
- Automated candidate relationships from parsed filings.
- Linking supply-chain entities to news, market or macro records from the supply page (association is possible via projects only).
- Edit forms for research records, entities, relationships and risks in the UI (the backend update routes exist).
- Linking asset and watchlist notes from their own screens (the backend reference types exist).
- Live AI validation (Phase 3 funding).

## New collections
`research_projects`, `research_items`, `research_evidence`, `research_activity`, `research_outputs`, `research_ai_drafts`, `sec_filings`, `filing_documents`, `sc_entities`, `sc_relationships`, `sc_risks`. Indexes are registered in `core/db.py`.

## Files
**New**
- Backend: `api/routers/notebook.py`, `api/routers/filings.py`, `api/routers/supply.py`, `tests/test_phase6.py`
- Frontend: `features/notebook/*` (5 files), `features/filings/FilingsPage.jsx`, `features/supply/SupplyChainPage.jsx`, `features/supply/RelationshipGraph.jsx`

**Modified**
- `api/__init__.py`
- `core/db.py` (indexes; the sandbox block now matches the sandbox database specifically)
- `AppShell.jsx`, `navigation.js` (current phase 6)
- `NewsItems.jsx`, `MacroPage.jsx`, `AssetProfile.jsx`

## Verification
| Area | Live | Mocked / deterministic |
|---|---|---|
| Workspace | QA sandbox API: project, fact rule, URL rule, output, Markdown | pytest: CRUD, search and filter, archive, provenance, snapshot, fact/assumption rules |
| Filings | Owner, minimal: AAPL discovery (58 filings, 0 amendments) and one 10-Q (1.0 MB → 83,610 characters, 6 sections, cache hit, search) | pytest: sanitization (script, hidden header, javascript link), sections, cache, path validation, amendments kept separately |
| Supply chain | QA sandbox: duplicate (409), documented without source (422), graph | pytest: identity, direction, documented rule, quantitative rule, filters, depth limit, risks |
| AI | none (not authorized) | pytest: context selection, untrusted wrapping, citation validation, budget and approval blocks with 0 client calls, Phase 6 live gate |
| Security | QA sandbox gets 403 on discovery, retrieval, index, assistant status and run | pytest: 401 without auth on new routes; sandbox 403 |

- **Backend pytest: 121 passed, 0 failed.**
- **Browser:** the focused review (iteration 10) exercised the new pages. It reported the findings below; 4 HIGH findings were fixed afterwards (live AI gate, unselected notes no longer sent, two citation-integrity rules).

## External requests and spend
- **SEC:** 2 (1 submissions request and 1 document).
- **OpenAI, Finnhub, Alpha Vantage, EODHD:** 0.
- **Additional API spend:** $0.

**Scheduler:** `market-collection` has been running every 30 minutes since 00:00 UTC on 3 December.

## Open findings (blocking v0.6.0)
**HIGH**
- Deleting or reclassifying a fact's last supporting evidence does not re-check that fact.
- Phase 5 holdovers:
  - Directory records of type "other" are accepted for portfolio simulations.
  - The one-missing-weekday interval rule does not verify exchange holidays.

**MEDIUM, notable**
- Read always calls the owner-only retrieval endpoint.
- Corporate Filings has no navigation entry.
- Credit-spread and breakeven macro series cannot be cited.
- Delete versus archive confusion for projects.
- Creation buttons are not disabled during save, so duplicates are possible.
- The source filter is not applied to the graph.
- A filing excerpt selection can carry stale offsets.
- The project "updated" timestamp does not change when records change.

The full list is in `.emergent/testing/reports/iteration_10`.

## Owner verification
1. Sign in as the owner and create a project.
2. Add evidence from News, an Asset, a Macro row and a Filing excerpt.
3. Record a supply-chain relationship with a filing source.
4. Export a Markdown document.
5. Sync with **Save to GitHub**.


---
## Final targeted corrections (2026-12-03)

**Status: v0.5.1 retained.** The Phase 6 evidence-integrity defects are corrected. Final acceptance is still blocked by two HIGH Phase 5 holdovers that the focused review found to be only partially fixed (see "Release blockers").

### Corrections completed
1. **Fact integrity** (`notebook.revalidate_facts`). When evidence is deleted or reclassified, every fact in the project with no remaining primary or secondary source is checked again:
   - Its text is kept, it moves to the **evidence-review** status with a reason, and an activity entry is written.
   - It is never turned into an assumption automatically.
   - Restoring "fact" requires qualifying evidence on save (same validation as creation). Evidence-review status cannot be set by hand.
   - Markdown exports list records under review in a separate section, "Records requiring evidence review".
2. **Relationship integrity** (`supply.update_rel`)
   - Edit can remove sources. If a documented relationship loses its last qualifying source, it becomes **evidence_review** with a reason, and it stays suspended until a qualifying source is added.
   - Figures that cited a removed source are kept and flagged "requires review".
   - Research evidence that cited the relationship as a secondary source is reclassified as unverified, and the dependent facts are checked again.
3. **Portfolio eligibility:** generic `oth:` directory records are rejected (default deny).
4. **Risk intervals:** daily risk now uses only returns between **adjacent verified NYSE sessions** from the existing `exchange_calendars` library. Gaps that can't be verified are excluded, and metrics are suppressed with an explicit note.
5. **Editing:**
   - Research records (Edit button).
   - Supply entities: name and description, with duplicate checks enforced.
   - Relationships: the creation form is reused, with checkboxes to remove sources.
   - Risks: a new `PUT /supply/risks/{id}` route.
   - Save and create buttons are disabled while a request is in progress.
6. **Filing excerpts:** an excerpt must match the stored text exactly (`expected_text`) and the document version (`doc_version`, a SHA-256 prefix). A stale selection is rejected with "select again", and the selection resets when the page changes.
7. **Graph:** it now applies the source-classification filter used by the tables.
8. **Timestamps:** every logged change updates the project's `updated_at`.

### Files modified
- Backend: `api/routers/notebook.py`, `api/routers/supply.py`, `api/routers/filings.py`, `api/routers/research.py`, `research/analytics.py`
- Tests: `tests/test_phase5_1.py`, `tests/test_phase6.py`
- Frontend: `features/notebook/ProjectDetail.jsx`, `AddToResearch.jsx`, `ResearchWorkspacePage.jsx`, `OutputsPanel.jsx`, `features/supply/SupplyChainPage.jsx`, `features/filings/FilingsPage.jsx`

### Verification
- **Backend pytest: 127 passed, 0 failed.** These are deterministic fixtures on isolated pytest databases (mocked).
- The new tests cover:
  - Removing the last qualifying source, reclassifying it, and removing one source when another remains.
  - The fact's text being preserved, and replacement-source restoration.
  - Relationship suspension and flagged figures.
  - Suspension propagating to research evidence and Markdown.
  - `oth:` rejection and the `eq:` acceptance that is kept.
  - Verified holiday gaps (Martin Luther King Jr. Day) versus an ambiguous missing session; ranges with no calendar return "unverifiable".
  - Valid zero values on real sessions.
  - Editing records, entities and risks.
  - Stale and missing excerpt text being rejected.
  - Graph source filtering and project timestamps.
  - Earlier sandbox and AI-gate tests still pass.
- **Focused browser review** (iteration 11), using the QA sandbox: four HIGH findings were fixed afterwards:
  - Suspension now propagates to research evidence.
  - Editing a suspended relationship keeps it suspended.
  - A new figure cites the correct (newly added) source.
  - Markdown flags suspended records.
- **External requests:** SEC 0, OpenAI 0, others 0. **Spend: $0.**

### Release blockers (not resolved)
- **Non-US holdings:** the NYSE calendar is applied to every holding and benchmark. The planned fix is to suppress daily risk metrics unless every series is US-listed.
- **Unknown Finnhub types:** these can still carry an `eq:` identifier from directory seeding. The planned fix is to require a verified security type (Common Stock, ADR or REIT) in the instrument master.

### Other open findings from iteration 11 (noncritical)
- Graph line style for evidence-review relationships.
- Atomic concurrency for evidence edits.
- Removed-source snapshots are kept only by title in history.
- Selection offset uses the first match.
- The copy button is not disabled while saving.
- Duplicating a portfolio bypasses the eligibility check.
- Index tuning.

### Deferred (unchanged)
- Live AI validation and funding.
- 8-K exhibit browsing UI.
- Automated relationship discovery.
- Corporate Filings sidebar entry.
- Linking supply chains to market data.
- Linking notes from their own screens.
- International exchange calendars (Phase 8).
- Commercial supply chain datasets.
- Advanced portfolio analytics.
