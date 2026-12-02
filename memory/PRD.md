# MarketIQ — Planning Document (pre-Phase 1)

Status: PLANNING ONLY. Phase 1 not yet authorized. No application code written.

## Original problem statement
Private, single-user financial intelligence terminal "MarketIQ" (Bloomberg/FactSet-inspired). Full master specification provided by user (12 modules, 8 phases, $15–30/month operating budget, dark/light themes, owner-only auth, provider-independent adapters, AI-assisted (not AI-driven) research, strict data-integrity labelling).

## User decisions (captured)
- Sign-in: Email + password, single owner: ekabanga21@gmail.com, public sign-up disabled.
- AI key: support BOTH — Emergent universal key (default) and user's own OpenAI key (switchable in Settings, key entered via secure secrets card, never in chat).
- Initial providers: FRED, SEC EDGAR, Finnhub, Alpha Vantage. (NewsAPI excluded — free tier forbids deployed use.)

## Architecture (Emergent-supported substitutions)
| Spec preference | Used | Reason |
|---|---|---|
| React + TypeScript | React (CRA template). TypeScript introduced for new modules in Phase 1 if build tooling allows; otherwise JS + JSDoc types | Template is JS; mixed TS supported by CRA |
| FastAPI | FastAPI | Native |
| PostgreSQL | MongoDB | Only supported persistent DB on platform. Uniqueness via unique indexes, relationships via ID references, versioned migration scripts in /backend/migrations |
| Background scheduler | Platform cron (.emergent/crons.yml) calling secured /api/jobs/* webhooks | No long-running workers on platform |
| Secure auth | Emergent-managed auth (email+password), owner-email allowlist, backend token verification on every private route |
| Charts | Recharts |
| OpenAI structured outputs | JSON-schema prompts + Pydantic validation, cached by content hash + model version |

## Layers / folder structure
backend/: app/main.py, core/(config, security, logging w/ redaction, rate_limit), auth/, api/routers/, providers/(base.py, finnhub.py, alphavantage.py, fred.py, sec_edgar.py, treasury.py, registry.py), ingestion/, normalization/, ai/(schemas, prompts, analyzer, cache), calculations/(returns, weights, concentration — deterministic), db/(models, indexes, repositories), jobs/, exports/(csv, xlsx), migrations/, tests/
frontend/src/: app/(routing, layout, sidebar, topbar), features/<module>/, components/(ui, charts, tables, data-badges), lib/(api client, formatters, timezone), theme/
docs/: README, ARCHITECTURE, ENVIRONMENT, MIGRATIONS, BACKUP_RESTORE, TESTING, ROADMAP, CHANGELOG, KNOWN_ISSUES, DATA_SOURCES

## Roadmap (confirmed, 8 phases)
1 Foundation (auth, layout/sidebar, theming, settings, provider registry, API-usage tracking, demo-mode isolation, disclaimer, docs)
2 News ingestion, cache, dedup (URL normalize, content hash, headline similarity), event grouping, search
3 AI news intelligence (structured JSON, caching, budget limits)
4 Market + macro data
5 Asset Explorer, watchlists, model portfolios
6 Notebook, filings, AI research assistant
7 Briefings, alerts, scheduled automation
8 Integration, security review, performance, deployment

## Key limitations / risks
- Global coverage on free tiers is mostly US; non-US equities/indices largely paid. Index levels may require ETF proxies (labelled "proxy").
- Alpha Vantage free: ~25 req/day — usable only for low-frequency FX/EOD.
- Finnhub free: 60 req/min, personal/non-commercial terms; news mostly US-company/general.
- SEC EDGAR: 10 req/s, requires declared User-Agent with email.
- No consensus estimates on free tiers for most macro releases.
- Cron minimum granularity and webhook timeouts — jobs must be short and idempotent.
- MongoDB backups: documented mongodump/mongorestore procedure; verify production DB backup options at deploy.

## Approved enhancements
- Proxy-label rule: any ETF/instrument used as proxy for an index, commodity or asset class is labelled PROXY ("Proxy for X via Y") everywhere, stored as `proxy_for`.

## Full review
See /app/docs/ARCHITECTURE_REVIEW.md (awaiting approval).

## Backlog
P0: Phase 1 (awaiting authorization)
P1: Phases 2–4
P2: Phases 5–8, email/push alerts, Python research integration
