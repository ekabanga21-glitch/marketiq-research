"""Markets / Sectors / Macro / Calendar API (owner-only) and the scheduled market-data webhook."""
import hmac
import os
import re
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from marketiq.audit import audit
from marketiq.auth.owner import require_owner, require_true_owner
from marketiq.core.db import db
from marketiq.core.models import as_utc, utcnow
from marketiq.markets import service
from marketiq.markets.calc import PERIODS
from marketiq.markets.catalog import (
    CATEGORIES,
    IMF_COUNTRIES,
    IMF_INDICATORS,
    INSTRUMENT_MAP,
    MACRO,
)
from marketiq.markets.collect import JOB_FUNCS, run_jobs

router = APIRouter()
Group = Literal["equities", "fixed_income", "commodities", "fx", "volatility", "digital", "sectors"]
Period = Literal["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y"]


@router.get("/markets/overview")
async def markets_overview(owner: dict = Depends(require_owner), group: Group | None = None):
    return {"items": await service.overview(db, group), "periods": PERIODS}


@router.get("/markets/history")
async def markets_history(owner: dict = Depends(require_owner), ids: str = Query(..., max_length=400), period: Period = "1Y",
                          mode: Literal["price", "normalized"] = "price", start: str | None = None, end: str | None = None):
    id_list = [i for i in dict.fromkeys(ids.split(",")) if i]
    if not 1 <= len(id_list) <= 8:
        raise HTTPException(status_code=422, detail="Provide 1–8 instrument ids")
    from marketiq.api.routers.research import resolve
    try:
        insts = [await resolve(i) for i in id_list]
    except HTTPException:
        raise HTTPException(status_code=422, detail="Unknown instrument id")
    for d in (start, end):
        if d:
            try:
                date.fromisoformat(d)
            except ValueError:
                raise HTTPException(status_code=422, detail="Dates must be YYYY-MM-DD")
    return await service.history(db, insts, period, mode, start, end)


@router.get("/sectors")
async def sectors(owner: dict = Depends(require_owner), period: Literal["1D", "1W", "1M", "3M", "YTD", "1Y"] = "1M"):
    return await service.sectors(db, period)


@router.get("/sectors/intel")
async def sector_intel(owner: dict = Depends(require_owner), sector: str = Query(..., max_length=60)):
    return await service.sector_intel(db, sector)


@router.get("/macro")
async def macro(owner: dict = Depends(require_owner), category: str | None = None, country: str | None = None):
    return {"items": await service.macro(db, category, country), "categories": CATEGORIES, "countries": sorted({s["country"] for s in MACRO})}


@router.get("/macro/series/{series_id}")
async def macro_series(series_id: str, owner: dict = Depends(require_owner), years: int = Query(10, ge=1, le=40)):
    s = next((x for x in MACRO if x["id"] == series_id), None)
    if not s:
        raise HTTPException(status_code=404, detail="Unknown series")
    obs = await service.macro_series_obs(db, series_id, (date.today() - timedelta(days=365 * years)).isoformat())
    return {"row": await service.macro_row(db, s), "series": obs}


@router.get("/macro/yields")
async def yields(owner: dict = Depends(require_owner)):
    return await service.yields(db)


@router.get("/macro/forecasts")
async def forecasts(owner: dict = Depends(require_owner), indicator: str | None = None, country: str | None = None):
    return {**await service.forecasts(db, indicator, country), "indicators": {k: v[0] for k, v in IMF_INDICATORS.items()}, "countries": IMF_COUNTRIES}


@router.get("/calendar")
async def calendar(owner: dict = Depends(require_owner), start: str | None = None, end: str | None = None, country: str | None = None,
                   category: str | None = None, importance: Literal["high", "medium", "low"] | None = None,
                   status: Literal["scheduled", "released", "unconfirmed"] | None = None):
    today = date.today()
    try:
        s = date.fromisoformat(start) if start else today
        e = date.fromisoformat(end) if end else today + timedelta(days=13)
    except ValueError:
        raise HTTPException(status_code=422, detail="Dates must be YYYY-MM-DD")
    if (e - s).days > 120 or e < s:
        raise HTTPException(status_code=422, detail="Range must be 0–120 days")
    st = await db.collection_state.find_one({"_id": "calendar:fred"}) or {}
    return {"items": await service.calendar(db, s.isoformat(), e.isoformat(), country, category, importance, status), "start": s.isoformat(), "end": e.isoformat(),
            "coverage_note": "FRED release calendar for releases linked to MarketIQ's macro series (−14 to +60 days collected). Postponements/cancellations are not flagged by FRED.",
            "last_success": as_utc(st["last_success"]).isoformat() if st.get("last_success") else None, "categories": CATEGORIES}


@router.get("/markets/status")
async def markets_status(owner: dict = Depends(require_owner)):
    jobs = {}
    for j in JOB_FUNCS:
        st = await db.collection_state.find_one({"_id": f"job:{j}"}) or {}
        jobs[j] = {"last_success": as_utc(st["last_success"]).isoformat() if st.get("last_success") else None,
                   "last_attempt": as_utc(st["last_attempt"]).isoformat() if st.get("last_attempt") else None, "last_error": st.get("last_error")}
    errors = await db.collection_state.find({"last_error": {"$ne": None}, "_id": {"$not": re.compile("^job:")}}, {"last_error": 1, "provider": 1}).to_list(100)
    return {"jobs": jobs, "errors": [{"target": e["_id"], "provider": e.get("provider"), "error": e["last_error"]} for e in errors]}


class CollectRequest(BaseModel):
    jobs: list[Literal["quotes", "history", "macro", "calendar", "forecasts", "company_news"]] | None = None
    force: bool = False


async def _run(jobs, force, trigger):
    await run_jobs(db, jobs, force, trigger)


@router.post("/markets/collect", status_code=202)
async def collect(body: CollectRequest, background: BackgroundTasks, owner: dict = Depends(require_true_owner)):
    lock = await db.job_locks.find_one({"_id": "markets_collection"})
    if lock and lock.get("locked_until") and as_utc(lock["locked_until"]) > utcnow():
        raise HTTPException(status_code=409, detail="A market-data collection is already running")
    await audit("markets_collect_requested", owner["user_id"], body.model_dump())
    background.add_task(_run, body.jobs, body.force, "manual")
    return {"accepted": True}


@router.post("/jobs/collect-markets", status_code=202)
async def cron_collect_markets(request: Request, background: BackgroundTasks):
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
        await db.cron_runs.insert_one({"run_id": f"markets:{run_id}", "received_at": utcnow()})
    except DuplicateKeyError:
        return {"accepted": True, "duplicate": True}
    background.add_task(_run, None, False, "scheduled")
    return {"accepted": True}
