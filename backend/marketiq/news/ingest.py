"""News ingestion: locking, incremental collection, dedup, event grouping, classification, run records."""
import logging
from datetime import timedelta

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from marketiq.core.config import env_configured
from marketiq.core.models import utcnow
from marketiq.news.adapters import OFFICIAL_FEEDS, FinnhubNewsAdapter, RawItem, RssAdapter
import re

from marketiq.news.classify import QUALITY_ORDER, UPDATE, classify

NUMBER = re.compile(r"\b\d[\d.,]*\b")
from marketiq.news.normalize import clean_text, content_hash, normalize_url, similarity
from marketiq.providers.base import ProviderSuspended
from marketiq.usage.service import check_allowance

log = logging.getLogger(__name__)
LOCK_ID = "news_collection"
GROUP_WINDOW = timedelta(hours=48)
SIMILARITY_THRESHOLD = 0.5


async def _acquire_lock(db, lock_id: str = LOCK_ID, minutes: int = 10) -> bool:
    now = utcnow()
    try:
        doc = await db.job_locks.find_one_and_update(
            {"_id": lock_id, "locked_until": {"$lt": now}}, {"$set": {"locked_until": now + timedelta(minutes=minutes)}},
            upsert=True, return_document=ReturnDocument.AFTER)
        return doc is not None
    except DuplicateKeyError:
        return False


async def _release_lock(db, lock_id: str = LOCK_ID) -> None:
    await db.job_locks.update_one({"_id": lock_id}, {"$set": {"locked_until": utcnow()}})


async def _find_event(db, item: RawItem) -> tuple[dict | None, float]:
    window = {"$gte": item.published_at - GROUP_WINDOW, "$lte": item.published_at + GROUP_WINDOW}
    best, score = None, 0.0
    is_update = bool(UPDATE.search(item.headline))
    nums = set(NUMBER.findall(item.headline))
    async for ev in db.news_events.find({"last_published_at": window}, {"headline": 1, "headlines": 1, "publishers": 1, "article_count": 1, "quality": 1, "ai": 1}).limit(500):
        # Same-publisher items are separate releases unless explicitly an update; differing numbers/dates mean different events.
        if item.publisher in ev.get("publishers", []) and not is_update:
            continue
        candidates = [h for h in ev.get("headlines", [ev["headline"]]) if not (nums and set(NUMBER.findall(h)) and set(NUMBER.findall(h)) != nums)]
        if not candidates:
            continue
        s = max(similarity(item.headline, h) for h in candidates)
        if s > score:
            best, score = ev, s
    return (best, score) if score >= SIMILARITY_THRESHOLD else (None, score)


async def store_item(db, item: RawItem, counters: dict) -> None:
    now = utcnow()
    norm = normalize_url(item.url)
    headline, description = clean_text(item.headline, 400), clean_text(item.description)
    chash = content_hash(headline, description)
    if await db.news_articles.find_one({"$or": [{"normalized_url": norm}, {"provider_id": item.provider_id, "provider_article_id": item.provider_article_id}]} if item.provider_article_id else {"normalized_url": norm}, {"_id": 1}):
        counters["skipped_existing"] += 1
        return

    duplicate_of = await db.news_articles.find_one(
        {"content_hash": chash, "published_at": {"$gte": item.published_at - GROUP_WINDOW, "$lte": item.published_at + GROUP_WINDOW}},
        {"_id": 1, "event_id": 1})
    event, _ = (await db.news_events.find_one({"_id": duplicate_of["event_id"]}), 1.0) if duplicate_of else await _find_event(db, item)
    if duplicate_of:
        relation = "duplicate"
    elif event is None:
        relation = "original"
    else:
        relation = "update" if UPDATE.search(headline) else "independent_report"
    corroborating = 0
    if event and relation != "duplicate":
        corroborating = len(set(event.get("publishers", [])) - {item.publisher})

    cls = classify(headline=headline, description=description, source_type=item.source_type, published_at=item.published_at,
                   collected_at=now, relation=relation, corroborating_sources=corroborating)
    article = {
        "provider_id": item.provider_id, "provider_article_id": item.provider_article_id, "feed_id": item.feed_id,
        "url": item.url, "normalized_url": norm, "headline": headline, "description": description, "publisher": item.publisher,
        "author": item.author, "published_at": item.published_at, "collected_at": now, "language": item.language,
        "region": item.region, "source_type": item.source_type, "asset_classes": item.asset_classes, "tickers": item.tickers,
        "sectors": [], "industries": [], "content_hash": chash, "relation": relation,
        "duplicate_of": duplicate_of["_id"] if duplicate_of else None, "read": False, "bookmarked": False,
        "quality_override": None, **cls,
    }
    if event is None:
        event_doc = {
            "headline": headline, "headlines": [headline], "first_published_at": item.published_at, "last_published_at": item.published_at,
            "created_at": now, "updated_at": now, "article_count": 0, "publishers": [], "source_types": [], "regions": [], "tickers": [],
            "asset_classes": [], "category": cls["category"], "quality": cls["quality"], "quality_reasons": cls["quality_reasons"],
            "ai": {"status": "not_analyzed"},
        }
        event = {"_id": (await db.news_events.insert_one(event_doc)).inserted_id, **event_doc}
        counters["events_created"] += 1
    article["event_id"] = event["_id"]
    ev_ai = event.get("ai") or {}
    article.update(ai_status=ev_ai.get("status", "not_analyzed"), quality_ai=ev_ai.get("quality"), ai_materiality=ev_ai.get("materiality"))
    try:
        await db.news_articles.insert_one(article)
    except DuplicateKeyError:
        counters["skipped_existing"] += 1
        return
    counters["inserted"] += 1
    counters["duplicates"] += relation == "duplicate"
    best = min([event.get("quality", "unclassified"), cls["quality"]], key=QUALITY_ORDER.index) if relation != "duplicate" else event.get("quality")
    await db.news_events.update_one({"_id": event["_id"]}, {
        "$inc": {"article_count": 1}, "$set": {"updated_at": now, "quality": best,
                                                **({"ai.outdated": True} if relation != "duplicate" and ev_ai.get("analysis_id") else {}),
                                                **({"quality_reasons": cls["quality_reasons"]} if best == cls["quality"] and relation != "duplicate" else {})},
        "$max": {"last_published_at": item.published_at}, "$min": {"first_published_at": item.published_at},
        "$addToSet": {"publishers": item.publisher, "source_types": item.source_type, "regions": item.region,
                      "tickers": {"$each": item.tickers}, "asset_classes": {"$each": item.asset_classes}, "headlines": headline},
    })


