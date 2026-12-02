"""Evidence-grounded AI analysis of unique news events (manual trigger only)."""
import hashlib
import re
from datetime import timedelta

from bson import ObjectId

from marketiq.ai.config import get_ai_settings
from marketiq.ai.engine import AIEngine, AIOutputInvalid, AIUnavailable, cache_key
from marketiq.ai.schemas import EventAnalysisOut
from marketiq.core.models import as_utc, utcnow
from marketiq.news.classify import QUALITY_ORDER

PROMPT_VERSION = "event-v1"
MAX_SOURCES = 8
PRIORITY_CATEGORIES = ("earnings", "guidance", "monetary_policy", "economic_release", "regulatory", "merger_acquisition", "industry")

SYSTEM = """You are a senior financial research analyst producing evidence-grounded analysis for a private research tool.
Input: one news event made of stored source items (S1, S2, ...). Each item has ONLY a headline and a short publisher description; full articles were NOT reviewed.
Rules:
- Use only the supplied sources. Never invent figures, consensus estimates, company or supplier relationships, citations, market reactions, historical observations or forecasts.
- confirmed_facts: only statements directly supported by a source; cite source ids (S1...). Classify each as reported_fact, publisher_claim, management_statement, official_announcement or official_forecast.
- Implications are interpretations: basis "ai_interpretation" when reasoned from the facts, "hypothetical" when conditional. Use direction "uncertain" when unclear.
- Tickers: only if given in the source metadata (provider_metadata) or stated in the source text (stated_in_source); otherwise empty string with not_identified.
- Sectors: GICS sector names only (Energy, Materials, Industrials, Consumer Discretionary, Consumer Staples, Health Care, Financials, Information Technology, Communication Services, Utilities, Real Estate).
- materiality_score 0-100 is an analytical heuristic of financial relevance, not a probability or measured market impact. Negative or positive tone is not materiality; headline volume or recency alone is not importance.
- ai_quality: material (significant, credible, new), emerging (potentially significant, early or unconfirmed), contextual (background, routine), noise (speculation, opinion, redundancy, low relevance), unclassified.
- industry_links only where the sources give evidence; otherwise an empty list.
- evidence_limitations must state that only headlines/descriptions were available and any other gaps.
- If the sources are too thin to analyse, set insufficient_evidence true, keep other fields minimal and empty lists.
- No trading signals, recommendations or price predictions. Be concise and professional (summary <= 60 words, list items <= 25 words, at most 5 items per list)."""


def content_version(articles: list[dict]) -> str:
    return hashlib.sha256("|".join(sorted(f"{a['_id']}:{a['content_hash']}" for a in articles)).encode()).hexdigest()[:16]


async def event_sources(db, event_id: ObjectId) -> list[dict]:
    return await db.news_articles.find({"event_id": event_id, "relation": {"$ne": "duplicate"}}).sort("published_at", 1).to_list(MAX_SOURCES)


def build_input(event: dict, articles: list[dict]) -> tuple[str, dict]:
    idmap, lines = {}, [f"Rule-based screening: quality={event.get('quality')}, category={event.get('category')}"]
    for i, a in enumerate(articles, 1):
        sid = f"S{i}"
        idmap[sid] = str(a["_id"])
        lines.append(f"[{sid}] publisher={a['publisher']} | source_type={a['source_type']} | published={as_utc(a['published_at']).isoformat()} "
                     f"| region={a['region']} | tickers_metadata={','.join(a.get('tickers') or []) or 'none'} | content_type={a.get('content_type')}\n"
                     f"headline: {a['headline']}\ndescription: {(a.get('description') or '(none)')[:600]}")
    return "\n\n".join(lines), idmap


def verify(out: dict, articles: list[dict], idmap: dict) -> dict:
    """Server-side integrity checks: real source ids only, verifiable tickers only, bounded score."""
    valid = set(idmap)
    text = " ".join(f"{a['headline']} {a.get('description') or ''}" for a in articles).upper()
    meta = {t.upper() for a in articles for t in a.get("tickers") or []}
    for c in out["companies"]:
        t = c["ticker"].strip().upper()
        if t and (t in meta):
            c["ticker"], c["ticker_basis"] = t, "provider_metadata"
        elif t and re.search(rf"(?<![A-Z0-9]){re.escape(t)}(?![A-Z0-9])", text):
            c["ticker"], c["ticker_basis"] = t, "stated_in_source"
        else:
            c["ticker"], c["ticker_basis"] = "", "not_identified"
    out["confirmed_facts"] = [f for f in out["confirmed_facts"] if (f.__setitem__("source_ids", [s for s in f["source_ids"] if s in valid]) or f["source_ids"])]
    for link in out["industry_links"]:
        link["evidence_source_ids"] = [s for s in link["evidence_source_ids"] if s in valid]
    out["industry_links"] = [x for x in out["industry_links"] if x["evidence_source_ids"]]
    out["supporting_source_ids"] = [s for s in out["supporting_source_ids"] if s in valid] or sorted(valid)
    out["source_refs"] = {sid: idmap[sid] for sid in sorted(valid)}
    out["materiality_score"] = max(0, min(100, int(out["materiality_score"])))
    return out


