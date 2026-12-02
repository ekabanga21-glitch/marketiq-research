# Phase 3 Completion Report — AI Financial Intelligence & Market Themes (v0.3.0, 2026-12-02)

## Implemented
- OpenAI provider (owner's own key, server-side only): Responses API, strict JSON-schema outputs, Pydantic validation, timeout, bounded retries (connection failures only — never after a request may have been billed), configurable token limits, `store: false`.
- Approval gate: no paid request is possible until the owner approves the exact model, prices, budgets and token limits (Settings → AI engine). Changing any of them withdraws approval. Revoke at any time.
- Budget controls: worst-case cost estimate before each call, budget reservation, daily ($0.25) / monthly ($5) AI caps + existing $30 overall cap and daily request limit, reconciliation with returned token usage, failed/retry tracking. One shared AI job lock (analysis and themes never run concurrently).
- Event analysis (unique events only, manual: Analyze / Analyze selected (max 5) / Select top 5 candidates): summary, facts with type and source ids, companies with verified tickers, regions/sectors/industries/asset classes, materiality 0–100 (heuristic), novelty, evidence quality, speculation, redundancy, AI classification + reasons, why it matters, transmission channels, implications by entity (direction, horizon, drivers, basis), evidence-cited industry links, uncertainties, counterarguments, what to monitor, supporting sources, evidence limitations, model/prompt/content versions and timestamp.
- Integrity checks (server-side): unknown source ids removed; facts without valid sources dropped; tickers kept only if in provider metadata or stated in the source text; industry links require cited evidence; insufficient-evidence state shows only the limitation; untrusted-content isolation of all news text.
- Caching: per event + source-content version + model + prompt version; new evidence marks analyses "New evidence"; re-analysis only on explicit request.
- Classification precedence: user override → AI → rules; all three stored separately; nothing deleted.
- News Center: AI status badges, summaries, AI status and materiality filters, AI panel in the event sheet, polling while pending.
- Market Themes: Day/Week/Month/Year, region/sector/industry/asset-class filters, theme cards (narrative, why it matters, supporting events and original sources, unique-event count, entities, implications, evidence strength, uncertainties, counterarguments, first/last observed, relevance score with formula, what to monitor), deterministic evolution (Insufficient History unless ≥90% archive coverage), archive-coverage banner, cached by period + filters + data version, manual generation only.
- Overview: Top Stories uses AI materiality where analysed (rule fallback); new Top Market Themes widget.
- API Usage: AI section (requests, failures, retries, tokens in/out, daily/monthly estimated cost vs caps).

## Reused
Provider registry/config, usage tracking + budget guard, job locks, audit log, News Center/event sheet, filters, StatusPill/design system, Overview widget framework, `ai_analyses` collection.

## Tests
- Backend pytest: **45 passed, 0 failed** (Phase 3: strict schema, unapproved block, caching/no duplicate calls, token/cost reconciliation, daily budget block before request, bounded retries recorded, source/ticker verification, new-evidence flag, evolution coverage rule, themes insufficient-evidence and cache).
- Automated end-to-end review (1 run): fixed 5-event cap, shared AI lock, no retry after possible billing, insufficient-evidence display.

## Live vs mocked
- **Finnhub: live verified** — general news, 100 articles ingested alongside official RSS; repeat run inserted 0 duplicates. Plan: free tier, personal non-professional use (fits this private single-user app; no redistribution).
- **OpenAI: live verification pending your approval.** All AI behaviour verified with a MOCKED OpenAI transport in unit tests only. No mock output is stored or shown in the app.

## OpenAI configuration (awaiting approval)
Model `gpt-5.4-mini` · $0.75 / 1M input · $0.075 / 1M cached input · $4.50 / 1M output (developers.openai.com/api/docs/pricing, checked 2026-12-02) · reasoning effort low · limits $0.25/day, $5/month · max output 3,000 tokens/event, 6,000/theme batch.
Expected initial test (5 events + 1 theme batch): ≈ $0.02–0.06; worst case ≈ $0.10.

## External requests and estimated costs (this phase)
Finnhub: 4 requests ($0). Official RSS: routine collection ($0). OpenAI: **0 requests, $0**.

## Known limitations
- Analysis uses headlines and publisher descriptions only (disclosed on every analysis).
- Finnhub company-specific news (per ticker) is not collected yet — needs the Phase 5 watchlists to choose symbols; general news is collected.
- Archive is ~1 day old: month/year themes will show low coverage and Insufficient History.
- App-side budgets are estimates, not provider billing caps — also set a hard limit in your OpenAI project.

## Critical outstanding issues
None blocking. Smaller review items are logged in KNOWN_ISSUES.md.

## Required owner configuration
1. Settings → AI engine: review model/prices/limits → **Approve paid AI requests**.
2. Optional: set a monthly hard limit in your OpenAI project.

## Manual verification
1. News Center → "Select top 5 to analyse" → "Analyze selected" → badges turn "AI analysed" (≈1 min).
2. Open an event → AI panel: summary, facts with S-references, implications, uncertainties, limitations.
3. Market Themes → Week → Generate themes → check coverage banner and theme sources.
4. API Usage → AI section shows 6 requests and estimated cost.
