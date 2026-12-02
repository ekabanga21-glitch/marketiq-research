"""Central configuration read from server-side environment variables only."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

APP_NAME = "MarketIQ"
APP_VERSION = "0.5.0"
CURRENT_PHASE = 5

MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]
CORS_ORIGINS = [o.strip() for o in os.environ["CORS_ORIGINS"].split(",") if o.strip()]
RATE_LIMIT_READ_PER_MINUTE = int(os.environ.get("RATE_LIMIT_READ_PER_MINUTE", "240"))
RATE_LIMIT_WRITE_PER_MINUTE = int(os.environ.get("RATE_LIMIT_WRITE_PER_MINUTE", "60"))


def _email_set(name: str) -> set[str]:
    return {e.strip().lower() for e in os.environ.get(name, "").split(",") if e.strip()}


def environment() -> str:
    return "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"


def allowed_owner_emails() -> set[str]:
    return _email_set("OWNER_EMAIL")


def sandbox_test_emails() -> set[str]:
    # Preview-only QA identities: authenticated, but confined to the isolated sandbox database. Never honoured live.
    return _email_set("PREVIEW_TEST_EMAILS") - _email_set("OWNER_EMAIL") if environment() == "preview" else set()


def env_configured(name: str | None) -> bool:
    return bool(name and os.environ.get(name))
