"""Data-source registry, provider activation and API usage."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from marketiq.audit import audit, notify
from marketiq.auth.owner import require_owner
from marketiq.core.config import CURRENT_PHASE, env_configured
from marketiq.core.db import db
from marketiq.core.models import utcnow
from marketiq.exports.csv_export import to_csv
from marketiq.providers.registry import PROVIDER_MAP, PROVIDERS
from marketiq.usage.service import owner_preferences, usage_summary
from marketiq.ai.config import AI_ACTIVATION_PHASE, PRICING, TIERS, ai_enabled, model_for

router = APIRouter()


async def _key_configured(provider_id: str) -> bool:
    if provider_id != "openai":
        return env_configured(PROVIDER_MAP[provider_id].key_env) or PROVIDER_MAP[provider_id].key_env is None
    mode = (await owner_preferences(db)).get("ai_key_mode", "emergent_universal")
    return env_configured("EMERGENT_LLM_KEY" if mode == "emergent_universal" else "OPENAI_API_KEY")


def _status(enabled: bool, key_ok: bool, phase: int) -> str:
    if not enabled:
        return "disabled"
    if not key_ok:
        return "awaiting_key"
    return "awaiting_phase" if phase > CURRENT_PHASE else "ready"


async def _rows() -> list[dict]:
    configs = {c["provider_id"]: c for c in await db.provider_configs.find({}, {"_id": 0}).to_list(100)}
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
        })
    return rows


@router.get("/providers")
async def list_providers(owner: dict = Depends(require_owner)):
    return {"items": await _rows(), "current_phase": CURRENT_PHASE}


class ProviderUpdate(BaseModel):
    enabled: Optional[bool] = None
    daily_request_limit: Optional[int] = Field(default=None, ge=0, le=100000)


@router.patch("/providers/{provider_id}")
async def update_provider(provider_id: str, body: ProviderUpdate, owner: dict = Depends(require_owner)):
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


@router.get("/ai/status")
async def ai_status(owner: dict = Depends(require_owner)):
    mode = (await owner_preferences(db)).get("ai_key_mode", "emergent_universal")
    cached = await db.ai_analyses.count_documents({})
    return {
        "enabled": ai_enabled(), "activation_phase": AI_ACTIVATION_PHASE, "key_mode": mode,
        "key_configured": await _key_configured("openai"),
        "tiers": {t: model_for(t) for t in TIERS}, "priced_models": sorted(PRICING),
        "capabilities": ["Configurable model per tier (standard / advanced)", "Structured JSON outputs validated by schema",
                         "Analysis cache keyed by content, model and prompt version", "Token and estimated cost tracking per request",
                         "Daily analysis limit and monthly budget guard", "Server-side key management", "Untrusted-content isolation"],
        "cached_analyses": cached,
    }


@router.get("/usage/summary")
async def get_usage(owner: dict = Depends(require_owner)):
    return await usage_summary(db, owner["user_id"])