async def _set(db, event_id: ObjectId, ai: dict, article_fields: dict) -> None:
    await db.news_events.update_one({"_id": event_id}, {"$set": {f"ai.{k}": v for k, v in ai.items()}})
    await db.news_articles.update_many({"event_id": event_id}, {"$set": article_fields})


async def analyze_event(db, engine: AIEngine, event_id: ObjectId, force: bool = False) -> str:
    event = await db.news_events.find_one({"_id": event_id})
    if not event:
        return "not_found"
    ai = event.get("ai") or {}
    articles = await event_sources(db, event_id)
    cv = content_version(articles)
    if not force and ai.get("status") in ("analyzed", "insufficient_evidence") and ai.get("content_version") == cv:
        return "cached"
    s = await get_ai_settings(db)
    payload = {"event": str(event_id), "cv": cv, **({"rerun": utcnow().isoformat()} if force else {})}
    key = cache_key("event_analysis", s["model"], PROMPT_VERSION, payload)
    previous = ai.get("status") if ai.get("analysis_id") else "not_analyzed"
    await _set(db, event_id, {"status": "pending", "pending_since": utcnow(), "error": None}, {"ai_status": "pending"})
    user, idmap = build_input(event, articles)
    try:
        doc = await engine.run(task="event_analysis", key=key, system=SYSTEM, user=user, output_model=EventAnalysisOut,
                               max_tokens_field="event_max_output_tokens",
                               meta={"event_id": event_id, "prompt_version": PROMPT_VERSION, "content_version": cv})
    except (AIUnavailable, AIOutputInvalid) as exc:
        status = previous if previous in ("analyzed", "insufficient_evidence") else "failed"
        await _set(db, event_id, {"status": status, "error": str(exc)[:300], "error_at": utcnow()}, {"ai_status": status})
        return "failed"
    out = verify(doc["output"], articles, idmap)
    status = "insufficient_evidence" if out["insufficient_evidence"] else "analyzed"
    await db.ai_analyses.update_one({"_id": doc["_id"]}, {"$set": {"verified_output": out}})
    await _set(db, event_id, {
        "status": status, "analysis_id": doc["_id"], "analyzed_at": doc["created_at"], "model": doc["model"],
        "prompt_version": PROMPT_VERSION, "content_version": cv, "outdated": False, "error": None,
        "materiality": out["materiality_score"], "quality": None if out["insufficient_evidence"] else out["ai_quality"],
        "summary": out["summary"], "regions": out["regions"], "sectors": out["sectors"], "industries": out["industries"],
        "asset_classes": out["asset_classes"], "companies": [c["name"] for c in out["companies"]],
    }, {"ai_status": status, "quality_ai": None if out["insufficient_evidence"] else out["ai_quality"],
        "ai_materiality": out["materiality_score"]})
    return status


async def run_batch(db, event_ids: list[ObjectId], force: bool, engine: AIEngine | None = None) -> dict:
    engine = engine or AIEngine(db)
    results = {}
    for eid in event_ids:
        results[str(eid)] = await analyze_event(db, engine, eid, force)
    return results


async def candidates(db, limit: int = 5) -> list[dict]:
    since = utcnow() - timedelta(days=7)
    evs = await db.news_events.find({"last_published_at": {"$gte": since}, "$or": [
        {"ai.status": {"$in": ["not_analyzed", "failed", None]}}, {"ai.outdated": True}]}).limit(500).to_list(500)
    def rank(e):
        cat = e.get("category")
        return (QUALITY_ORDER.index(e.get("quality", "unclassified")), PRIORITY_CATEGORIES.index(cat) if cat in PRIORITY_CATEGORIES else 99,
                -as_utc(e["last_published_at"]).timestamp())
    return sorted(evs, key=rank)[:limit]
