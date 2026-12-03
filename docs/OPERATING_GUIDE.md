# MarketIQ Operating Guide

## Starting and accessing MarketIQ
- In the preview, the backend (FastAPI, internal port 8001, every route under `/api`), the frontend (React, port 3000) and MongoDB run under supervisor.
- Health check: `GET /api/health`.
- Sign in at `/sign-in`. Only the email in `OWNER_EMAIL` is accepted.
- Registration stays closed through the Clerk allowlist.
- `PREVIEW_TEST_EMAILS` accounts work only in the preview, and only against the separate `<DB_NAME>_qa_sandbox` database. They are disabled automatically in production, where a `pk_live_` Clerk key is in use.

## Required environment and secrets
- **Backend**
  - Platform-managed: `MONGO_URL`, `DB_NAME`, `CORS_ORIGINS` (production origin only).
  - Clerk (Emergent-managed): `CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`.
  - Access: `OWNER_EMAIL`. `PREVIEW_TEST_EMAILS` is preview only; leave it empty in live.
  - Scheduler: `WEBHOOK_CRON_SECRET`.
  - Providers: `FINNHUB_API_KEY`, `FRED_API_KEY`, `EODHD_API_KEY`, `ALPHA_VANTAGE_API_KEY`.
  - Rate limits: `RATE_LIMIT_READ_PER_MINUTE`, `RATE_LIMIT_WRITE_PER_MINUTE`.
  - AI (optional): `OPENAI_API_KEY`, and `AI_LIVE_VALIDATION_AUTHORIZED`, which must stay unset until AI is activated.
- **Frontend:** `REACT_APP_BACKEND_URL`.
- Manage keys only through the secure Secrets panel: Re-publish → Secrets → View & edit. Rotate any key that has ever been pasted into chat or a file.
- HTTPS is provided by the platform ingress. In production, Clerk must use the live instance with its allowed origins and redirect URLs set to the production domain.

## Collection schedules (`.emergent/crons.yml`)
- `news-collection`: every 15 minutes. It runs only once the configured interval has passed.
- `market-collection`: every 30 minutes. Each market job runs only when it is due and quota allows.
- `automation`: every 15 minutes. It generates scheduled briefings and evaluates alerts from **stored data only**; no provider or AI requests.
- Automation settings (briefing time, weekly day, time zone) are on the **Alerts → Scheduling** panel. Default: 07:00 America/New_York, weekly briefing on Saturday.
- There is no manual bulk collection. Collection respects the provider quotas.

## API quotas and costs
- Daily caps per provider are set under **Data Sources**. Usage is shown under **API Usage**.
- All provider plans are free tiers. AI budget caps: $0.25/day and $5/month; AI is disabled.

## Briefings and alerts
- **Briefings page:** generate a daily or weekly briefing, filter the history, copy, or export Markdown. Briefings are stored as snapshots and never rewritten.
- **Alerts page:** create rules (watchlist news, price, events, research, system), turn them on or off, remove them, use "Evaluate now", and mark alerts read or unread.

## Research data management and backup
Everything is stored in MongoDB `DB_NAME`.

| Data | Collections |
|---|---|
| Research | `research_projects`, `research_items`, `research_evidence`, `research_activity`, `research_outputs` |
| Watchlists | `watchlists` |
| Portfolios | `model_portfolios` |
| Supply chain | `sc_entities`, `sc_relationships`, `sc_risks` |
| Briefings | `briefings` |
| Alerts | `alert_rules`, `alerts` |
| Settings | `user_preferences`, `automation_settings`, `ai_settings`, `provider_configs`, `dashboard_layouts` |

- **Backups:** automated backups through the platform have not been verified. Confirm with Emergent support before relying on them.
- **Manual backup:** `mongodump --uri "$MONGO_URL" --db "$DB_NAME" --out backup-YYYYMMDD`.
- **Restore:** `mongorestore --uri ... --nsInclude "$DB_NAME.*" backup-YYYYMMDD`. Restore into a new database name first and verify before swapping.
- Never drop the owner database.

## Troubleshooting
- **Provider errors:** check Data Sources (last error, error count). A 403 usually means the provider plan does not include the data.
- **Scheduler problems:** the Alerts → Scheduling panel shows the last run and last error. The `cron_runs`, `market_runs`, `ingestion_runs` and `automation_runs` collections hold the run history.
- **Preview MongoDB crashes or "connection closed":** the mongod file limit is too low. Run `sudo prlimit --pid $(pgrep -o mongod) --nofile=65536:1048576`.

## Deployment
- Deployment uses the existing Emergent deployment (Deploy button). It requires owner authorization and may cost credits.
- Before deploying, set the live secrets (above) and confirm `PREVIEW_TEST_EMAILS` is empty in live.
- After deploying, check `/api/health`, then sign in as the owner.

## Future AI activation checklist
1. Confirm `OPENAI_API_KEY` through the Secrets panel. Do not print it.
2. Fund the OpenAI account.
3. Re-check the approved model (`gpt-5.4-mini`) and its pricing, then re-approve in AI Settings.
4. Set `AI_LIVE_VALIDATION_AUTHORIZED=true` in preview only.
5. Run one controlled event analysis, then one market-themes run.
6. Check that Research Assistant citations point only to the selected evidence.
7. Compare actual token usage and spend under API Usage with the estimates.
8. Confirm the daily and monthly budget caps block further requests.
9. Only then enable AI in live.
