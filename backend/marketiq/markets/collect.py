"""Incremental, quota-aware collection for market and macro data. Never called from page loads."""
import logging
from datetime import date, datetime, timedelta, timezone

from pymongo import UpdateOne

from marketiq.core.config import env_configured
from marketiq.core.models import utcnow
from marketiq.markets.adapters import (
    AlphaVantageAdapter,
    EodhdAdapter,
    FinnhubQuoteAdapter,
    FredAdapter,
    ImfAdapter,
    redact,
)
from marketiq.markets.catalog import IMF_COUNTRIES, IMF_INDICATORS, INSTRUMENTS, MACRO
from marketiq.markets.hours import all_markets
from marketiq.news.ingest import _acquire_lock, _release_lock
from marketiq.providers.base import ProviderSuspended
from marketiq.usage.service import _sum, check_allowance, day_start

log = logging.getLogger(__name__)
LOCK = "markets_collection"
NEVER = datetime(2000, 1, 1)
JOB_INTERVAL_H = {"company_news": 3, "quotes": 0.5, "history": 20, "macro": 12, "calendar": 20, "forecasts": 168}
KEYS = {"fred": "FRED_API_KEY", "eodhd": "EODHD_API_KEY", "alpha_vantage": "ALPHA_VANTAGE_API_KEY", "finnhub": "FINNHUB_API_KEY", "imf": None}
INSTRUMENT_SERIES = {i["history"][1] for i in INSTRUMENTS if i["history"] and i["history"][0] == "fred"}


async def _ready(db, provider: str) -> tuple[bool, str]:
    if KEYS[provider] and not env_configured(KEYS[provider]):
        return False, "API key not configured"
    return await check_allowance(db, provider)


async def _state(db, key: str, provider: str, ok: bool, error: str | None = None, last_date: str | None = None, unavailable: bool = False):
    now = utcnow()
    s = {"provider": provider, "last_attempt": now, "unavailable": unavailable}
    if ok:
        s.update(last_success=now, last_error=None, error_count=0)
        if last_date:
            s["last_date"] = last_date
        await db.collection_state.update_one({"_id": key}, {"$set": s}, upsert=True)
    else:
        await db.collection_state.update_one({"_id": key}, {"$set": {**s, "last_error": error}, "$inc": {"error_count": 1}}, upsert=True)


async def _store_prices(db, inst: dict, rows: list[dict], provider: str) -> int:
    if not rows:
        return 0
    now = utcnow()
    ops = [UpdateOne({"instrument_id": inst["id"], "date": r["date"]},
                     {"$set": {"value": r["value"], "adj_close": r.get("adj_close"), "provider": provider, "provider_code": inst["history"][1], "retrieved_at": now}},
                     upsert=True) for r in rows]
    res = await db.price_history.bulk_write(ops, ordered=False)
    return res.upserted_count


async def _last_date(db, coll: str, field: str, key: str) -> str | None:
    doc = await db[coll].find_one({field: key}, sort=[("date", -1)], projection={"date": 1})
    return doc["date"] if doc else None


async def _history_one(db, inst: dict, adapter, provider: str, default_days: int, lookback: int) -> dict:
    key = f"inst:{inst['id']}"
    last = await _last_date(db, "price_history", "instrument_id", inst["id"])
    start = (date.fromisoformat(last) - timedelta(days=lookback)).isoformat() if last else (date.today() - timedelta(days=default_days)).isoformat()
    try:
        if provider == "fred":
            rows = await adapter.observations(inst["history"][1], start)
            warning = None
        elif provider == "eodhd":
            rows, warning = await adapter.eod(inst["history"][1], start)
        else:
            rows, warning = await adapter.daily(inst["history"][1]), None
    except ProviderSuspended as exc:
        return {"skipped": str(exc)}
    except Exception as exc:  # provider failure: keep previously stored data
        msg = redact(str(exc))
        await _state(db, key, provider, False, msg, unavailable=any(c in msg for c in ("404", "403")))
        return {"error": msg}
    new = await _store_prices(db, inst, rows, provider)
    await _state(db, key, provider, True, last_date=rows[-1]["date"] if rows else last)
    if warning:
        await db.collection_state.update_one({"_id": key}, {"$set": {"provider_warning": warning}})
    return {"new": new, "rows": len(rows)}


