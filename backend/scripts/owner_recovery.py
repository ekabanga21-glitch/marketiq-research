"""Owner account recovery (server shell only): prints a one-time, 10-minute sign-in link for OWNER_EMAIL.

Usage: cd /app/backend && python scripts/owner_recovery.py <app_base_url>
Use only when "Forgot password" on the sign-in page cannot be used. Never share the printed link.
"""
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
BAPI = "https://api.clerk.com/v1"
HEADERS = {"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "marketiq-recovery", "Content-Type": "application/json"}


def main(base_url: str) -> None:
    owner = os.environ["OWNER_EMAIL"].split(",")[0].strip().lower()
    users = requests.get(f"{BAPI}/users", headers=HEADERS, params={"email_address": owner}, timeout=10).json()
    if not users:
        sys.exit("Owner account not found in the identity provider.")
    ticket = requests.post(f"{BAPI}/sign_in_tokens", headers=HEADERS, json={"user_id": users[0]["id"], "expires_in_seconds": 600}, timeout=10)
    ticket.raise_for_status()
    print(f"{base_url.rstrip('/')}/sign-in?__clerk_ticket={ticket.json()['token']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__))
