# Database migrations

MongoDB has no schema DDL, so MarketIQ uses numbered, idempotent Python migrations.

- Location: `backend/marketiq/migrations/runner.py` (`MIGRATIONS` list).
- Tracking: collection `schema_migrations` (`migration_id` unique index, `applied_at`).
- Execution: automatically at backend startup, after index creation (`server.py::_bootstrap`).
- Indexes: declared in `backend/marketiq/core/db.py::INDEXES` and ensured at startup.

## Adding a migration
1. Write `async def m000N_description(database)` — must be safe to re-run (use upserts / `$setOnInsert`).
2. Append `("000N_description", m000N_description)` to `MIGRATIONS`.
3. Restart the backend (or let hot reload restart it) and check `GET /api/system/status` → `migrations_applied`.

## Applied
| ID | Phase | Description |
|---|---|---|
| 0001_provider_configs | 1 | Seed a deactivated config row for every registry provider |

Never drop collections or databases in migrations.
