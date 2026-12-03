"""Phase 7 API: briefings, alert rules, in-app alerts, automation settings/status and the scheduled automation webhook (owner-only)."""
import hmac
import os
import re
from datetime import date, datetime
from typing import Literal, Optional

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, model_validator
from pymongo.errors import DuplicateKeyError

from marketiq import automation as A
from marketiq.auth.owner import require_owner
from marketiq.core.db import db, owner_db
from marketiq.core.models import as_utc, utcnow
from marketiq.markets.catalog import INSTRUMENT_MAP

router = APIRouter()
RuleType = Literal["watchlist_news", "price", "event", "research", "system"]


def _j(doc: dict) -> dict:
    out = {}
    for k, v in doc.items():
        k = "id" if k == "_id" else k
        out[k] = str(v) if isinstance(v, ObjectId) else as_utc(v).isoformat() if isinstance(v, datetime) else _j(v) if isinstance(v, dict) else v
    return out


def _oid(x: str) -> ObjectId:
    if not ObjectId.is_valid(x):
        raise HTTPException(status_code=404, detail="Not found")
    return ObjectId(x)


class GenerateIn(BaseModel):
    kind: Literal["daily", "weekly"]
    for_date: Optional[date] = None


@router.get("/briefings")
async def list_briefings(owner: dict = Depends(require_owner), kind: Optional[Literal["daily", "weekly"]] = None,
                         date_from: Optional[date] = None, date_to: Optional[date] = None, limit: int = Query(50, ge=1, le=200)):
    q = {**({"kind": kind} if kind else {})}
    if date_from or date_to:
        q["for_date"] = {**({"$gte": date_from.isoformat()} if date_from else {}), **({"$lte": date_to.isoformat()} if date_to else {})}
    docs = await db.briefings.find(q, {"sections": 0, "limitations": 0}).sort("generated_at", -1).to_list(limit)
    return {"items": [_j(d) for d in docs]}


@router.post("/briefings/generate")
async def generate_briefing(body: GenerateIn, owner: dict = Depends(require_owner)):
    s = await A.get_settings(db)
    on = body.for_date or utcnow().astimezone(A.ZoneInfo(s["timezone"])).date()
    if on > utcnow().astimezone(A.ZoneInfo(s["timezone"])).date():
        raise HTTPException(status_code=422, detail="A briefing cannot cover a future period")
    doc = await A.build_briefing(db, body.kind, on, "manual", s, up_to_now=body.for_date is None)
    return {"id": await A.save_briefing(db, doc)}


@router.get("/briefings/{bid}")
async def get_briefing(bid: str, owner: dict = Depends(require_owner)):
    doc = await db.briefings.find_one({"_id": _oid(bid)})
    if not doc:
        raise HTTPException(status_code=404, detail="Briefing not found")
    return _j(doc)


@router.get("/briefings/{bid}/markdown", response_class=PlainTextResponse)
async def briefing_markdown(bid: str, owner: dict = Depends(require_owner)):
    doc = await db.briefings.find_one({"_id": _oid(bid)})
    if not doc:
        raise HTTPException(status_code=404, detail="Briefing not found")
    return A.to_markdown(doc)


class RuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    type: RuleType
    enabled: bool = True
    params: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self):
        p = self.params
        if self.type == "price":
            if p.get("mode") not in ("pct_change_1d", "above", "below") or not isinstance(p.get("threshold"), (int, float)) or not p.get("instrument_id"):
                raise ValueError("Price rules need instrument_id, mode (pct_change_1d|above|below) and a numeric threshold")
            if p["mode"] == "pct_change_1d" and (p["threshold"] <= 0 or INSTRUMENT_MAP.get(p["instrument_id"], {}).get("kind") in ("yield", "spread")):
                raise ValueError("Percentage-change thresholds must be positive and are not available for yields or spreads")
        if self.type == "event" and not 0 <= int(p.get("days_ahead", 2)) <= 14:
            raise ValueError("days_ahead must be 0–14")
        return self


async def _check_instrument(iid: str):
    if iid not in INSTRUMENT_MAP and not await db.price_history.find_one({"instrument_id": iid}, {"_id": 1}):
        raise HTTPException(status_code=422, detail="No stored price observations for this instrument; price alerts never trigger provider requests")


@router.get("/alert-rules")
async def list_rules(owner: dict = Depends(require_owner)):
    return {"items": [_j(r) for r in await db.alert_rules.find().sort("created_at", -1).to_list(50)]}


@router.post("/alert-rules")
async def create_rule(body: RuleIn, owner: dict = Depends(require_owner)):
    if body.type == "price":
        await _check_instrument(body.params["instrument_id"])
    if await db.alert_rules.count_documents({}) >= 50:
        raise HTTPException(status_code=422, detail="At most 50 alert rules")
    r = await db.alert_rules.insert_one({**body.model_dump(), "created_at": utcnow(), "updated_at": utcnow(), "state": {}})
    return {"id": str(r.inserted_id)}


