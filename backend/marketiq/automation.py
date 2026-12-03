"""Phase 7: rule-based briefings and in-app alerts built only from stored data. No provider or AI requests are made here."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from pymongo.errors import DuplicateKeyError

from marketiq.core.models import as_utc, utcnow
from marketiq.markets import calc, service
from marketiq.markets.catalog import INSTRUMENT_MAP, INSTRUMENTS, MACRO_MAP
from marketiq.usage.service import usage_summary

DEFAULT_SETTINGS = {"timezone": "America/New_York", "daily_time": "07:00", "weekly_day": 5, "daily_enabled": True, "weekly_enabled": True,
                    "alerts_enabled": True, "alert_interval_minutes": 15}
MARKET_GROUPS = [("equities", "Global equity markets"), ("fixed_income", "Treasury yields and credit conditions"),
                 ("commodities", "Commodities"), ("fx", "Currencies"), ("volatility", "Volatility")]
EFFECTIVE = {"$ifNull": ["$quality_override", {"$ifNull": ["$quality_ai", "$quality"]}]}
CAP = 15


async def get_settings(db) -> dict:
    doc = await db.automation_settings.find_one({"_id": "default"}) or {}
    return {**DEFAULT_SETTINGS, **{k: v for k, v in doc.items() if k in DEFAULT_SETTINGS}}


def period_for(kind: str, on: date, s: dict, now: datetime | None = None) -> tuple[datetime, datetime]:
    """Daily: the 24h ending at the configured briefing time on `on`; weekly: the 7 days ending then. Never extends past now."""
    tz = ZoneInfo(s["timezone"])
    hh, mm = map(int, s["daily_time"].split(":"))
    end = datetime.combine(on, time(hh, mm), tz).astimezone(timezone.utc)
    end = min(end, now or utcnow())
    return end - timedelta(days=1 if kind == "daily" else 7), end


def _src(kind: str, rid: str, link: str | None = None, url: str | None = None) -> dict:
    return {"type": kind, "id": rid, "link": link, "url": url}


async def _watch_instruments(db) -> dict[str, str]:
    ids = {i["instrument_id"] for w in await db.watchlists.find({"deleted_at": None}, {"items": 1}).to_list(50) for i in w.get("items", [])}
    return {d["_id"]: d.get("ticker") for d in await db.instrument_master.find({"_id": {"$in": list(ids)}}, {"ticker": 1}).to_list(500)}


async def _market(db, groups: list[str], end_d: date, period: str) -> tuple[list[dict], list[str]]:
    items, limits = [], []
    start = (end_d - timedelta(days=420)).isoformat()
    for inst in [i for i in INSTRUMENTS if i["group"] in groups]:
        s = await service.series_for(db, inst["id"], start)
        cut = [x for x in s if x[0] <= end_d.isoformat()]
        if not cut:
            limits.append(f"{inst['name']}: no stored observations on or before {end_d}.")
            continue
        last_d = date.fromisoformat(cut[-1][0])
        if (end_d - last_d).days > service._stale_limit(inst):
            limits.append(f"{inst['name']}: latest stored observation {last_d} is stale; omitted rather than shown as current.")
            continue
        ch = calc.change(cut, period, inst["kind"], service.inst_freq(inst))
        if not ch:
            limits.append(f"{inst['name']}: no comparable {period} base observation; change unavailable.")
            continue
        move = f"{ch['bp']:+.1f} bp" if ch.get("bp") is not None else f"{ch['pct']:+.2f}%"
        items.append({"text": f"{inst['name']}: {ch['last_value']:,.2f} {inst.get('unit') or ''} ({move} vs {ch['base_date']})".replace("  ", " "),
                      "observed": ch["last_date"], "basis": "price return" if ch.get("pct") is not None else "level change",
                      "proxy": bool(inst.get("proxy_for")), "source": _src("instrument", inst["id"], f"/markets?id={inst['id']}")})
        limits += [f"{inst['name']}: {n}" for n in s.notes]
    return items, limits


async def _news(db, start: datetime, end: datetime, extra: dict | None = None, qualities=("material",), limit=CAP) -> list[dict]:
    pipe = [{"$match": {"last_published_at": {"$gte": start.replace(tzinfo=None), "$lt": end.replace(tzinfo=None)}, **(extra or {})}},
            {"$addFields": {"eq": EFFECTIVE}}, {"$match": {"eq": {"$in": list(qualities)}}}, {"$sort": {"last_published_at": -1}}, {"$limit": limit}]
    return [{"text": e["headline"], "observed": as_utc(e["last_published_at"]).isoformat(), "classification": f"{e['eq']} (rule/owner classification, not verified market impact)",
             "publishers": e.get("publishers", [])[:3], "source": _src("news_event", str(e["_id"]), f"/news?event={e['_id']}")}
            for e in await db.news_events.aggregate(pipe).to_list(limit)]


async def _macro(db, start: datetime, end: datetime) -> list[dict]:
    rows = await db.econ_observations.find({"series_id": {"$in": list(MACRO_MAP)}, "realtime_start": {"$gte": start.date().isoformat(), "$lte": end.date().isoformat()}},
                                           {"series_id": 1, "date": 1, "value": 1, "realtime_start": 1}).sort("date", -1).to_list(400)
    seen, out = set(), []
    for r in rows:
        if r["series_id"] in seen or r.get("value") is None:
            continue
        seen.add(r["series_id"])
        prev = await db.econ_observations.find_one({"series_id": r["series_id"], "date": {"$lt": r["date"]}}, sort=[("date", -1)])
        label = MACRO_MAP[r["series_id"]]["label"]
        out.append({"text": f"{label}: {r['value']:g} for {r['date']}" + (f" (previous {prev['value']:g})" if prev and prev.get("value") is not None else " (no previous observation stored)"),
                    "observed": r["realtime_start"], "source": _src("macro_series", r["series_id"], f"/macro?series={r['series_id']}")})
    return out[:CAP]


async def _filings(db, start: datetime, end: datetime, inst_ids: list[str] | None = None) -> list[dict]:
    q = {"filed": {"$gte": start.date().isoformat(), "$lte": end.date().isoformat()}, **({"instrument_id": {"$in": inst_ids}} if inst_ids is not None else {})}
    return [{"text": f"{f.get('company')} filed {f['form']} on {f['filed']}" + (f" (report date {f['report_date']})" if f.get("report_date") else ""),
             "observed": f["filed"], "source": _src("sec_filing", f["_id"], f"/filings?id={f.get('instrument_id')}", f.get("url"))}
            for f in await db.sec_filings.find(q).sort("filed", -1).to_list(CAP)]


async def _research(db, start: datetime, end: datetime) -> list[dict]:
    acts = await db.research_activity.find({"at": {"$gte": start.replace(tzinfo=None), "$lt": end.replace(tzinfo=None)}}).sort("at", -1).to_list(CAP)
    return [{"text": f"Research activity: {a['action'].replace('_', ' ')}" + (f" — {a['detail']}" if a.get("detail") else ""),
             "observed": as_utc(a["at"]).isoformat(), "source": _src("research_project", a["project_id"], f"/notebook?project={a['project_id']}")} for a in acts]


async def _upcoming(db, end: datetime, days: int) -> list[dict]:
    d0 = end.date()
    rows = await service.calendar(db, (d0 + timedelta(days=1)).isoformat(), (d0 + timedelta(days=days)).isoformat(), None, None, None, None)
    rows = [r for r in rows if r["importance"] != "low"][:CAP]
    return [{"text": f"{r['date']}: {r['name']} ({r['importance']} importance; scheduled date from FRED, time of day not supplied, no consensus)",
             "observed": r["date"], "date_status": "scheduled (provider calendar)", "source": _src("econ_release", r["id"], "/calendar")} for r in rows]


def _sec(key, title, items, empty, note=None):
    return {"key": key, "title": title, "items": items, "empty": None if items else empty, "note": note}


async def build_briefing(db, kind: str, on: date, trigger: str, s: dict, up_to_now: bool = False) -> dict:
    start, end = period_for(kind, on, s)
    if up_to_now:  # manual "latest" briefing: the window ending at generation time
        start, end = utcnow() - (end - start), utcnow()
    period = "1D" if kind == "daily" else "1W"
    watch = await _watch_instruments(db)
    sections, limits = [], []
    for g, title in MARKET_GROUPS:
        items, lim = await _market(db, [g], end.date(), period)
        limits += lim
        sections.append(_sec(g, title, items, "No current, valid stored observations for this group."))
    items, lim = await _market(db, ["sectors"], end.date(), period)
    limits += lim
    sections.insert(0, _sec("news", "Material financial news" if kind == "daily" else "Major developments and material events", await _news(db, start, end),
                            "No events classified material were stored in this period."))
    sections.append(_sec("sectors", "Sector performance (US sector ETF proxies)", items, "No valid sector ETF observations.", "Price returns of US Select Sector SPDR ETFs; proxies, not global sectors."))
    sections.append(_sec("macro", "Macroeconomic releases", await _macro(db, start, end), "No stored macroeconomic observations were published in this period."))
    tickers = [t for t in watch.values() if t]
    wl = (await _news(db, start, end, {"tickers": {"$in": tickers}}, ("material", "emerging", "contextual")) if tickers else []) + \
         (await _filings(db, start, end, list(watch)) if watch else [])
    sections.append(_sec("watchlist", "Watchlist company developments", wl, "No watchlist instruments, or no stored news/filings for them in this period."))
    sections.append(_sec("filings", "Corporate filings and catalysts", await _filings(db, start, end), "No stored SEC filings dated in this period."))
    sections.append(_sec("research", "Research developments", await _research(db, start, end), "No Research Workspace activity in this period."))
    if kind == "weekly":
        run = await db.theme_runs.find_one({"period": "week", "status": "ok", "generated_at": {"$gte": start.replace(tzinfo=None), "$lt": end.replace(tzinfo=None)}}, sort=[("generated_at", -1)])
        themes = [{"text": t.get("title") or t.get("name", "Theme"), "observed": as_utc(run["generated_at"]).isoformat(), "classification": "AI interpretation (stored theme run)",
                   "source": _src("theme_run", str(run["_id"]), "/themes")} for t in (run or {}).get("themes", [])[:8]]
        sections.append(_sec("themes", "Stored market themes", themes, "No stored weekly theme run with themes in this period; no new themes were generated."))
    sections.append(_sec("upcoming", "Upcoming economic events", await _upcoming(db, end, 7 if kind == "daily" else 14), "No scheduled medium/high-importance releases stored."))
    limits += ["Portfolio performance is omitted: unverified security types may still qualify for portfolio calculations (open defect).",
               "Corporate earnings dates and consensus estimates are not available on current plans.",
               "Observed data only: no causal explanations are given for market movements."]
    return {"kind": kind, "for_date": on.isoformat(), "trigger": trigger, "timezone": s["timezone"], "period_start": start, "period_end": end,
            "generated_at": utcnow(), "sections": sections, "limitations": limits,
            "period_key": f"{kind}:{on.isoformat()}" if trigger == "scheduled" else None,
            "counts": {x["key"]: len(x["items"]) for x in sections}}


async def save_briefing(db, doc: dict) -> str | None:
    try:
        r = await db.briefings.insert_one(doc)
    except DuplicateKeyError:
        return None  # a scheduled briefing for this period already exists; snapshots are never overwritten
    return str(r.inserted_id)


def to_markdown(b: dict) -> str:
    md = [f"# {'Daily market briefing' if b['kind'] == 'daily' else 'Weekly market intelligence briefing'} — {b['for_date']}", "",
          f"_Generated {as_utc(b['generated_at']).isoformat()} ({b['trigger']}). Covers {as_utc(b['period_start']).isoformat()} to {as_utc(b['period_end']).isoformat()} UTC. "
          "Rule-based aggregation of stored data; observed facts only, no causal explanations; not financial advice._", ""]
    for s in b["sections"]:
        md += [f"## {s['title']}", ""] + ([f"_{s['note']}_", ""] if s.get("note") else [])
        md += [f"- {i['text']} (observed {i['observed']}" + (f"; {i['classification']}" if i.get("classification") else "") +
               (f"; [source]({i['source']['url']})" if i["source"].get("url") else "") + ")" for i in s["items"]] or [f"- {s['empty']}"]
        md.append("")
    md += ["## Data limitations", ""] + [f"- {x}" for x in b["limitations"]]
    return "\n".join(md) + "\n"


# ---------------------------------------------------------------- alerts

async def _emit(db, rule: dict, key: str, title: str, detail: str, entity: str | None, source: dict | None, observed: str | None) -> bool:
    try:
        await db.alerts.insert_one({"dedupe_key": f"{rule['_id']}:{key}", "rule_id": str(rule["_id"]), "rule_name": rule["name"], "type": rule["type"],
                                    "title": title[:300], "detail": detail[:600], "entity": entity, "source": source, "observed": observed,
                                    "created_at": utcnow(), "read": False})
        return True
    except DuplicateKeyError:
        return False


async def _price_rule(db, rule: dict) -> int:
    p, iid = rule["params"], rule["params"]["instrument_id"]
    inst = INSTRUMENT_MAP.get(iid)
    s = await service.series_for(db, iid, (date.today() - timedelta(days=30)).isoformat())
    state = {"checked_at": utcnow()}
    limit = service._stale_limit(inst) if inst else 5
    if not s or (date.today() - date.fromisoformat(s[-1][0])).days > limit:
        state["note"] = "No current valid observation (missing or stale); not evaluated."
        await db.alert_rules.update_one({"_id": rule["_id"]}, {"$set": {"state.note": state["note"], "state.checked_at": state["checked_at"]}})
        return 0
    last_d, last_v = s[-1]
    raw = await db.price_history.find_one({"instrument_id": iid}, {"date": 1}, sort=[("date", -1)])
    issue = ("Latest stored observation is invalid; not evaluated." if raw and raw["date"] > last_d else
             "Unverified price discontinuity in recent history; not evaluated." if any("discontinuity" in n for n in s.notes) else None)
    if issue:
        await db.alert_rules.update_one({"_id": rule["_id"]}, {"$set": {"state.note": issue, "state.checked_at": state["checked_at"]}})
        return 0
    if p["mode"] == "pct_change_1d":
        ch = calc.change(s, "1D", (inst or {}).get("kind", "equity"))
        if not ch or ch.get("pct") is None:
            await db.alert_rules.update_one({"_id": rule["_id"]}, {"$set": {"state.note": "No valid one-session change (gap or discontinuity).", "state.checked_at": state["checked_at"]}})
            return 0
        cond, desc = abs(ch["pct"]) >= p["threshold"], f"{ch['pct']:+.2f}% vs {ch['base_date']} (threshold ±{p['threshold']}%)"
    else:
        cond = last_v >= p["threshold"] if p["mode"] == "above" else last_v <= p["threshold"]
        desc = f"close {last_v:,.4g} on {last_d} is {'at/above' if p['mode'] == 'above' else 'at/below'} {p['threshold']:,.4g}"
    was = (rule.get("state") or {}).get("active", False)
    fired = 0
    if cond and not was:  # notify on crossing only; resets once the condition is no longer true
        fired = int(await _emit(db, rule, f"{last_d}", f"{(inst or {}).get('name', iid)}: {desc}", "Based on the latest valid stored close; no provider request was made.",
                                iid, _src("instrument", iid, f"/markets?id={iid}" if inst else f"/assets?id={iid}"), last_d))
    await db.alert_rules.update_one({"_id": rule["_id"]}, {"$set": {"state": {"active": cond, "last_obs": last_d, "checked_at": utcnow(), "note": None}}})
    return fired


async def _news_rule(db, rule: dict, tickers: list[str], label: str, kind_text: str) -> int:
    if not tickers:
        return 0
    since = rule["created_at"]
    qual = ["material"] if rule["params"].get("min_quality", "material") == "material" else ["material", "emerging"]
    pipe = [{"$match": {"tickers": {"$in": tickers}, "created_at": {"$gt": since}}}, {"$addFields": {"eq": EFFECTIVE}},
            {"$match": {"eq": {"$in": qual}}}, {"$sort": {"created_at": -1}}, {"$limit": 50}]
    n = 0
    for e in await db.news_events.aggregate(pipe).to_list(50):
        t = ", ".join(sorted(set(e.get("tickers", [])) & set(tickers)))
        n += await _emit(db, rule, f"event:{e['_id']}", f"{t}: {e['headline']}", f"{kind_text} ({e['eq']}, rule/owner classification).",
                         t, _src("news_event", str(e["_id"]), f"/news?event={e['_id']}"), as_utc(e["last_published_at"]).isoformat())
    return n


async def _filing_alerts(db, rule: dict, inst_ids: list[str], kind_text: str) -> int:
    n = 0
    for f in await db.sec_filings.find({"instrument_id": {"$in": inst_ids}, "discovered_at": {"$gt": rule["created_at"]}}).sort("filed", -1).to_list(50):
        n += await _emit(db, rule, f"filing:{f['_id']}", f"{f.get('company')}: new {f['form']} filed {f['filed']}", kind_text, f.get("instrument_id"),
                         _src("sec_filing", f["_id"], f"/filings?id={f.get('instrument_id')}", f.get("url")), f["filed"])
    return n


async def _event_rule(db, rule: dict, watch: dict) -> int:
    days, n = rule["params"].get("days_ahead", 2), 0
    for r in await service.calendar(db, date.today().isoformat(), (date.today() + timedelta(days=days)).isoformat(), None, None, None, None):
        if rule["params"].get("importance", "high") == "high" and r["importance"] != "high":
            continue
        n += await _emit(db, rule, f"release:{r['id']}", f"Upcoming: {r['name']} on {r['date']}",
                         "Scheduled date from the FRED release calendar (provider-scheduled, not independently confirmed); time of day and consensus not supplied.",
                         r["name"], _src("econ_release", r["id"], "/calendar"), r["date"])
    return n + (await _filing_alerts(db, rule, list(watch), "Newly stored filing for a watchlist instrument.") if watch else 0)


async def _system_rule(db, rule: dict) -> int:
    n, since = 0, rule["created_at"]
    for r in await db.ingestion_runs.find({"started_at": {"$gt": since}, "$or": [{"status": {"$nin": ["success", "running"]}}, {"errors.0": {"$exists": True}}]}).to_list(20):
        n += await _emit(db, rule, f"ingest:{r['_id']}", f"News collection {r.get('status')}: {len(r.get('errors') or [])} error(s)", "; ".join(map(str, r.get("errors") or []))[:500],
                         "news collection", _src("job_run", str(r["_id"]), "/data-sources"), as_utc(r["started_at"]).isoformat())
    for st in await db.collection_state.find({"error_count": {"$gte": rule["params"].get("repeat_errors", 3)}, "last_error": {"$ne": None}}).to_list(50):
        n += await _emit(db, rule, f"repeat:{st['_id']}:{st['error_count']}", f"Repeated provider errors: {st['_id']} ({st['error_count']}×)", st["last_error"],
                         st.get("provider"), _src("collection_state", st["_id"], "/data-sources"), as_utc(st["last_attempt"]).isoformat() if st.get("last_attempt") else None)
    pct = rule["params"].get("quota_pct", 80)
    for p in (await usage_summary(db))["providers"]:
        if p["enabled"] and p["daily_limit"] and p["requests_today"] / p["daily_limit"] * 100 >= pct:
            n += await _emit(db, rule, f"quota:{p['provider_id']}:{date.today()}", f"{p['name']} at {p['requests_today']}/{p['daily_limit']} daily requests",
                             f"Daily usage reached the {pct}% alert threshold.", p["provider_id"], _src("provider", p["provider_id"], "/usage"), date.today().isoformat())
    return n


async def evaluate_alerts(db) -> dict:
    watch = await _watch_instruments(db)
    research = {i for p in await db.research_projects.find({"deleted_at": None, "status": {"$ne": "archived"}}, {"instruments": 1}).to_list(100) for i in p.get("instruments", [])}
    rtick = [d.get("ticker") for d in await db.instrument_master.find({"_id": {"$in": list(research)}}, {"ticker": 1}).to_list(500) if d.get("ticker")]
    counts = {}
    for rule in await db.alert_rules.find({"enabled": True}).to_list(50):
        t = rule["type"]
        if t == "price":
            n = await _price_rule(db, rule)
        elif t == "watchlist_news":
            n = await _news_rule(db, rule, [x for x in watch.values() if x], "watchlist", "Newly stored event involving a watchlist instrument")
        elif t == "event":
            n = await _event_rule(db, rule, watch)
        elif t == "research":
            n = await _news_rule(db, rule, rtick, "research", "Potentially relevant development for a research project instrument — not a verified change to any thesis") + \
                await _filing_alerts(db, rule, list(research), "Potentially relevant filing for a research project instrument — not a verified change to any thesis")
        else:
            n = await _system_rule(db, rule)
        counts[str(rule["_id"])] = n
    return {"rules": len(counts), "created": sum(counts.values())}


# ---------------------------------------------------------------- scheduled automation

def next_times(s: dict, now: datetime) -> dict:
    tz = ZoneInfo(s["timezone"])
    loc = now.astimezone(tz)
    hh, mm = map(int, s["daily_time"].split(":"))
    nd = loc.replace(hour=hh, minute=mm, second=0, microsecond=0)
    nd = nd if nd > loc else nd + timedelta(days=1)
    nw = nd + timedelta(days=(s["weekly_day"] - nd.weekday()) % 7)
    return {"daily": nd.astimezone(timezone.utc).isoformat() if s["daily_enabled"] else None,
            "weekly": nw.astimezone(timezone.utc).isoformat() if s["weekly_enabled"] else None}


async def run_automation(db, now: datetime | None = None) -> dict:
    now = now or utcnow()
    lock = await db.job_locks.find_one_and_update({"_id": "automation", "$or": [{"locked_until": {"$lt": now}}, {"locked_until": None}]},
                                                  {"$set": {"locked_until": now + timedelta(minutes=10)}}, upsert=False)
    if lock is None:
        try:
            await db.job_locks.insert_one({"_id": "automation", "locked_until": now + timedelta(minutes=10)})
        except DuplicateKeyError:
            return {"skipped": "already running"}
    s, out, err = await get_settings(db), {}, None
    try:
        loc = now.astimezone(ZoneInfo(s["timezone"]))
        due = loc.time() >= time(*map(int, s["daily_time"].split(":")))
        for kind, on in (("daily", s["daily_enabled"]), ("weekly", s["weekly_enabled"] and loc.weekday() == s["weekly_day"])):
            if on and due and not await db.briefings.find_one({"period_key": f"{kind}:{loc.date()}"}):
                out[kind] = await save_briefing(db, await build_briefing(db, kind, loc.date(), "scheduled", s)) or "duplicate"
        last = await db.automation_runs.find_one({"alerts": {"$ne": None}}, sort=[("started_at", -1)])
        if s["alerts_enabled"] and (not last or as_utc(last["started_at"]) <= now - timedelta(minutes=s["alert_interval_minutes"]) + timedelta(seconds=30)):
            out["alerts"] = await evaluate_alerts(db)
    except Exception as exc:  # recorded for the monitoring panel; the lock is always released
        err = f"{type(exc).__name__}: {exc}"[:300]
    finally:
        await db.job_locks.update_one({"_id": "automation"}, {"$set": {"locked_until": None}})
    await db.automation_runs.insert_one({"started_at": now, "finished_at": utcnow(), "status": "error" if err else "success", "error": err,
                                        "briefings": {k: v for k, v in out.items() if k != "alerts"}, "alerts": out.get("alerts")})
    return {**out, "error": err}
