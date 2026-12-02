# Backup and restore

## Preview environment
```
bash /app/scripts/backup.sh            # writes /app/backups/marketiq-<UTC timestamp>.archive.gz
bash /app/scripts/restore.sh <archive> # restores into the configured DB (asks for confirmation)
```
Both scripts read `MONGO_URL` and `DB_NAME` from `backend/.env` and never print them.
`/app/backups/` is excluded from git.

## Production
The deployed app uses an Emergent-managed MongoDB. Confirm the platform's backup/snapshot options before relying on MarketIQ for research data (tracked in `KNOWN_ISSUES.md`). Independent of platform backups, later phases add user-facing exports (notes, watchlists, portfolios → CSV/Excel).

## Restore checklist
1. Take a fresh backup of the current state first.
2. Run `restore.sh` with the chosen archive (`--drop` replaces existing collections in the target DB).
3. Restart the backend; verify `GET /api/system/status` and spot-check Settings and Data Sources.
