"""Market Themes: AI-synthesised narratives over already analysed events, with deterministic coverage and evolution."""
import hashlib
from datetime import timedelta

from marketiq.ai.config import get_ai_settings
from marketiq.ai.engine import AIEngine, cache_key
from marketiq.ai.schemas import ThemesOut
from marketiq.core.models import as_utc, utcnow

PROMPT_VERSION = "themes-v1"
PERIODS = {"day": 1, "week": 7, "month": 30, "year": 365}
FILTER_FIELDS = {"region": "ai.regions", "sector": "ai.sectors", "industry": "ai.industries", "asset_class": "ai.asset_classes"}
MAX_EVENTS = 40
FULL_COVERAGE = 0.9

SYSTEM = """You synthesise market themes and narratives for a private financial research tool.
Input: previously analysed news events (E1, E2, ...) with AI summaries and metadata. Only these events are evidence.
Rules:
- Group events into at most 6 coherent, financially meaningful themes; a theme needs at least 2 supporting events unless one event is clearly material on its own.
- supporting_event_ids must use only the given ids. Never invent events, figures, relationships, market reactions or historical observations.
- Describe why each theme matters financially and through which mechanisms; mark uncertainty honestly; include counterarguments.
- Do not judge momentum or history (computed separately). Do not equate headline volume or sentiment with importance.
- No trading signals, recommendations or price predictions. Concise: description <= 50 words, list items <= 20 words, at most 5 items per list.
- If evidence is too thin, set insufficient_evidence true and return few or no themes."""


def window(period: str):
    now = utcnow()
    return now - timedelta(days=PERIODS[period]), now


async def coverage(db, period: str) -> dict:
    start, now = window(period)
    first = await db.ingestion_runs.find_one({"status": {"$in": ["success", "partial"]}}, sort=[("started_at", 1)])
    first_at = as_utc(first["started_at"]) if first else None
    cov_start = max(start, first_at) if first_at else now
    total = (now - start).total_seconds()
    return {"period": period, "period_start": start.isoformat(), "period_end": now.isoformat(),
            "collection_started_at": first_at.isoformat() if first_at else None, "covered_from": cov_start.isoformat(),
            "coverage_pct": round(max(0.0, (now - cov_start).total_seconds()) / total * 100, 1),
            "events_in_period": await db.news_events.count_documents({"last_published_at": {"$gte": start}}),
            "analyzed_in_period": await db.news_events.count_documents({"last_published_at": {"$gte": start}, "ai.status": "analyzed"})}


def _match(period: str, filters: dict) -> dict:
    start, _ = window(period)
    m = {"ai.status": "analyzed", "last_published_at": {"$gte": start}}
    m.update({FILTER_FIELDS[k]: v for k, v in filters.items() if v})
    return m


async def theme_events(db, period: str, filters: dict) -> list[dict]:
    return await db.news_events.find(_match(period, filters)).sort([("ai.materiality", -1), ("last_published_at", -1)]).to_list(MAX_EVENTS)


def data_version(events: list[dict]) -> str:
    return hashlib.sha256("|".join(sorted(f"{e['_id']}:{e['ai'].get('analysis_id')}" for e in events)).encode()).hexdigest()[:16]


