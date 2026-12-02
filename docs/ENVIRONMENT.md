# Environment variables

Real values live only in server environment files / the Emergent secrets panel. Never commit them. See `backend/.env.example`.

## Backend (`backend/.env`)
| Variable | Required | Purpose |
|---|---|---|
| `MONGO_URL` | yes | MongoDB connection (platform-managed) |
| `DB_NAME` | yes | Database name (platform-managed) |
| `CORS_ORIGINS` | yes | Comma-separated allowed browser origins |
| `CLERK_PUBLISHABLE_KEY` / `CLERK_SECRET_KEY` | yes | Written by Emergent-managed auth provisioning; live keys injected on deploy |
| `OWNER_EMAIL` | yes | The only email allowed into the workspace (comma-separated if ever more) |
| `PREVIEW_TEST_EMAILS` | no | QA identities honoured **only** in the preview environment (`pk_test_` keys); ignored in production |
| `RATE_LIMIT_READ_PER_MINUTE` | no (240) | Per-IP GET limit |
| `RATE_LIMIT_WRITE_PER_MINUTE` | no (60) | Per-IP write limit |
| `FINNHUB_API_KEY` | Phase 2 (optional) | Finnhub general news |
| `WEBHOOK_CRON_SECRET` | Phase 2 | Bearer secret for the scheduled collection webhook |
| `ALPHAVANTAGE_API_KEY` | Phase 4 | Alpha Vantage |
| `FRED_API_KEY` | Phase 4 | FRED |
| `SEC_USER_AGENT` | Phase 6 | Contact User-Agent for SEC EDGAR |
| `EMERGENT_LLM_KEY` / `OPENAI_API_KEY` | Phase 3 | AI, depending on Settings → AI key mode |
| `AI_ENGINE_ENABLED` | Phase 3 (default `false`) | Master switch; while false no AI request can be made |
| `AI_STANDARD_MODEL` / `AI_ADVANCED_MODEL` | Phase 3 | Model per analysis tier; unset = not selected |

## Frontend (`frontend/.env`)
| Variable | Purpose |
|---|---|
| `REACT_APP_BACKEND_URL` | Backend base URL (platform-managed). No secrets are ever placed in the frontend. |
