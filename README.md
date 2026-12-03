# MarketIQ

Private, single-owner financial intelligence and investment research terminal.
Informational research use only — not investment advice, no brokerage connectivity, no trade execution.

**Current phase:** Phase 8 checkpoint — v1.0.0 NOT prepared (5 HIGH defects open; see `docs/RELEASE_READINESS.md`, `docs/OPERATING_GUIDE.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/PROVIDER_LICENSING.md`). Previously: Phase 7 implemented (briefings, alerts, scheduling) — see `docs/PHASE7_COMPLETION_REPORT.md`. Phase 6 acceptance still pending. **Accepted release version remains v0.5.1**; not production-ready while Phase 6 critical defects remain.

## Stack
- Frontend: React 19 (CRA + craco), Tailwind, shadcn/ui, TanStack Query, Recharts, dnd-kit — `/app/frontend`
- Backend: Python 3.11, FastAPI, Motor (MongoDB) — `/app/backend`
- Auth: Emergent-managed Clerk (email + password) + server-side single-owner check
- Database: MongoDB (Emergent-supported substitute for PostgreSQL — see `docs/ARCHITECTURE.md`)

## Running (Emergent preview)
Services are supervisor-managed with hot reload:
```
sudo supervisorctl restart backend   # after .env or dependency changes
sudo supervisorctl restart frontend
```
Backend: `0.0.0.0:8001`, all routes under `/api`. Frontend: port 3000, uses `REACT_APP_BACKEND_URL`.

## Documentation
| File | Purpose |
|---|---|
| `docs/ARCHITECTURE.md` | Layers, folders, data flow, security model |
| `docs/ARCHITECTURE_REVIEW.md` | Approved Section 17 planning review |
| `docs/ENVIRONMENT.md` | Environment variables |
| `docs/MIGRATIONS.md` | Database migrations |
| `docs/BACKUP_RESTORE.md` | Backup and restore procedure |
| `docs/TESTING.md` | How to run tests |
| `docs/DATA_SOURCES.md` | Provider registry and data-status labels |
| `docs/PRICE_HISTORY_RESEARCH.md` | Historical price source options (pre-Phase 4) |
| `docs/ROADMAP.md` | Eight-phase roadmap |
| `docs/CHANGELOG.md` | Changes per phase |
| `docs/KNOWN_ISSUES.md` | Known issues and limitations |
