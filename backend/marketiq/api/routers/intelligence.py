"""AI intelligence API (owner-only): settings/approval, event analysis, Market Themes."""
from typing import Literal, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from marketiq.ai.config import APPROVAL_FIELDS, AI_ACTIVATION_PHASE, AISettingsUpdate, get_ai_settings
from marketiq.ai.engine import AIOutputInvalid, AIUnavailable, ai_spend, availability
from marketiq.ai.news_analysis import candidates, run_batch
from marketiq.ai.themes import FILTER_FIELDS, PERIODS, coverage, data_version, generate, theme_events
from marketiq.audit import audit
from marketiq.auth.owner import require_true_owner
from marketiq.core.config import env_configured
from marketiq.core.db import db
from marketiq.core.models import as_utc, utcnow
from marketiq.news.ingest import _acquire_lock, _release_lock
from marketiq.usage.service import day_start, month_bounds

router = APIRouter()
Period = Literal["day", "week", "month", "year"]


def _jsonable(v):
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, dict):
        return {("id" if k == "_id" else k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    if hasattr(v, "isoformat"):
        return as_utc(v).isoformat()
    return v


async def _status_payload() -> dict:
    s = await get_ai_settings(db)
    ok, reason = await availability(db)
    now = utcnow()
    day, reserved = await ai_spend(db, day_start(now))
    month, _ = await ai_spend(db, month_bounds(now)[0])
    return {**{k: v for k, v in s.items() if k != "approved_snapshot"}, "activation_phase": AI_ACTIVATION_PHASE,
            "key_mode": "own_openai_key", "key_configured": env_configured("OPENAI_API_KEY"), "available": ok, "unavailable_reason": reason,
            "spend_today_usd": round(day, 6), "spend_month_usd": round(month, 6), "reserved_usd": round(reserved, 6),
            "cached_analyses": await db.ai_analyses.count_documents({}), "approval_fields": list(APPROVAL_FIELDS)}


@router.get("/ai/status")
async def ai_status(owner: dict = Depends(require_true_owner)):
    return _jsonable(await _status_payload())


@router.put("/ai/settings")
async def update_ai_settings(body: AISettingsUpdate, owner: dict = Depends(require_true_owner)):
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No changes supplied")
    await db.ai_settings.update_one({"_id": "openai"}, {"$set": {**changes, "updated_at": utcnow()}}, upsert=True)
    await audit("ai_settings_updated", owner["user_id"], changes)
    return _jsonable(await _status_payload())


class Approval(BaseModel):
    confirm: bool


@router.post("/ai/approve")
async def approve_ai(body: Approval, owner: dict = Depends(require_true_owner)):
    if not body.confirm:
        raise HTTPException(status_code=422, detail="Explicit confirmation required")
    if not env_configured("OPENAI_API_KEY"):
        raise HTTPException(status_code=409, detail="OpenAI API key not configured")
    s = await get_ai_settings(db)
    snapshot = {k: s[k] for k in APPROVAL_FIELDS}
    await db.ai_settings.update_one({"_id": "openai"}, {"$set": {"approved_at": utcnow(), "approved_snapshot": snapshot, "approved_by": owner["user_id"]}}, upsert=True)
    await db.provider_configs.update_one({"provider_id": "openai"}, {"$set": {"enabled": True, "updated_at": utcnow()}}, upsert=True)
    await audit("ai_paid_requests_approved", owner["user_id"], snapshot)
    return _jsonable(await _status_payload())


@router.post("/ai/revoke")
async def revoke_ai(owner: dict = Depends(require_true_owner)):
    await db.ai_settings.update_one({"_id": "openai"}, {"$set": {"approved_at": None, "approved_snapshot": None}}, upsert=True)
    await db.provider_configs.update_one({"provider_id": "openai"}, {"$set": {"enabled": False, "updated_at": utcnow()}})
    await audit("ai_paid_requests_revoked", owner["user_id"], {})
    return _jsonable(await _status_payload())


class AnalyzeRequest(BaseModel):
    event_ids: list[str] = Field(min_length=1, max_length=5)  # initial live-test ceiling approved by the owner
    force: bool = False


async def _batch(ids: list[ObjectId], force: bool) -> None:
    try:
        await run_batch(db, ids, force)
    finally:
        await _release_lock(db, "ai_analysis")


@router.post("/ai/analyze", status_code=202)
async def analyze(body: AnalyzeRequest, background: BackgroundTasks, owner: dict = Depends(require_true_owner)):
    try:
        ids = list(dict.fromkeys(ObjectId(i) for i in body.event_ids))
    except (InvalidId, TypeError):
        raise HTTPException(status_code=422, detail="Invalid event id")
    if await db.news_events.count_documents({"_id": {"$in": ids}}) != len(ids):
        raise HTTPException(status_code=404, detail="Unknown event")
    ok, reason = await availability(db)
    if not ok:
        raise HTTPException(status_code=409, detail=reason)
    if not await _acquire_lock(db, "ai_analysis", minutes=20):
        raise HTTPException(status_code=409, detail="An AI job (analysis or theme generation) is already running")
    await db.news_events.update_many({"_id": {"$in": ids}}, {"$set": {"ai.status": "pending", "ai.pending_since": utcnow()}})
    await db.news_articles.update_many({"event_id": {"$in": ids}}, {"$set": {"ai_status": "pending"}})
    await audit("ai_analyze_requested", owner["user_id"], {"events": len(ids), "force": body.force})
    background.add_task(_batch, ids, body.force)
    return {"accepted": True, "queued": [str(i) for i in ids]}


@router.get("/ai/candidates")
async def ai_candidates(owner: dict = Depends(require_true_owner), limit: int = 5):
    evs = await candidates(db, min(max(limit, 1), 10))
    return {"items": [{"id": str(e["_id"]), "headline": e["headline"], "quality": e.get("quality"), "category": e.get("category")} for e in evs]}


@router.get("/ai/analyses/{analysis_id}")
async def get_analysis(analysis_id: str, owner: dict = Depends(require_true_owner)):
    try:
        doc = await db.ai_analyses.find_one({"_id": ObjectId(analysis_id)}, {"output": 0, "cache_key": 0})
    except InvalidId:
        doc = None
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    return _jsonable(doc)


def _filters(region, sector, industry, asset_class) -> dict:
    return {k: v for k, v in (("asset_class", asset_class), ("industry", industry), ("region", region), ("sector", sector)) if v}


@router.get("/themes")
async def get_themes(owner: dict = Depends(require_true_owner), period: Period = "week", region: Optional[str] = None,
                     sector: Optional[str] = None, industry: Optional[str] = None, asset_class: Optional[str] = None):
    filters = _filters(region, sector, industry, asset_class)
    run = await db.theme_runs.find_one({"period": period, "filters": filters}, sort=[("generated_at", -1)])
    events = await theme_events(db, period, filters)
    facets = {k: sorted(v for v in await db.news_events.distinct(f, {"ai.status": "analyzed"}) if v) for k, f in FILTER_FIELDS.items()}
    return _jsonable({"run": run, "coverage": await coverage(db, period), "analyzed_events_available": len(events),
                      "outdated": bool(run) and run["data_version"] != data_version(events), "facets": facets, "periods": list(PERIODS)})


class ThemeRequest(BaseModel):
    period: Period
    region: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    asset_class: Optional[str] = None


@router.post("/themes/generate")
async def generate_themes(body: ThemeRequest, owner: dict = Depends(require_true_owner)):
    if not await _acquire_lock(db, "ai_analysis", minutes=10):
        raise HTTPException(status_code=409, detail="An AI job (analysis or theme generation) is already running")
    try:
        run = await generate(db, body.period, _filters(body.region, body.sector, body.industry, body.asset_class))
    except (AIUnavailable, AIOutputInvalid) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    finally:
        await _release_lock(db, "ai_analysis")
    await audit("themes_generated", owner["user_id"], {"period": body.period, "status": run["status"]})
    return _jsonable(run)
