"""Data-source registry, provider activation and API usage."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from marketiq.audit import audit, notify
from marketiq.auth.owner import require_owner, require_true_owner
from marketiq.core.config import CURRENT_PHASE, env_configured
from marketiq.core.db import db
from marketiq.core.models import utcnow
from marketiq.exports.csv_export import to_csv
from marketiq.providers.registry import PROVIDER_MAP, PROVIDERS
from datetime import datetime

from marketiq.usage.service import day_start, owner_preferences, usage_summary
from marketiq.ai.config import get_ai_settings

router = APIRouter()


async def _key_configured(provider_id: str) -> bool:
    if provider_id != "openai":
        return env_configured(PROVIDER_MAP[provider_id].key_env) or PROVIDER_MAP[provider_id].key_env is None
    return env_configured("OPENAI_API_KEY")


def _status(enabled: bool, key_ok: bool, phase: int) -> str:
    if not enabled:
        return "disabled"
    if not key_ok:
        return "awaiting_key"
    return "awaiting_phase" if phase > CURRENT_PHASE else "ready"


async def _rows() -> list[dict]:
    configs = {c["provider_id"]: c for c in await db.provider_configs.find({}, {"_id": 0}).to_list(100)}
    health = {h["_id"]: h for h in await db.collection_state.aggregate([
        {"$sort": {"last_attempt": -1}},
        {"$group": {"_id": "$provider", "last_success": {"$max": "$last_success"}, "errors": {"$sum": {"$cond": [{"$ifNull": ["$last_error", False]}, 1, 0]}},
                    "last_error": {"$first": "$last_error"}}}]).to_list(50)}
    rows = []
    for p in PROVIDERS:
        cfg = configs.get(p.id, {})
        key_ok = await _key_configured(p.id)
        enabled = bool(cfg.get("enabled"))
        rows.append({
            **p.model_dump(), "enabled": enabled, "key_configured": key_ok,
            "daily_request_limit": cfg.get("daily_request_limit", p.default_daily_request_limit),
            "status": _status(enabled, key_ok, p.planned_phase),
            "updated_at": cfg["updated_at"].isoformat() + "Z" if cfg.get("updated_at") else None,
            "last_success": health[p.id]["last_success"].isoformat() + "Z" if health.get(p.id, {}).get("last_success") else None,
            "targets_with_errors": health.get(p.id, {}).get("errors", 0), "last_error": health.get(p.id, {}).get("last_error"),
        })
    return rows


@router.get("/providers")
async def list_providers(owner: dict = Depends(require_owner)):
    return {"items": await _rows(), "current_phase": CURRENT_PHASE}


class ProviderUpdate(BaseModel):
    enabled: Optional[bool] = None
    daily_request_limit: Optional[int] = Field(default=None, ge=0, le=100000)


@router.patch("/providers/{provider_id}")
async def update_provider(provider_id: str, body: ProviderUpdate, owner: dict = Depends(require_true_owner)):
    provider = PROVIDER_MAP.get(provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Unknown provider")
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No changes supplied")
    if changes.get("enabled") and not provider.approved:
        raise HTTPException(status_code=409, detail=f"{provider.name} cannot be activated. {provider.approval_note}")
    await db.provider_configs.update_one(
        {"provider_id": provider_id}, {"$set": {**changes, "updated_at": utcnow()}, "$setOnInsert": {"provider_id": provider_id}}, upsert=True,
    )
    await audit("provider_updated", owner["user_id"], {"provider": provider_id, **changes})
    if "enabled" in changes:
        state = "activated" if changes["enabled"] else "deactivated"
        await notify(owner["user_id"], f"{provider.name} {state}",
                     f"Manual {'activation' if changes['enabled'] else 'deactivation'} recorded. No data is collected until Phase {provider.planned_phase} is built.",
                     category="provider")
    return next(r for r in await _rows() if r["id"] == provider_id)


@router.get("/providers/export.csv")
async def export_providers(owner: dict = Depends(require_owner)):
    cols = ["id", "name", "category", "coverage", "regions", "freshness", "rate_limit", "daily_request_limit",
            "licensing", "deployment_notes", "cost", "planned_phase", "approved", "enabled", "key_configured", "status", "last_verified"]
    return Response(to_csv(await _rows(), cols), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=marketiq_data_sources.csv"})


@router.get("/usage/summary")
async def get_usage(owner: dict = Depends(require_owner)):
    summary = await usage_summary(db, owner["user_id"])
    s = await get_ai_settings(db)
    rows = await db.api_usage.aggregate([{"$match": {"provider_id": "openai", "occurred_at": {"$gte": datetime.fromisoformat(summary["period_start"])}}},
                                         {"$group": {"_id": None, "requests": {"$sum": 1}, "failed": {"$sum": {"$cond": ["$success", 0, 1]}},
                                                     "retries": {"$sum": {"$ifNull": ["$retries", 0]}}, "input_tokens": {"$sum": {"$ifNull": ["$input_tokens", 0]}},
                                                     "output_tokens": {"$sum": {"$ifNull": ["$output_tokens", 0]}}, "cost": {"$sum": "$estimated_cost_usd"}}}]).to_list(1)
    r = rows[0] if rows else {}
    today = await db.api_usage.aggregate([{"$match": {"provider_id": "openai", "occurred_at": {"$gte": day_start(utcnow())}}},
                                          {"$group": {"_id": None, "cost": {"$sum": "$estimated_cost_usd"}}}]).to_list(1)
    summary["ai"] = {"model": s["model"], "approved": s["approved"], "input_per_million_usd": s["input_per_million_usd"],
                     "output_per_million_usd": s["output_per_million_usd"], "daily_budget_usd": s["daily_budget_usd"],
                     "monthly_budget_usd": s["monthly_budget_usd"], "requests": r.get("requests", 0), "failed": r.get("failed", 0),
                     "retries": r.get("retries", 0), "input_tokens": r.get("input_tokens", 0), "output_tokens": r.get("output_tokens", 0),
                     "month_cost_usd": round(r.get("cost", 0.0), 6), "today_cost_usd": round(today[0]["cost"], 6) if today else 0.0,
                     "note": "Application-side estimates from returned token usage and configured prices — not provider billing and not a provider-enforced cap."}
    return summary
