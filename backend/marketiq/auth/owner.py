"""Single-owner authorization on top of Clerk session verification."""
import os
import time

import requests
from fastapi import Depends, HTTPException
from starlette.concurrency import run_in_threadpool

try:
    from backend.clerk_auth import require_user
except ModuleNotFoundError:
    from clerk_auth import require_user

from marketiq.audit import audit, notify
from marketiq.auth.registration import mark_owner_exists
from datetime import timedelta

from marketiq.core.config import _email_set, allowed_owner_emails, environment, sandbox_test_emails
from marketiq.core.db import owner_db as db, use_sandbox
from marketiq.core.models import as_utc, utcnow

_RECHECK_MINUTES = 15  # re-verify the owner's Clerk email at least this often
_DENY_TTL_SECONDS = 300
_denied: dict[str, float] = {}


def _verified_emails(user_id: str) -> list[str]:
    r = requests.get(
        f"https://api.clerk.com/v1/users/{user_id}",
        headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "marketiq"},
        timeout=10,
    )
    r.raise_for_status()
    return [
        e["email_address"].lower()
        for e in r.json().get("email_addresses", [])
        if (e.get("verification") or {}).get("status") == "verified"
    ]


def _grant(uid: str, email: str, env: str, sandbox: bool) -> dict:
    if sandbox:
        use_sandbox()
    return {"user_id": uid, "email": email, "env": env, "sandbox": sandbox}


async def require_owner(user: dict = Depends(require_user)) -> dict:
    uid, env = user["user_id"], environment()
    owners, sandbox = allowed_owner_emails(), sandbox_test_emails()
    allowed = owners | sandbox
    known = await db.owner_identity.find_one({"user_id": uid, "env": env}, {"_id": 0})
    fresh = known and known.get("verified_at") and as_utc(known["verified_at"]) > utcnow() - timedelta(minutes=_RECHECK_MINUTES)
    if fresh and known["email"] in allowed:
        return _grant(uid, known["email"], env, known["email"] not in owners)

    if _denied.get(uid, 0) > time.time():
        raise HTTPException(status_code=403, detail="This is a private workspace. Your account is not authorized.")

    try:
        emails = await run_in_threadpool(_verified_emails, uid)
    except requests.RequestException:
        raise HTTPException(status_code=503, detail="Identity verification is temporarily unavailable")

    match = next((e for e in emails if e in owners), None) or next((e for e in emails if e in sandbox), None)
    if not match:
        _denied[uid] = time.time() + _DENY_TTL_SECONDS
        await audit("access_denied", uid, {"reason": "not owner"})
        raise HTTPException(status_code=403, detail="This is a private workspace. Your account is not authorized.")

    await db.owner_identity.update_one(
        {"user_id": uid, "env": env},
        {"$set": {"email": match, "verified_at": utcnow()}, "$setOnInsert": {"user_id": uid, "env": env}},
        upsert=True,
    )
    if match in _email_set("OWNER_EMAIL"):
        mark_owner_exists()
    await audit("owner_verified", uid, {"env": env, "sandbox": match not in owners})
    grant = _grant(uid, match, env, match not in owners)
    if not known:
        await notify(uid, "Workspace initialized", "Identity verified. MarketIQ workspace is active.")
    return grant


async def require_true_owner(owner: dict = Depends(require_owner)) -> dict:
    """Paid or quota-consuming actions (AI spend): the real owner only, never a preview QA sandbox identity."""
    if owner.get("sandbox"):
        raise HTTPException(status_code=403, detail="Not available to the preview QA sandbox identity")
    return owner
