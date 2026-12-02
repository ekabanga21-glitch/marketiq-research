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

## Owner account recovery
1. **Forgotten password (normal path):** on the sign-in page enter ekabanga21@gmail.com → "Forgot password?" → enter the emailed code → set a new password. Works in preview and production.
2. **Emergency (server shell access, preview):** `cd /app/backend && python scripts/owner_recovery.py <app_url>` prints a one-time sign-in link valid for 10 minutes for `OWNER_EMAIL`. Never share it. In production (no shell), use path 1 or contact Emergent support.
3. **Changing the owner email:** while signed in, add and verify the new address in the Clerk account menu, then update the `OWNER_EMAIL` secret and redeploy/restart; the backend re-applies the sign-up allowlist at startup.

## Restore checklist
1. Take a fresh backup of the current state first.
2. Run `restore.sh` with the chosen archive (`--drop` replaces existing collections in the target DB).
3. Restart the backend; verify `GET /api/system/status` and spot-check Settings and Data Sources.
