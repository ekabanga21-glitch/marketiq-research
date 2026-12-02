"""Keep owner registration closed at the identity provider (Clerk allowlist, sign-up only)."""
import logging
import os

import requests

from marketiq.core.config import _email_set, allowed_owner_emails

log = logging.getLogger(__name__)
BAPI = "https://api.clerk.com/v1"
state = {"registration": "unknown", "detail": "Not yet applied", "owner_exists": None}


def _headers() -> dict:
    return {"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "marketiq", "Content-Type": "application/json"}


def close_registration() -> dict:
    """Idempotent: allowlist only owner emails for sign-up; sign-in is unaffected."""
    try:
        existing = requests.get(f"{BAPI}/allowlist_identifiers", headers=_headers(), timeout=10)
        existing.raise_for_status()
        listed = {i["identifier"].lower(): i["id"] for i in existing.json()}
        wanted = allowed_owner_emails()
        for email in wanted - set(listed):
            requests.post(f"{BAPI}/allowlist_identifiers", headers=_headers(), json={"identifier": email, "notify": False}, timeout=10).raise_for_status()
        for email in set(listed) - wanted:
            requests.delete(f"{BAPI}/allowlist_identifiers/{listed[email]}", headers=_headers(), timeout=10).raise_for_status()
        r = requests.patch(f"{BAPI}/instance/restrictions", headers=_headers(),
                           json={"allowlist": True}, timeout=10)
        r.raise_for_status()
        owners = []
        for email in _email_set("OWNER_EMAIL"):
            lookup = requests.get(f"{BAPI}/users", headers=_headers(), params={"email_address": email}, timeout=10)
            lookup.raise_for_status()
            owners.append(lookup.json())
        state["owner_exists"] = any(owners)
        state.update(registration="closed" if state["owner_exists"] else "owner_setup",
                     detail="Sign-up disabled; owner account exists" if state["owner_exists"]
                     else f"Owner account not created yet: sign-up limited to {len(wanted)} allowlisted identifier(s)")
    except requests.RequestException as exc:
        state.update(registration="error", detail="Could not apply identity-provider restriction; retrying", owner_exists=None)
        log.error("close_registration failed: %s", exc)
    return state


async def keep_registration_closed() -> None:
    """Startup task: retry with backoff until the restriction is applied and owner existence is known."""
    import asyncio
    from starlette.concurrency import run_in_threadpool
    delay = 5
    while (await run_in_threadpool(close_registration))["registration"] == "error":
        await asyncio.sleep(delay)
        delay = min(delay * 2, 300)


def mark_owner_exists() -> None:
    state.update(owner_exists=True, registration="closed", detail="Sign-up disabled; owner account exists")