async def collect_history(db) -> dict:
    out = {}
    if (await _ready(db, "fred"))[0]:
        fred = FredAdapter(db)
        for inst in [i for i in INSTRUMENTS if i["history"][0] == "fred"]:
            out[inst["id"]] = await _history_one(db, inst, fred, "fred", 6 * 365 + 10, 10)
    for provider, adapter, days, lookback in (("eodhd", EodhdAdapter(db), 366, 5), ("alpha_vantage", AlphaVantageAdapter(db), 150, 5)):
        ok, reason = await _ready(db, provider)
        if not ok:
            out[provider] = {"skipped": reason}
            continue
        cfg = await db.provider_configs.find_one({"provider_id": provider}) or {}
        remaining = int(cfg.get("daily_request_limit", 0) - await _sum(db, {"provider_id": provider, "occurred_at": {"$gte": day_start(utcnow())}}, "units"))
        cands = []
        for inst in [i for i in INSTRUMENTS if i["history"][0] == provider]:
            st = await db.collection_state.find_one({"_id": f"inst:{inst['id']}"}) or {}
            if st.get("last_success") and (utcnow() - st["last_success"].replace(tzinfo=utcnow().tzinfo)).total_seconds() < 20 * 3600:
                continue
            if st.get("unavailable") and st.get("error_count", 0) >= 2 and st.get("last_attempt") and (utcnow() - st["last_attempt"].replace(tzinfo=utcnow().tzinfo)).days < 7:
                continue  # verified unavailable on this plan — retry weekly only
            cands.append((st.get("last_success") is not None, st.get("last_success") or NEVER, inst["priority"], inst))
        cands.sort(key=lambda c: (c[0], c[1], c[2]))  # never-collected first, then oldest success, then priority
        for *_, inst in cands[:max(remaining, 0)]:
            out[inst["id"]] = await _history_one(db, inst, adapter, provider, days, lookback)
        if len(cands) > remaining:
            out[f"{provider}_deferred"] = len(cands) - max(remaining, 0)
    return out


async def collect_quotes(db, force: bool = False) -> dict:
    nyse = next(m for m in all_markets(utcnow())["markets"] if m["mic"] == "XNYS")
    if nyse["status"] != "open" and not force:
        return {"note": "NYSE closed (scheduled) — quotes not requested"}
    ok, reason = await _ready(db, "finnhub")
    if not ok:
        return {"skipped": reason}
    fh, out = FinnhubQuoteAdapter(db), {}
    for inst in [i for i in INSTRUMENTS if i.get("quote")]:
        try:
            q = await fh.quote(inst["quote"][1])
        except ProviderSuspended as exc:
            return {**out, "skipped": str(exc)}
        except Exception as exc:
            await _state(db, f"quote:{inst['id']}", "finnhub", False, redact(str(exc)))
            out[inst["id"]] = "error"
            continue
        await db.quotes.update_one({"_id": inst["id"]}, {"$set": {**q, "provider": "finnhub", "symbol": inst["quote"][1], "retrieved_at": utcnow()}}, upsert=True)
        await _state(db, f"quote:{inst['id']}", "finnhub", True)
        out[inst["id"]] = "ok"
    return out