@router.put("/alert-rules/{rid}")
async def update_rule(rid: str, body: RuleIn, owner: dict = Depends(require_owner)):
    prev = await db.alert_rules.find_one({"_id": _oid(rid)})
    if not prev:
        raise HTTPException(status_code=404, detail="Rule not found")
    if body.type == "price":
        await _check_instrument(body.params["instrument_id"])
    reset = {"state": {}} if body.params != prev["params"] or body.type != prev["type"] else {}
    await db.alert_rules.update_one({"_id": prev["_id"]}, {"$set": {**body.model_dump(), **reset, "updated_at": utcnow()}})
    return {"ok": True}


@router.delete("/alert-rules/{rid}")
async def delete_rule(rid: str, owner: dict = Depends(require_owner)):
    await db.alert_rules.delete_one({"_id": _oid(rid)})
    return {"ok": True}


@router.get("/alerts")
async def list_alerts(owner: dict = Depends(require_owner), type: Optional[RuleType] = None, unread: bool = False, limit: int = Query(100, ge=1, le=300)):
    q = {**({"type": type} if type else {}), **({"read": False} if unread else {})}
    docs = await db.alerts.find(q).sort("created_at", -1).to_list(limit)
    return {"items": [_j(d) for d in docs], "unread": await db.alerts.count_documents({"read": False})}


@router.post("/alerts/{aid}/read")
async def read_alert(aid: str, owner: dict = Depends(require_owner), read: bool = True):
    await db.alerts.update_one({"_id": _oid(aid)}, {"$set": {"read": read}})
    return {"ok": True}


@router.post("/alerts/read-all")
async def read_all(owner: dict = Depends(require_owner)):
    await db.alerts.update_many({"read": False}, {"$set": {"read": True}})
    return {"ok": True}


class SettingsIn(BaseModel):
    timezone: str = "America/New_York"
    daily_time: str = Field("07:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    weekly_day: int = Field(5, ge=0, le=6)
    daily_enabled: bool = True
    weekly_enabled: bool = True
    alerts_enabled: bool = True
    alert_interval_minutes: int = Field(15, ge=15, le=1440)


@router.get("/automation/settings")
async def get_settings(owner: dict = Depends(require_owner)):
    return await A.get_settings(db)


@router.put("/automation/settings")
async def put_settings(body: SettingsIn, owner: dict = Depends(require_owner)):
    try:
        A.ZoneInfo(body.timezone)
    except Exception:
        raise HTTPException(status_code=422, detail="Unknown time zone")
    await db.automation_settings.update_one({"_id": "default"}, {"$set": {**body.model_dump(), "updated_at": utcnow()}}, upsert=True)
    return {"ok": True}


@router.get("/automation/status")
async def automation_status(owner: dict = Depends(require_owner)):
    s = await A.get_settings(db)
    runs = [_j(r) for r in await db.automation_runs.find().sort("started_at", -1).to_list(10)]
    last_err = next((r for r in runs if r["status"] == "error"), None)
    return {"settings": s, "next": A.next_times(s, utcnow()), "job": {"name": "automation", "cron": "*/15 * * * *", "endpoint": "/api/jobs/automation"},
            "last_run": runs[0] if runs else None, "last_error": last_err, "runs": runs,
            "note": "Uses stored data only; the scheduled job never requests providers or AI. Next run times are the next eligible 15-minute scheduler tick at or after these times."}


@router.post("/automation/evaluate")
async def evaluate_now(owner: dict = Depends(require_owner)):
    return await A.evaluate_alerts(db)


@router.get("/briefings-overview")
async def overview(owner: dict = Depends(require_owner)):
    latest = await db.briefings.find_one({"kind": "daily"}, {"sections": 0, "limitations": 0}, sort=[("generated_at", -1)])
    important = await db.alerts.find({"type": {"$in": ["price", "watchlist_news", "system"]}}).sort("created_at", -1).to_list(5)
    return {"latest_daily": _j(latest) if latest else None, "unread": await db.alerts.count_documents({"read": False}),
            "recent_alerts": [_j(a) for a in important], "upcoming": await A._upcoming(db, utcnow(), 7)}


@router.post("/jobs/automation", status_code=202)
async def cron_automation(request: Request, background: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    auth = request.headers.get("authorization", "")
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    if not secret or not re.match(r"^Bearer \S+$", auth) or not hmac.compare_digest(auth[7:], secret):
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        envelope = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid body")
    run_id = request.headers.get("x-webhook-id") or (envelope or {}).get("run_id")
    if not run_id:
        raise HTTPException(status_code=400, detail="Missing run id")
    try:
        await owner_db.cron_runs.insert_one({"run_id": f"automation:{run_id}", "received_at": utcnow()})
    except DuplicateKeyError:
        return {"accepted": True, "duplicate": True}
    background.add_task(A.run_automation, owner_db)
    return {"accepted": True}
