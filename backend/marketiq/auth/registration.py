"""Keep owner registration closed at the identity provider (Clerk allowlist, sign-up only)."""
import logging
import os

import requests

from marketiq.core.config import allowed_owner_emails

log = logging.getLogger(__name__)
BAPI = "https://api.clerk.com/v1"
state = {"registration": "unknown", "detail": "Not yet applied"}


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
        state.update(registration="closed", detail=f"Sign-up restricted to {len(wanted)} owner identifier(s)")
    except requests.RequestException as exc:
        state.update(registration="error", detail="Could not apply identity-provider restriction")
        log.error("close_registration failed: %s", exc)
    return state