async def collect_macro(db) -> dict:
    ok, reason = await _ready(db, "fred")
    if not ok:
        return {"skipped": reason}
    fred, out, now = FredAdapter(db), {}, utcnow()
    for s in MACRO:
        sid = s["id"]
        meta = await db.econ_series.find_one({"_id": sid})
        try:
            if not meta or (now - meta["meta_retrieved_at"].replace(tzinfo=now.tzinfo)).days >= 7:
                m = await fred.series_meta(sid)
                await db.econ_series.update_one({"_id": sid}, {"$set": {**m, "meta_retrieved_at": now}}, upsert=True)
            if sid in INSTRUMENT_SERIES:
                out[sid] = "shared with market instrument"
                continue
            last = await _last_date(db, "econ_observations", "series_id", sid)
            start = (date.fromisoformat(last) - timedelta(days=400)).isoformat() if last else "1990-01-01"
            rows = await fred.observations(sid, start)
        except ProviderSuspended as exc:
            return {**out, "skipped": str(exc)}
        except Exception as exc:
            await _state(db, f"series:{sid}", "fred", False, redact(str(exc)))
            out[sid] = "error"
            continue
        new = revised = 0
        existing = {d["date"]: d for d in await db.econ_observations.find({"series_id": sid, "date": {"$gte": start}}, {"date": 1, "value": 1, "realtime_start": 1}).to_list(50000)}
        ops = []
        for r in rows:
            prev = existing.get(r["date"])
            if prev and prev["value"] == r["value"]:
                continue
            upd = {"$set": {"value": r["value"], "realtime_start": r["realtime_start"], "retrieved_at": now}}
            if prev:  # keep the superseded value we had observed (we do not reconstruct earlier vintages)
                upd["$push"] = {"revisions": {"value": prev["value"], "realtime_start": prev.get("realtime_start"), "superseded_at": now}}
                revised += 1
            else:
                new += 1
            ops.append(UpdateOne({"series_id": sid, "date": r["date"]}, upd, upsert=True))
        if ops:
            await db.econ_observations.bulk_write(ops, ordered=False)
        await _state(db, f"series:{sid}", "fred", True, last_date=rows[-1]["date"] if rows else last)
        out[sid] = {"new": new, "revised": revised}
    return out


async def collect_calendar(db) -> dict:
    ok, reason = await _ready(db, "fred")
    if not ok:
        return {"skipped": reason}
    releases = {m["release_id"] for m in await db.econ_series.find({"release_id": {"$ne": None}}, {"release_id": 1}).to_list(500)}
    today = date.today()
    try:
        rows = await FredAdapter(db).release_dates((today - timedelta(days=14)).isoformat(), (today + timedelta(days=60)).isoformat())
    except ProviderSuspended as exc:
        return {"skipped": str(exc)}
    except Exception as exc:
        await _state(db, "calendar:fred", "fred", False, redact(str(exc)))
        return {"error": redact(str(exc))}
    n = 0
    for r in rows:
        if r["release_id"] not in releases:
            continue
        await db.econ_calendar.update_one({"release_id": r["release_id"], "date": r["date"]},
                                          {"$set": {**r, "provider": "fred", "retrieved_at": utcnow()}}, upsert=True)
        n += 1
    await _state(db, "calendar:fred", "fred", True)
    return {"events": n}


async def collect_forecasts(db) -> dict:
    ok, reason = await _ready(db, "imf")
    if not ok:
        return {"skipped": reason}
    imf, now, out = ImfAdapter(db), utcnow(), {}
    for code in IMF_INDICATORS:
        try:
            data = await imf.indicator(code)
        except ProviderSuspended as exc:
            return {**out, "skipped": str(exc)}
        except Exception as exc:
            await _state(db, f"forecast:{code}", "imf", False, redact(str(exc)))
            out[code] = "error"
            continue
        changed = 0
        for iso in IMF_COUNTRIES:
            for year, value in (data.get(iso) or {}).items():
                if year < 2015 or year > today_year() + 6:
                    continue
                key = {"institution": "IMF", "indicator": code, "country": iso, "year": year}
                prev = await db.econ_forecasts.find_one(key)
                if prev and prev["value"] == value:
                    await db.econ_forecasts.update_one(key, {"$set": {"last_seen": now}})
                    continue
                upd = {"$set": {"value": value, "last_seen": now, "vintage": now.date().isoformat()}, "$setOnInsert": {"first_seen": now}}
                if prev:
                    upd["$push"] = {"history": {"value": prev["value"], "vintage": prev.get("vintage")}}
                await db.econ_forecasts.update_one(key, upd, upsert=True)
                changed += 1
        await _state(db, f"forecast:{code}", "imf", True)
        out[code] = {"changed": changed}
    return out


