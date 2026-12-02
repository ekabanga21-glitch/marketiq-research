"""QA helper: create (or reuse) a Clerk dev-instance user and print a short-lived session token.

Usage: python tests/clerk_token.py marketiq.qa+clerk_test@example.com
Development instance only. Never prints the secret key.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
SK = os.environ["CLERK_SECRET_KEY"]
assert SK.startswith("sk_test_"), "QA helper only runs against the development instance"


def bapi(path, body=None, method="POST"):
    req = urllib.request.Request(
        "https://api.clerk.com/v1" + path, data=json.dumps(body).encode() if body is not None else None, method=method,
        headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "marketiq-qa"},
    )
    return json.load(urllib.request.urlopen(req))


def get_or_create(email, password="MarketIQ-QA-pass-2026!"):
    found = bapi("/users?" + urllib.parse.urlencode({"email_address": email}), method="GET")
    if found:
        return found[0]
    return bapi("/users", {"email_address": [email], "password": password, "skip_password_checks": True})


if __name__ == "__main__":
    user = get_or_create(sys.argv[1])
    if len(sys.argv) > 2 and sys.argv[2] == "ticket":
        print(bapi("/sign_in_tokens", {"user_id": user["id"], "expires_in_seconds": 900})["token"])
    else:
        session = bapi("/sessions", {"user_id": user["id"]})
        print(bapi(f"/sessions/{session['id']}/tokens", {"expires_in_seconds": 900})["jwt"])
