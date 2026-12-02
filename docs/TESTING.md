# Testing

## Backend automated tests
```
cd /app/backend && python -m pytest tests/test_phase1.py -q
```
Covers: log redaction, rate limiter, budget math (status + projection), CSV formula-injection guard, preference validation, idempotent migrations, adapter retry/backoff + usage tracking + daily-limit suspension, monthly-budget automatic suspension, 401 on every private endpoint, security headers.
Integration tests use an isolated throwaway database (`<DB_NAME>_pytest`).

## Signed-in API checks (preview only)
`tests/clerk_token.py` creates/reuses a Clerk **development** user and prints a 15-minute session token (or `ticket` for UI sign-in):
```
T=$(python tests/clerk_token.py marketiq.qa+clerk_test@example.com)
curl -H "Authorization: Bearer $T" $REACT_APP_BACKEND_URL/api/me
```
The QA email is listed in `PREVIEW_TEST_EMAILS`, which is ignored in production. A non-listed email (e.g. `intruder+clerk_test@example.com`) must receive 403.

## Owner verification (you)
1. Open the preview URL → sign-in page (no sign-up link; `/sign-up` redirects to `/sign-in`).
2. Sign in with ekabanga21@gmail.com and your password.
3. Check the market-hours strip, Overview, Data Sources legend, API Usage and Settings.
4. Sign out from the user menu; reopening the app returns to sign-in.
