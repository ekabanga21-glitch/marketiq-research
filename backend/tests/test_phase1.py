"""Phase 1 unit/integration tests. Run: cd /app/backend && python -m pytest tests/test_phase1.py -q"""
import asyncio
import os
from datetime import datetime, timezone

import httpx
import pytest
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import ValidationError

from marketiq.core.config import DB_NAME, MONGO_URL
from marketiq.core.db import ensure_indexes
from marketiq.core.logging import redact
from marketiq.core.security import SlidingWindowLimiter
from marketiq.exports.csv_export import to_csv
from marketiq.migrations.runner import run_migrations
from marketiq.preferences import PreferencesUpdate
from marketiq.providers.base import ProviderAdapter, ProviderSuspended
from marketiq.usage.service import budget_status, check_allowance, project_month_spend, record_usage, usage_summary

API = os.environ.get("MARKETIQ_API", "http://localhost:8001/api")


LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)


def run(coro):
    return LOOP.run_until_complete(coro)


@pytest.fixture
def tdb():
    client = AsyncIOMotorClient(MONGO_URL)
    database = client[f"{DB_NAME}_pytest"]
    yield database
    run(client.drop_database(f"{DB_NAME}_pytest"))  # isolated throwaway test database only
    client.close()


def test_redaction():
    text = "key sk_test_abc123 Bearer eyJa.b.c api_key=XYZ owner@example.com sk-proj-abcdefghijk"
    out = redact(text)
    for secret in ("sk_test_abc123", "XYZ", "owner@example.com", "sk-proj-abcdefghijk"):
        assert secret not in out


def test_rate_limiter():
    limiter = SlidingWindowLimiter(60)
    assert all(limiter.allow("k", 3)[0] for _ in range(3))
    allowed, retry = limiter.allow("k", 3)
    assert not allowed and retry > 0


def test_budget_math():
    assert budget_status(0, 30, 80) == "ok"
    assert budget_status(24, 30, 80) == "warning"
    assert budget_status(30, 30, 80) == "suspended"
    mid = datetime(2026, 12, 16, 12, tzinfo=timezone.utc)
    assert project_month_spend(5.0, mid) == pytest.approx(5.0 * 31 / 15.5, rel=1e-3)


def test_csv_formula_injection():
    out = to_csv([{"a": "=HYPERLINK(1)", "b": 2}], ["a", "b"])
    assert "'=HYPERLINK" in out


def test_preferences_validation():
    with pytest.raises(ValidationError):
        PreferencesUpdate(time_zone="Mars/Base")
    with pytest.raises(ValidationError):
        PreferencesUpdate(news_collection_interval_minutes=5)
    assert PreferencesUpdate(time_zone="Asia/Tokyo").time_zone == "Asia/Tokyo"


def test_migrations_idempotent(tdb):
    async def go():
        await ensure_indexes(tdb)
        first = await run_migrations(tdb)
        second = await run_migrations(tdb)
        return first, second, await tdb.provider_configs.count_documents({})
    first, second, count = run(go())
    assert first == ["0001_provider_configs"] and second == [] and count >= 9


class FakeFinnhub(ProviderAdapter):
    provider_id = "finnhub"
    base_url = "https://example.test"
    backoff_seconds = 0


def test_adapter_retry_tracking_and_suspension(tdb):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(429 if calls["n"] == 1 else 200, json={"ok": True}, headers={"Retry-After": "0"})

    async def go():
        await run_migrations(tdb)
        adapter = FakeFinnhub(tdb, transport=httpx.MockTransport(handler))
        with pytest.raises(ProviderSuspended):
            await adapter.get_json("/x")  # deactivated by default
        await tdb.provider_configs.update_one({"provider_id": "finnhub"}, {"$set": {"enabled": True, "daily_request_limit": 2}})
        data = await adapter.get_json("/x")
        summary = await usage_summary(tdb)
        allowed, reason = await check_allowance(tdb, "finnhub")
        return data, summary, allowed, reason

    data, summary, allowed, reason = run(go())
    assert data == {"ok": True} and calls["n"] == 2
    row = next(p for p in summary["providers"] if p["provider_id"] == "finnhub")
    assert row["requests_today"] == 2
    assert not allowed and "Daily" in reason


def test_budget_suspension(tdb):
    async def go():
        await run_migrations(tdb)
        await tdb.provider_configs.update_one({"provider_id": "openai"}, {"$set": {"enabled": True}})
        await tdb.user_preferences.insert_one({"user_id": "u", "monthly_budget_usd": 1.0, "updated_at": datetime.now(timezone.utc)})
        await record_usage(tdb, provider_id="openai", category="ai", operation="analysis", units=1000, unit_type="tokens", estimated_cost_usd=1.2)
        return await check_allowance(tdb, "openai"), await usage_summary(tdb)
    (allowed, reason), summary = run(go())
    assert not allowed and "budget" in reason.lower()
    assert summary["status"] == "suspended"


@pytest.mark.parametrize("path", ["/me", "/preferences", "/providers", "/usage/summary", "/dashboard/layout", "/notifications", "/system/status", "/audit"])
def test_private_endpoints_require_auth(path):
    assert httpx.get(API + path).status_code == 401


def test_security_headers():
    r = httpx.get(API + "/health")
    assert r.headers["x-frame-options"] == "DENY" and "nosniff" in r.headers["x-content-type-options"]
