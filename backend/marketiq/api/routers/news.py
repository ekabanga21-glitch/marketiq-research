"""News Center API (owner-only) and the scheduled collection webhook."""
import hmac
import os
import re
from datetime import datetime, timedelta
from typing import Literal, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from marketiq.audit import audit
from marketiq.auth.owner import require_owner, require_true_owner
from marketiq.core.db import db
from marketiq.core.models import as_utc, utcnow
from marketiq.news.classify import QUALITY_LABELS, QUALITY_ORDER
from marketiq.news.ingest import collect_news
from marketiq.preferences import DEFAULT_PREFERENCES
from marketiq.usage.service import owner_preferences

router = APIRouter()
Quality = Literal["material", "emerging", "contextual", "noise", "unclassified"]


def _oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=404, detail="Not found")


def _value(v):
    if isinstance(v, dict):
        return {k: _value(x) for k, x in v.items()}
    return str(v) if isinstance(v, ObjectId) else as_utc(v).isoformat() if isinstance(v, datetime) else v


def _serialize(doc: dict) -> dict:
    out = {}
    for k, v in doc.items():
        out["id" if k == "_id" else k] = _value(v)
    if "quality" in doc:
        out["effective_quality"] = doc.get("quality_override") or doc.get("quality_ai") or doc["quality"]
        out["quality_source"] = "override" if doc.get("quality_override") else "ai" if doc.get("quality_ai") else "rules"
    return out


EFFECTIVE = {"$ifNull": ["$quality_override", {"$ifNull": ["$quality_ai", "$quality"]}]}
AiStatus = Literal["analyzed", "not_analyzed", "pending", "failed", "insufficient_evidence"]


def _filters(q, date_from, date_to, publisher, source_type, region, sector, industry, asset_class, category, quality, ticker, saved, unread,
             ai_status=None, min_materiality=None) -> dict:
    f: dict = {}
    if ai_status:
        f["ai_status"] = {"$in": ["not_analyzed", None]} if ai_status == "not_analyzed" else ai_status
    if min_materiality is not None:
        f["ai_materiality"] = {"$gte": min_materiality}
    if q:
        f["$text"] = {"$search": q[:200]}
    if date_from or date_to:
        f["published_at"] = {k: v for k, v in (("$gte", date_from), ("$lte", date_to)) if v}
    for field, value in (("publisher", publisher), ("source_type", source_type), ("region", region), ("sectors", sector),
                         ("industries", industry), ("asset_classes", asset_class), ("category", category), ("tickers", ticker)):
        if value:
            f[field] = value
    if quality:
        f["$or"] = [{"quality_override": quality}, {"quality_override": None, "quality_ai": quality},
                    {"quality_override": None, "quality_ai": None, "quality": quality}]
    if saved:
        f["bookmarked"] = True
    if unread:
        f["read"] = False
    return f


