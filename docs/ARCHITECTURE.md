# Architecture (Phase 1)

## Layers
| # | Layer | Location | Phase 1 status |
|---|---|---|---|
| 1 | Frontend / UI | `frontend/src/app`, `frontend/src/features/*`, `frontend/src/components/data` | Built |
| 2 | Backend API | `backend/marketiq/api/routers` | Built |
| 3 | Authentication & authorization | `backend/clerk_auth.py`, `backend/marketiq/auth/owner.py` | Built |
| 4 | Provider adapters | `backend/marketiq/providers/base.py`, `registry.py` | Contract + registry (no live adapters) |
| 5–6 | Ingestion / normalization | — | Phase 2 |
| 7 | AI analysis | `backend/marketiq/ai/config.py`, `engine.py` | Contract only, inactive (tiers, structured output validation, cache, token/cost tracking, limits) |
| 8 | Financial calculations | — | Phase 4–5 (deterministic Python only) |
| 9 | Database & storage | `backend/marketiq/core/db.py`, `models.py`, `migrations/` | Built |
| 10 | Background jobs | Emergent scheduled tasks → `/api/jobs/*` | Phase 2 |
| 11 | Monitoring & logging | `core/logging.py` (redaction), `audit.py` (app_logs) | Built |
| 12 | Export services | `exports/csv_export.py` | CSV (provider registry); Excel in Phase 5 |

## Request flow
Browser → Clerk session token (`Authorization: Bearer`) → FastAPI → `require_user` (JWT verified against Clerk JWKS) → `require_owner` (verified email must be in `OWNER_EMAIL`; result cached in `owner_identity`) → router → MongoDB.

## Security model
- Single owner: identity verified server-side on every private request (re-checked against Clerk at least every 15 minutes). Non-owner accounts receive 403 and are audit-logged.
- Registration closed in three layers: no sign-up UI; Clerk allowlist (sign-up restricted to `OWNER_EMAIL`, applied at startup by `auth/registration.py`); production relay blocks `/api/__clerk/v1/client/sign_ups` (403).
- Market hours: `marketiq/markets/hours.py` derives scheduled status from `exchange_calendars` (no paid API) for NYSE, LSE, Xetra, TSE, HKEX and SSE; add exchanges by appending to `MARKETS`.
- AI engine (inactive): `AIEngine.analyze(task, tier, …)` resolves the model per tier from server config, refuses while `AI_ENGINE_ENABLED` is false, wraps external text as untrusted data, validates JSON against a Pydantic schema, caches by SHA-256 of task+model+prompt version+payload in `ai_analyses`, records tokens and estimated cost in `api_usage`, and enforces the daily AI limit and monthly budget through `check_allowance`. Budget limits are always read from the configured owner's preferences.
- CORS restricted to `CORS_ORIGINS`; no credentials mode (bearer tokens only).
- Rate limiting: per-IP sliding window (reads/writes separately), 429 with `Retry-After`.
- Security headers on all API responses (CSP `default-src 'none'`, `X-Frame-Options: DENY`, HSTS, nosniff, no-store, noindex).
- Pydantic validation on every input; Mongo queries built from typed values only.
- Logs pass through a redaction filter (API keys, bearer tokens, JWTs, emails, `key=` params).
- Secrets live only in server environment / platform secret store. The frontend never receives keys; provider endpoints only return `key_configured: true/false`.
- OpenAPI docs disabled in all environments.

## Collections (Phase 1)
`schema_migrations`, `owner_identity`, `user_preferences`, `dashboard_layouts`, `provider_configs`, `api_usage`, `notifications`, `app_logs`, `ai_analyses` (index only; empty until Phase 3).
All timestamps are stored as UTC BSON dates and displayed in the owner's selected time zone.

## Data integrity rules
- Every observation model (`providers/base.py::Observation`) carries source, `observed_at`, `published_at`, `retrieved_at`, `data_status` and optional `proxy_for`.
- Proxy rule: any ETF/instrument representing an index, commodity or asset class is labelled PROXY ("Proxy for X via Y") in every view and export.
- Demonstration mode is a visible banner; demo data (none in Phase 1) must be stored with `is_demo` and never mixed into real queries.
- Calculations are deterministic Python; LLMs are never used as calculators.