def evolution(dates: list, period: str, cov: dict) -> tuple[str, str]:
    """Deterministic, from unique supporting-event dates within a fully covered period only."""
    if cov["coverage_pct"] < FULL_COVERAGE * 100:
        return "insufficient_history", f"Archive covers {cov['coverage_pct']}% of this {period}; evolution needs ≥{int(FULL_COVERAGE * 100)}%."
    if len(dates) < 2:
        return "insufficient_history", "Fewer than 2 supporting events."
    start, _ = window(period)
    mid = start + timedelta(days=PERIODS[period] / 2)
    early, late = sum(d < mid for d in dates), sum(d >= mid for d in dates)
    basis = f"{early} supporting event(s) in the first half of the period, {late} in the second half."
    if period == "year" and len({(d.year, (d.month - 1) // 3) for d in dates}) >= 3:
        return "structural", basis + " Present across ≥3 quarters."
    if early == 0:
        return "emerging", basis
    if late == 0:
        return "fading", basis
    if late >= 2 * early and late >= 3:
        return "accelerating", basis
    return "established", basis


async def _sources(db, event_ids: list) -> list[dict]:
    arts = await db.news_articles.find({"event_id": {"$in": event_ids}, "relation": {"$ne": "duplicate"}},
                                       {"headline": 1, "publisher": 1, "url": 1, "published_at": 1, "event_id": 1}).sort("published_at", -1).to_list(12)
    return [{"id": str(a["_id"]), "event_id": str(a["event_id"]), "headline": a["headline"], "publisher": a["publisher"],
             "url": a["url"], "published_at": as_utc(a["published_at"]).isoformat()} for a in arts]


def build_input(events: list[dict]) -> tuple[str, dict]:
    idmap, lines = {}, []
    for i, e in enumerate(events, 1):
        eid = f"E{i}"
        idmap[eid] = e
        a = e["ai"]
        lines.append(f"[{eid}] date={as_utc(e['last_published_at']).date()} materiality={a.get('materiality')} quality={a.get('quality')} "
                     f"category={e.get('category')} sectors={','.join(a.get('sectors') or [])} regions={','.join(a.get('regions') or [])} "
                     f"companies={','.join(a.get('companies') or [])}\nheadline: {e['headline']}\nsummary: {a.get('summary')}")
    return "\n\n".join(lines), idmap


async def generate(db, period: str, filters: dict, engine: AIEngine | None = None) -> dict:
    events = await theme_events(db, period, filters)
    cov = await coverage(db, period)
    dv = data_version(events)
    s = await get_ai_settings(db)
    key = cache_key("market_themes", s["model"], PROMPT_VERSION, {"period": period, "filters": filters, "dv": dv})
    run = {"period": period, "filters": filters, "data_version": dv, "events_considered": len(events), "coverage": cov,
           "generated_at": utcnow(), "model": s["model"], "prompt_version": PROMPT_VERSION, "cache_key": key}
    if len(events) < 2:
        run.update(status="insufficient_evidence", themes=[], limitations="Fewer than 2 analysed events match this period and filters. No AI request was made.")
    else:
        user, idmap = build_input(events)
        doc = await (engine or AIEngine(db)).run(task="market_themes", key=key, system=SYSTEM, user=user, output_model=ThemesOut,
                                                 max_tokens_field="theme_max_output_tokens", meta={"prompt_version": PROMPT_VERSION, "period": period})
        out = doc["output"]
        themes = []
        for t in out["themes"]:
            sup = list({eid: idmap[eid] for eid in t["supporting_event_ids"] if eid in idmap}.values())
            if not sup:
                continue
            dates = [as_utc(e["last_published_at"]) for e in sup]
            avg_mat = sum(e["ai"].get("materiality") or 0 for e in sup) / len(sup)
            relevance = round(0.7 * avg_mat + 0.3 * min(100, 20 * len(sup)))
            status, basis = evolution(dates, period, cov)
            themes.append({**{k: v for k, v in t.items() if k != "supporting_event_ids"},
                           "supporting_events": [{"id": str(e["_id"]), "headline": e["headline"], "materiality": e["ai"].get("materiality")} for e in sup],
                           "unique_events": len(sup), "first_observed": min(as_utc(e["first_published_at"]) for e in sup).isoformat(),
                           "last_observed": max(dates).isoformat(), "sources": await _sources(db, [e["_id"] for e in sup]),
                           "relevance_score": relevance,
                           "relevance_basis": f"0.7 × average event materiality ({avg_mat:.0f}) + 0.3 × breadth (20 per unique event, max 100)",
                           "evolution": status, "evolution_basis": basis})
        themes.sort(key=lambda x: -x["relevance_score"])
        run.update(status="insufficient_evidence" if out["insufficient_evidence"] and not themes else "generated", themes=themes,
                   limitations=out["limitations"], analysis_id=doc["_id"], estimated_cost_usd=doc.get("estimated_cost_usd"))
    await db.theme_runs.insert_one(dict(run))
    return run