async def collect_news(db, trigger: str) -> dict:
    if not await _acquire_lock(db):
        return {"status": "skipped", "reason": "A collection is already running"}
    run = {"trigger": trigger, "started_at": utcnow(), "status": "running", "providers": [], "errors": []}
    run_id = (await db.ingestion_runs.insert_one(run)).inserted_id
    status = "failed"
    counters = {"fetched": 0, "inserted": 0, "skipped_existing": 0, "duplicates": 0, "events_created": 0}
    try:
        allowed, reason = await check_allowance(db, "official_rss")
        if allowed:
            run["providers"].append("official_rss")
            adapter = RssAdapter(db)
            for feed in OFFICIAL_FEEDS:
                state = await db.ingestion_state.find_one({"_id": feed.id}) or {}
                try:
                    items, cache, code = await adapter.fetch(feed, state.get("cache_headers", {}))
                    counters["fetched"] += len(items)
                    for item in items:
                        await store_item(db, item, counters)
                    await db.ingestion_state.update_one({"_id": feed.id}, {"$set": {"cache_headers": cache, "last_status": code, "last_success_at": utcnow()}}, upsert=True)
                except ProviderSuspended as exc:
                    run["errors"].append(f"{feed.publisher}: {exc}")
                    break
                except Exception as exc:  # provider/network/parse failure: record and continue with other feeds
                    run["errors"].append(f"{feed.publisher}: {type(exc).__name__}")
                    await db.ingestion_state.update_one({"_id": feed.id}, {"$set": {"last_status": "error", "last_error_at": utcnow()}}, upsert=True)
        else:
            run["errors"].append(f"Official releases: {reason}")

        allowed, reason = await check_allowance(db, "finnhub")
        if allowed and env_configured("FINNHUB_API_KEY"):
            run["providers"].append("finnhub")
            state = await db.ingestion_state.find_one({"_id": "finnhub_general"}) or {}
            try:
                items = await FinnhubNewsAdapter(db).fetch(state.get("min_id", 0))
                counters["fetched"] += len(items)
                for item in items:
                    await store_item(db, item, counters)
                max_id = max([int(i.provider_article_id) for i in items], default=state.get("min_id", 0))
                await db.ingestion_state.update_one({"_id": "finnhub_general"}, {"$set": {"min_id": max_id, "last_success_at": utcnow()}}, upsert=True)
            except Exception as exc:
                run["errors"].append(f"Finnhub: {type(exc).__name__}")
        elif allowed:
            run["errors"].append("Finnhub: API key not configured")

        status = "success" if run["providers"] and not run["errors"] else ("partial" if counters["fetched"] else "failed")
        if not run["providers"]:
            status = "not_configured"
    finally:
        await _release_lock(db)
    result = {"status": status, "finished_at": utcnow(), "counts": counters, "providers": run["providers"], "errors": run["errors"]}
    await db.ingestion_runs.update_one({"_id": run_id}, {"$set": result})
    return {"run_id": str(run_id), **result}