def today_year() -> int:
    return date.today().year


async def collect_company_news(db) -> dict:
    from marketiq.news.adapters import RawItem
    from marketiq.news.ingest import store_item
    from marketiq.research.sources import FinnhubResearch
    ok, reason = await _ready(db, "finnhub")
    if not ok:
        return {"skipped": reason}
    order = {"high": 0, "normal": 1, "low": 2}
    seen, symbols = set(), []
    for wl in sorted(await db.watchlists.find({"deleted_at": None}).to_list(100), key=lambda w: order.get(w.get("priority"), 1)):
        for it in wl["items"]:
            if it["instrument_id"].startswith("eq:") and it["instrument_id"] not in seen:
                seen.add(it["instrument_id"])
                symbols.append(it["instrument_id"][3:].split(".")[0].upper())
    fh, counters = FinnhubResearch(db), {"fetched": 0, "inserted": 0, "skipped_existing": 0, "duplicates": 0, "events_created": 0}
    for sym in symbols[:25]:
        try:
            data = await fh.company_news(sym)
        except Exception as exc:
            await _state(db, f"company_news:{sym}", "finnhub", False, redact(str(exc)))
            continue
        for d in data:
            if not (d.get("url") and d.get("headline") and d.get("datetime")):
                continue
            related = [t for t in (d.get("related") or "").split(",") if t]
            item = RawItem("finnhub", str(d["id"]), d["url"], d["headline"], d.get("summary", ""), d.get("source") or "Unknown", None,
                           datetime.fromtimestamp(d["datetime"], tz=timezone.utc), "en", "Unknown", "news_publisher", [], related or [sym], "finnhub_company")
            counters["fetched"] += 1
            await store_item(db, item, counters)
        await _state(db, f"company_news:{sym}", "finnhub", True)
    return {"symbols": len(symbols[:25]), **{k: v for k, v in counters.items()}}


JOB_FUNCS = {"quotes": collect_quotes, "history": collect_history, "macro": collect_macro, "calendar": collect_calendar, "forecasts": collect_forecasts, "company_news": collect_company_news}


async def run_jobs(db, jobs: list[str] | None = None, force: bool = False, trigger: str = "scheduled") -> dict:
    if not await _acquire_lock(db, LOCK, minutes=15):
        return {"status": "skipped", "reason": "A market-data collection is already running"}
    results = {}
    try:
        for job in jobs or list(JOB_FUNCS):
            st = await db.collection_state.find_one({"_id": f"job:{job}"}) or {}
            last = st.get("last_success")
            if not force and last and (utcnow() - last.replace(tzinfo=utcnow().tzinfo)).total_seconds() < JOB_INTERVAL_H[job] * 3600:
                results[job] = "not due"
                continue
            try:
                res = await (JOB_FUNCS[job](db, force) if job == "quotes" else JOB_FUNCS[job](db))
                failed = isinstance(res, dict) and ("error" in res or "skipped" in res)
                await _state(db, f"job:{job}", "multiple", not failed, None if not failed else str(res.get("error") or res.get("skipped")))
                results[job] = res
            except Exception as exc:
                log.exception("market job %s failed", job)
                await _state(db, f"job:{job}", "multiple", False, redact(str(exc)))
                results[job] = {"error": redact(str(exc))}
        await db.market_runs.insert_one({"trigger": trigger, "jobs": list(results), "finished_at": utcnow(),
                                         "summary": {k: (v if isinstance(v, str) else {kk: vv for kk, vv in v.items() if not isinstance(vv, dict)}) for k, v in results.items()}})
    finally:
        await _release_lock(db, LOCK)
    return {"status": "done", "results": results}