@router.get("/news/articles")
async def list_articles(owner: dict = Depends(require_owner), q: Optional[str] = None, date_from: Optional[datetime] = None,
                        date_to: Optional[datetime] = None, publisher: Optional[str] = None, source_type: Optional[str] = None,
                        region: Optional[str] = None, sector: Optional[str] = None, industry: Optional[str] = None,
                        asset_class: Optional[str] = None, category: Optional[str] = None, quality: Optional[Quality] = None,
                        ticker: Optional[str] = None, saved: bool = False, unread: bool = False, event_id: Optional[str] = None,
                        skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    f = _filters(q, date_from, date_to, publisher, source_type, region, sector, industry, asset_class, category, quality, ticker, saved, unread)
    if event_id:
        f["event_id"] = _oid(event_id)
    total = await db.news_articles.count_documents(f)
    docs = await db.news_articles.find(f).sort("published_at", -1).skip(skip).limit(limit).to_list(limit)
    return {"items": [_serialize(d) for d in docs], "total": total}


@router.get("/news/events")
async def list_events(owner: dict = Depends(require_owner), q: Optional[str] = None, date_from: Optional[datetime] = None,
                      date_to: Optional[datetime] = None, publisher: Optional[str] = None, source_type: Optional[str] = None,
                      region: Optional[str] = None, sector: Optional[str] = None, industry: Optional[str] = None,
                      asset_class: Optional[str] = None, category: Optional[str] = None, quality: Optional[Quality] = None,
                      ticker: Optional[str] = None, saved: bool = False, unread: bool = False,
                      ai_status: Optional[AiStatus] = None, min_materiality: Optional[int] = Query(None, ge=0, le=100),
                      sort: Literal["priority", "latest"] = "priority", skip: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
    f = _filters(q, date_from, date_to, publisher, source_type, region, sector, industry, asset_class, category, quality, ticker, saved, unread,
                 ai_status, min_materiality)
    pipeline = [{"$match": f}, {"$addFields": {"eq": EFFECTIVE}},
                {"$group": {"_id": "$event_id", "matched": {"$sum": 1}, "eq": {"$min": {"$indexOfArray": [QUALITY_ORDER, "$eq"]}},
                            "mat": {"$max": {"$ifNull": ["$ai_materiality", -1]}}, "latest": {"$max": "$published_at"}}},
                {"$sort": {"eq": 1, "mat": -1, "latest": -1} if sort == "priority" else {"latest": -1}},
                {"$facet": {"page": [{"$skip": skip}, {"$limit": limit}], "total": [{"$count": "n"}]}}]
    res = (await db.news_articles.aggregate(pipeline).to_list(1))[0]
    ids = [r["_id"] for r in res["page"]]
    events = {e["_id"]: e for e in await db.news_events.find({"_id": {"$in": ids}}).to_list(len(ids))}
    items = [{**_serialize(events[r["_id"]]), "effective_quality": QUALITY_ORDER[r["eq"]], "matched_articles": r["matched"]}
             for r in res["page"] if r["_id"] in events]
    return {"items": items, "total": res["total"][0]["n"] if res["total"] else 0}


@router.get("/news/events/{event_id}")
async def get_event(event_id: str, owner: dict = Depends(require_owner)):
    event = await db.news_events.find_one({"_id": _oid(event_id)})
    if not event:
        raise HTTPException(status_code=404, detail="Not found")
    articles = await db.news_articles.find({"event_id": event["_id"]}).sort("published_at", 1).to_list(200)
    ai = event.get("ai") or {}
    analysis = await db.ai_analyses.find_one({"_id": ai["analysis_id"]}, {"verified_output": 1, "usage": 1, "estimated_cost_usd": 1}) if ai.get("analysis_id") else None
    return {"event": _serialize(event), "articles": [_serialize(a) for a in articles],
            "analysis": {"output": analysis.get("verified_output"), "usage": analysis.get("usage"), "estimated_cost_usd": analysis.get("estimated_cost_usd")} if analysis else None}


class ArticleUpdate(BaseModel):
    read: Optional[bool] = None
    bookmarked: Optional[bool] = None
    quality_override: Optional[Quality | Literal["none"]] = None


@router.patch("/news/articles/{article_id}")
async def update_article(article_id: str, body: ArticleUpdate, owner: dict = Depends(require_owner)):
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No changes supplied")
    if changes.get("quality_override") == "none":
        changes["quality_override"] = None
    doc = await db.news_articles.find_one_and_update({"_id": _oid(article_id)}, {"$set": changes}, return_document=True)
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    if "quality_override" in changes:
        await audit("news_override", owner["user_id"], {"article": article_id, "quality": changes["quality_override"] or "auto"})
    return _serialize(doc)


@router.get("/news/stats")
async def news_stats(owner: dict = Depends(require_owner)):
    by_quality = {r["_id"]: r["n"] for r in await db.news_articles.aggregate([
        {"$group": {"_id": EFFECTIVE, "n": {"$sum": 1}}}]).to_list(10)}
    facets = {}
    for field in ("publisher", "source_type", "region", "category", "asset_classes", "tickers", "sectors", "industries"):
        facets[field] = sorted(v for v in await db.news_articles.distinct(field) if v)
    runs = await db.ingestion_runs.find({}).sort("started_at", -1).limit(10).to_list(10)
    last_ok = await db.ingestion_runs.find_one({"status": {"$in": ["success", "partial"]}}, sort=[("finished_at", -1)])
    return {
        "articles": await db.news_articles.count_documents({}), "events": await db.news_events.count_documents({}),
        "duplicates": await db.news_articles.count_documents({"relation": "duplicate"}),
        "multi_source_events": await db.news_events.count_documents({"article_count": {"$gt": 1}}),
        "unread": await db.news_articles.count_documents({"read": False}), "saved": await db.news_articles.count_documents({"bookmarked": True}),
        "by_quality": {k: by_quality.get(k, 0) for k in QUALITY_ORDER}, "quality_labels": QUALITY_LABELS, "facets": facets,
        "last_success_at": as_utc(last_ok["finished_at"]).isoformat() if last_ok else None,
        "runs": [_serialize(r) for r in runs],
    }


@router.post("/news/collect")
async def collect_now(owner: dict = Depends(require_true_owner)):
    result = await collect_news(db, trigger="manual")
    await audit("news_collect", owner["user_id"], {"status": result["status"]})
    return result


async def _scheduled_collection() -> None:
    prefs = await owner_preferences(db)
    interval = prefs.get("news_collection_interval_minutes", DEFAULT_PREFERENCES["news_collection_interval_minutes"])
    last = await db.ingestion_runs.find_one({"trigger": "scheduled"}, sort=[("started_at", -1)])
    if last and utcnow() - as_utc(last["started_at"]) < timedelta(minutes=interval - 1):
        return
    await collect_news(db, trigger="scheduled")


@router.post("/jobs/collect-news", status_code=202)
async def cron_collect_news(request: Request, background: BackgroundTasks):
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
        await db.cron_runs.insert_one({"run_id": run_id, "received_at": utcnow()})
    except DuplicateKeyError:
        return {"accepted": True, "duplicate": True}
    background.add_task(_scheduled_collection)
    return {"accepted": True}
