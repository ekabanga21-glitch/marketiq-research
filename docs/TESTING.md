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
1. Open the preview URL → you land on the sign-in page.
2. First time: choose "Sign up", use ekabanga21@gmail.com, create your own password, verify the emailed code.
3. You land in the Overview. Any other email reaches an "Access denied" screen.
