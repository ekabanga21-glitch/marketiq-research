"""Owner identity, preferences, dashboard layout, notifications, system status, audit log."""
from typing import Literal

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator

from marketiq.audit import AuditEntry, Notification, audit
from marketiq.auth.owner import require_owner
from marketiq.auth.registration import state as registration_state
from marketiq.markets.hours import all_markets
from marketiq.core.config import APP_VERSION, CURRENT_PHASE, environment
from marketiq.core.db import db
from marketiq.core.models import as_utc, utcnow
from marketiq.usage.service import owner_preferences
from datetime import timedelta
from marketiq.preferences import DEFAULT_PREFERENCES, PreferencesUpdate

router = APIRouter()

WIDGET_IDS = [
    "global_indices", "treasury_yields", "commodities", "currencies", "volatility", "sector_performance",
    "market_charts", "economic_releases", "top_stories", "top_themes", "watchlist_developments", "daily_briefing",
    "upcoming_catalysts", "system_status",
]
DEFAULT_LAYOUT = [{"id": w, "visible": True} for w in WIDGET_IDS]


@router.get("/health")
async def health():
    return {"status": "ok", "version": APP_VERSION}


@router.get("/auth/registration")
async def registration_status():
    return {"owner_setup_open": registration_state["owner_exists"] is False}


@router.get("/me")
async def me(owner: dict = Depends(require_owner)):
    return {"email": owner["email"], "env": owner["env"], "role": "owner"}


@router.get("/preferences")
async def get_preferences(owner: dict = Depends(require_owner)):
    doc = await db.user_preferences.find_one({"user_id": owner["user_id"]}, {"_id": 0, "user_id": 0}) or {}
    return {**DEFAULT_PREFERENCES, **{k: v for k, v in doc.items() if k in DEFAULT_PREFERENCES}}


@router.put("/preferences")
async def update_preferences(body: PreferencesUpdate, owner: dict = Depends(require_owner)):
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No changes supplied")
    await db.user_preferences.update_one(
        {"user_id": owner["user_id"]},
        {"$set": {**changes, "updated_at": utcnow()}, "$setOnInsert": {"user_id": owner["user_id"]}},
        upsert=True,
    )
    if set(changes) - {"theme", "sidebar_collapsed"}:
        await audit("preferences_updated", owner["user_id"], {"fields": ",".join(sorted(changes))})
    return await get_preferences(owner)


class WidgetState(BaseModel):
    id: str
    visible: bool


class LayoutUpdate(BaseModel):
    widgets: list[WidgetState]

    @field_validator("widgets")
    @classmethod
    def complete_and_unique(cls, v):
        ids = [w.id for w in v]
        if sorted(ids) != sorted(WIDGET_IDS):
            raise ValueError("Layout must list every known widget exactly once")
        return v


@router.get("/dashboard/layout")
async def get_layout(owner: dict = Depends(require_owner)):
    doc = await db.dashboard_layouts.find_one({"user_id": owner["user_id"]}, {"_id": 0})
    widgets = doc["widgets"] if doc else DEFAULT_LAYOUT
    known = [w for w in widgets if w["id"] in WIDGET_IDS]
    missing = [{"id": w, "visible": True} for w in WIDGET_IDS if w not in {k["id"] for k in known}]
    return {"widgets": known + missing, "is_default": doc is None}


@router.put("/dashboard/layout")
async def save_layout(body: LayoutUpdate, owner: dict = Depends(require_owner)):
    widgets = [w.model_dump() for w in body.widgets]
    await db.dashboard_layouts.update_one(
        {"user_id": owner["user_id"]},
        {"$set": {"widgets": widgets, "updated_at": utcnow()}, "$setOnInsert": {"user_id": owner["user_id"]}},
        upsert=True,
    )
    return {"widgets": widgets, "is_default": False}


@router.delete("/dashboard/layout")
async def reset_layout(owner: dict = Depends(require_owner)):
    await db.dashboard_layouts.delete_one({"user_id": owner["user_id"]})
    return {"widgets": DEFAULT_LAYOUT, "is_default": True}


@router.get("/notifications")
async def list_notifications(owner: dict = Depends(require_owner), limit: int = Query(50, ge=1, le=200)):
    docs = await db.notifications.find({"user_id": owner["user_id"]}).sort("created_at", -1).limit(limit).to_list(limit)
    items = [Notification.from_mongo(d).model_dump(mode="json") for d in docs]
    unread = await db.notifications.count_documents({"user_id": owner["user_id"], "read": False})
    return {"items": items, "unread": unread}


def _oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=404, detail="Not found")


@router.post("/notifications/{notification_id}/read")
async def mark_read(notification_id: str, owner: dict = Depends(require_owner)):
    result = await db.notifications.update_one({"_id": _oid(notification_id), "user_id": owner["user_id"]}, {"$set": {"read": True}})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


@router.post("/notifications/read-all")
async def mark_all_read(owner: dict = Depends(require_owner)):
    result = await db.notifications.update_many({"user_id": owner["user_id"], "read": False}, {"$set": {"read": True}})
    return {"updated": result.modified_count}


@router.get("/system/status")
async def system_status(owner: dict = Depends(require_owner)):
    migrations = [m["migration_id"] for m in await db.schema_migrations.find({}, {"_id": 0}).to_list(100)]
    enabled = await db.provider_configs.count_documents({"enabled": True})
    last_run = await db.ingestion_runs.find_one({"status": {"$in": ["success", "partial"]}}, sort=[("finished_at", -1)])
    last = as_utc(last_run["finished_at"]) if last_run else None
    prefs = await owner_preferences(db)
    interval = prefs.get("news_collection_interval_minutes", DEFAULT_PREFERENCES["news_collection_interval_minutes"])
    stale = bool(last and utcnow() - last > timedelta(minutes=2 * interval + 15))
    return {
        "version": APP_VERSION, "phase": CURRENT_PHASE, "environment": environment(),
        "last_data_update": last.isoformat() if last else None, "data_status": ("stale" if stale else "delayed") if last else "missing",
        "data_status_note": (f"Last successful news collection (every {interval} min). Market data arrives in Phase 4." if last
                             else "No news collected yet. Market data arrives in Phase 4."),
        "providers_enabled": enabled, "migrations_applied": migrations, "server_time": utcnow().isoformat(),
        "registration": registration_state["registration"], "registration_detail": registration_state["detail"],
    }


@router.get("/markets/hours")
async def market_hours(owner: dict = Depends(require_owner)):
    return all_markets(utcnow())


@router.get("/audit")
async def audit_log(owner: dict = Depends(require_owner), limit: int = Query(50, ge=1, le=200),
                    action: Literal["all", "owner_verified", "access_denied", "preferences_updated", "provider_updated"] = "all"):
    query = {} if action == "all" else {"action": action}
    docs = await db.app_logs.find(query).sort("created_at", -1).limit(limit).to_list(limit)
    return {"items": [AuditEntry.from_mongo(d).model_dump(mode="json") for d in docs]}
