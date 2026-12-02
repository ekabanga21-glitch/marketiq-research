"""API usage tracking, budget guard and deterministic spend estimates (UTC calendar month)."""
import calendar
from datetime import datetime, timedelta, timezone
from typing import Optional

from marketiq.core.config import _email_set, environment
from marketiq.core.models import BaseDocument, utcnow
from marketiq.preferences import DEFAULT_PREFERENCES
from marketiq.providers.registry import PROVIDER_MAP, PROVIDERS


class UsageRecord(BaseDocument):
    provider_id: str
    category: str  # "data" | "ai"
    operation: str
    units: int
    unit_type: str  # "requests" | "tokens"
    estimated_cost_usd: float = 0.0
    success: bool = True
    status_code: Optional[int] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    retries: Optional[int] = None
    reserved_usd: Optional[float] = None
    model: Optional[str] = None
    occurred_at: datetime


def month_bounds(now: datetime) -> tuple[datetime, datetime]:
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    days = calendar.monthrange(now.year, now.month)[1]
    return start, start + timedelta(days=days)


def day_start(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


async def record_usage(database, **fields) -> None:
    record = UsageRecord(occurred_at=utcnow(), **fields)
    await database.api_usage.insert_one(record.to_mongo())


async def owner_preferences(database) -> dict:
    """Budget limits belong to the configured owner (never to any other identity)."""
    owners = await database.owner_identity.find(
        {"email": {"$in": sorted(_email_set("OWNER_EMAIL"))}, "env": environment()}, {"user_id": 1}).to_list(10)
    return await database.user_preferences.find_one({"user_id": {"$in": [o["user_id"] for o in owners]}}) or {}


async def _budget_settings(database, user_id: Optional[str] = None) -> dict:
    prefs = (await database.user_preferences.find_one({"user_id": user_id}) if user_id else await owner_preferences(database)) or {}
    return {k: prefs.get(k, DEFAULT_PREFERENCES[k]) for k in ("monthly_budget_usd", "budget_warning_pct", "daily_ai_limit")}


async def _sum(database, match: dict, field: str) -> float:
    rows = await database.api_usage.aggregate([{"$match": match}, {"$group": {"_id": None, "t": {"$sum": f"${field}"}}}]).to_list(1)
    return float(rows[0]["t"]) if rows else 0.0


def budget_status(spend: float, budget: float, warning_pct: float) -> str:
    if budget <= 0 or spend >= budget:
        return "suspended"
    return "warning" if spend >= budget * warning_pct / 100 else "ok"


def project_month_spend(spend: float, now: datetime) -> float:
    start, end = month_bounds(now)
    elapsed = max((now - start).total_seconds(), 1.0)
    return round(spend * (end - start).total_seconds() / elapsed, 4)


async def check_allowance(database, provider_id: str) -> tuple[bool, str]:
    cfg = await database.provider_configs.find_one({"provider_id": provider_id}) or {}
    if not cfg.get("enabled"):
        return False, "Provider is deactivated"
    now = utcnow()
    settings = await _budget_settings(database)
    month_start, _ = month_bounds(now)
    spend = await _sum(database, {"occurred_at": {"$gte": month_start}}, "estimated_cost_usd")
    if budget_status(spend, settings["monthly_budget_usd"], settings["budget_warning_pct"]) == "suspended":
        return False, "Monthly budget reached — automatic suspension"
    since = {"provider_id": provider_id, "occurred_at": {"$gte": day_start(now)}}
    if provider_id == "openai":
        used, limit = await database.api_usage.count_documents(since), settings["daily_ai_limit"]
    else:
        used = await _sum(database, since, "units")
        limit = cfg.get("daily_request_limit", PROVIDER_MAP[provider_id].default_daily_request_limit)
    if used >= limit:
        return False, "Daily request limit reached"
    return True, ""


async def usage_summary(database, user_id: Optional[str] = None) -> dict:
    now = utcnow()
    month_start, month_end = month_bounds(now)
    today_start = day_start(now)
    settings = await _budget_settings(database, user_id)
    spend = round(await _sum(database, {"occurred_at": {"$gte": month_start}}, "estimated_cost_usd"), 4)
    configs = {c["provider_id"]: c for c in await database.provider_configs.find({}, {"_id": 0}).to_list(100)}

    per_provider = await database.api_usage.aggregate([
        {"$match": {"occurred_at": {"$gte": month_start}}},
        {"$group": {"_id": "$provider_id", "requests": {"$sum": "$units"}, "calls": {"$sum": 1},
                    "cost": {"$sum": "$estimated_cost_usd"}, "last": {"$max": "$occurred_at"},
                    "today": {"$sum": {"$cond": [{"$gte": ["$occurred_at", today_start]}, "$units", 0]}},
                    "today_calls": {"$sum": {"$cond": [{"$gte": ["$occurred_at", today_start]}, 1, 0]}},
                    "errors": {"$sum": {"$cond": ["$success", 0, 1]}}}},
    ]).to_list(100)
    by_id = {row["_id"]: row for row in per_provider}

    providers = []
    for p in PROVIDERS:
        row, cfg = by_id.get(p.id, {}), configs.get(p.id, {})
        is_ai = p.id == "openai"
        providers.append({
            "provider_id": p.id, "name": p.name, "enabled": bool(cfg.get("enabled")),
            "requests_today": row.get("today_calls" if is_ai else "today", 0),
            "daily_limit": settings["daily_ai_limit"] if is_ai else cfg.get("daily_request_limit", p.default_daily_request_limit),
            "month_requests": row.get("calls" if is_ai else "requests", 0),
            "month_cost_estimate_usd": round(row.get("cost", 0.0), 4),
            "errors": row.get("errors", 0),
            "last_used_at": row["last"].replace(tzinfo=timezone.utc).isoformat() if row.get("last") else None,
        })

    daily = await database.api_usage.aggregate([
        {"$match": {"occurred_at": {"$gte": month_start}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$occurred_at"}},
                    "cost": {"$sum": "$estimated_cost_usd"}, "requests": {"$sum": "$units"}}},
    ]).to_list(40)
    daily_map = {d["_id"]: d for d in daily}
    series = []
    cursor = month_start
    while cursor < min(month_end, today_start + timedelta(days=1)):
        key = cursor.strftime("%Y-%m-%d")
        series.append({"date": key, "cost": round(daily_map.get(key, {}).get("cost", 0.0), 4),
                       "requests": daily_map.get(key, {}).get("requests", 0)})
        cursor += timedelta(days=1)

    history = await database.api_usage.find({}).sort("occurred_at", -1).limit(50).to_list(50)
    return {
        "period_start": month_start.isoformat(), "period_end": month_end.isoformat(),
        "monthly_budget_usd": settings["monthly_budget_usd"], "budget_warning_pct": settings["budget_warning_pct"],
        "month_spend_estimate_usd": spend, "projected_month_spend_usd": project_month_spend(spend, now),
        "pct_used": round(spend / settings["monthly_budget_usd"] * 100, 2) if settings["monthly_budget_usd"] > 0 else 100.0,
        "status": budget_status(spend, settings["monthly_budget_usd"], settings["budget_warning_pct"]),
        "daily_ai_limit": settings["daily_ai_limit"],
        "ai_calls_today": next(p["requests_today"] for p in providers if p["provider_id"] == "openai"),
        "providers": providers, "daily_series": series,
        "history": [UsageRecord.from_mongo(h).model_dump(mode="json") for h in history],
        "note": "Estimates computed from recorded requests and published unit prices. Not a provider invoice.",
    }
