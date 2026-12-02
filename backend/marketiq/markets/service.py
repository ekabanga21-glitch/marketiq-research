"""Read-side assembly for Markets, Sectors, Macro, Yields, Calendar and Forecasts. Reads stored data only — no provider calls."""
from datetime import date, timedelta

from marketiq.core.models import as_utc, utcnow
from marketiq.markets import calc
from marketiq.markets.catalog import (
    CATEGORIES,
    CURVE,
    CURVE_MONTHS,
    HIGH_IMPORTANCE_RELEASES,
    IMF_COUNTRIES,
    IMF_INDICATORS,
    INSTRUMENT_MAP,
    INSTRUMENTS,
    MACRO,
    MACRO_MAP,
    SECTOR_BENCHMARK,
)

STALE_DAYS = {"D": 5, "W": 14, "M": 75, "Q": 200, "SA": 300, "A": 450}
PROVIDER_NAMES = {"fred": "FRED", "eodhd": "EODHD", "alpha_vantage": "Alpha Vantage", "finnhub": "Finnhub", "imf": "IMF"}


def inst_freq(inst: dict) -> str:
    return "M" if inst["id"] == "cmd:copper" else "D"


def _stale_limit(inst: dict) -> int:
    return 12 if inst["id"].startswith("fx:") and inst["history"][0] == "fred" else STALE_DAYS[inst_freq(inst)]


class PriceSeries(list):
    """[(iso_date, value)] ascending, plus data-quality notes about adjustments or withheld history."""

    def __init__(self, rows=(), notes=None):
        super().__init__(rows)
        self.notes = notes or []


SPLIT_PREFIXES = ("eq:", "etf:", "oth:")  # instruments whose share prices can split
POSITIVE_PREFIXES = ("eq:", "etf:", "oth:", "idx:", "cry:")  # a zero/negative level is invalid for these (not for yields, spreads or oil)
JUMP_LO, JUMP_HI = 0.81, 1.24  # one-session moves this large (covers 5:4, 4:3, 3:2 and larger splits) need confirmation; not exhaustive


def clean_series(inst_id: str, rows: list[dict]) -> PriceSeries:
    """Stored closes, sorted, one per date, invalid levels dropped. Values are never rewritten: without corporate-action
    data a split cannot be told apart from a special distribution, so an unconfirmed jump withholds earlier history."""
    by_date = {}
    for r in rows:
        v = r.get("value")
        if v is None or (inst_id.startswith(POSITIVE_PREFIXES) and v <= 0):
            continue
        by_date[r["date"]] = r
    obs, notes, cut = [by_date[d] for d in sorted(by_date)], [], 0
    providers = {r.get("provider") for r in obs if r.get("provider")}
    if len(providers) > 1:  # never splice histories from providers with different price definitions
        keep = obs[-1].get("provider")
        dropped = sum(1 for r in obs if r.get("provider") not in (keep, None))
        obs = [r for r in obs if r.get("provider") in (keep, None)]
        notes.append(f"{dropped} observations from another provider excluded; only {PROVIDER_NAMES.get(keep, keep)} closes are used so one price methodology applies.")
    if inst_id.startswith(SPLIT_PREFIXES):
        for i in range(1, len(obs)):
            jump = obs[i]["value"] / obs[i - 1]["value"]
            if JUMP_LO < jump < JUMP_HI:
                continue
            a0, a1 = obs[i - 1].get("adj_close"), obs[i].get("adj_close")
            if a0 and a1 and abs((a1 / a0) / jump - 1) < 0.02:
                continue  # provider's adjusted close shows the same move: a genuine price change, kept
            cut = i
            notes.append(f"Unverified price discontinuity on {obs[i]['date']} ({(jump - 1) * 100:+.1f}% in one session; could be a split, special "
                         f"distribution or genuine move — no corporate-action data). Returns across it are suppressed; valid history starts {obs[i]['date']}.")
    return PriceSeries([(r["date"], r["value"]) for r in obs[cut:]], notes)


async def series_for(db, inst_id: str, start: str | None = None) -> PriceSeries:
    q = {"instrument_id": inst_id, **({"date": {"$gte": start}} if start else {})}
    rows = await db.price_history.find(q, {"date": 1, "value": 1, "adj_close": 1, "provider": 1}).sort("date", 1).to_list(5000)
    return clean_series(inst_id, rows)  # closes (split-adjusted only where confirmed); dividends never added: price returns


def _status(last_date: str | None, limit: int, state: dict) -> str:
    if not last_date:
        return "unavailable" if state.get("unavailable") else "missing"
    return "eod" if (date.today() - date.fromisoformat(last_date)).days <= limit else "stale"


def describe(inst: dict) -> dict:
    p, code = inst["history"]
    return {**{k: inst[k] for k in ("id", "name", "group", "kind", "unit", "currency", "country", "symbol", "exchange", "base_currency", "quote_currency",
                                    "note", "adjustment", "sector", "proxy_for")},
            "source": PROVIDER_NAMES[p], "provider_id": p, "provider_code": code, "frequency": inst_freq(inst),
            "is_proxy": bool(inst["proxy_for"]), "return_basis": "price return" if inst["kind"] not in calc.RATE_KINDS else "level change (bp)"}


async def instrument_row(db, inst: dict, series=None) -> dict:
    series = series if series is not None else await series_for(db, inst["id"], (date.today() - timedelta(days=6 * 365 + 20)).isoformat())
    state = await db.collection_state.find_one({"_id": f"inst:{inst['id']}"}) or {}
    last = series[-1] if series else None
    freq = inst_freq(inst)
    row = {**describe(inst), "last_date": last[0] if last else None, "value": last[1] if last else None,
           "status": _status(last[0] if last else None, _stale_limit(inst), state),
           "changes": {p: calc.change(series, p, inst["kind"], freq) for p in ("1D", "1W", "1M", "YTD", "1Y")},
           "periods_available": [p for p in calc.PERIODS if calc.base_obs(series, p, freq)],
           "history_start": series[0][0] if series else None, "observations": len(series),
           "retrieved_at": as_utc(state["last_success"]).isoformat() if state.get("last_success") else None,
           "last_error": state.get("last_error"), "provider_warning": state.get("provider_warning"), "series_notes": getattr(series, "notes", [])}
    if inst.get("quote"):
        q = await db.quotes.find_one({"_id": inst["id"]})
        if q and (utcnow() - as_utc(q["retrieved_at"])).total_seconds() < 3 * 3600:
            chg = q["price"] - q["prev_close"] if q.get("prev_close") else None
            row["quote"] = {"price": q["price"], "prev_close": q.get("prev_close"), "change": chg,
                            "pct": chg / q["prev_close"] * 100 if chg is not None else None, "as_of": as_utc(q["as_of"]).isoformat(),
                            "source": "Finnhub", "status": "delayed", "note": "Intraday quote; latency not guaranteed on the free plan. Unadjusted price."}
    return row


async def overview(db, group: str | None) -> list[dict]:
    return [await instrument_row(db, i) for i in INSTRUMENTS if not group or i["group"] == group]


async def history(db, insts: list[dict], period: str, mode: str, start: str | None, end: str | None) -> dict:
    out, warnings = {}, []
    for inst in insts:
        s = await series_for(db, inst["id"])
        warnings += [f"{inst['name']}: {n}" for n in s.notes]
        w = calc.window(s, period, inst_freq(inst), start, end)
        out[inst["id"]] = {"meta": describe(inst), "series": w, "available": w is not None and len(w) > 1,
                           "reason": None if w else ("Not enough stored history for this period" if s else "No stored observations")}
    result = {"period": period, "mode": mode, "instruments": out, "warnings": warnings}
    if mode == "normalized":
        kinds = {i["kind"] in calc.RATE_KINDS for i in insts}
        if len(kinds) > 1:
            return {**result, "error": "Yields/spreads cannot be normalized alongside prices — compare like with like."}
        if kinds == {True}:
            return {**result, "error": "Normalized performance applies to prices, not yields or spreads. Use price mode (levels) for rates."}
        usable = {k: v["series"] for k, v in out.items() if v["available"]}
        dates, vals, dropped = calc.align(usable)
        result["aligned"] = {"dates": dates, "series": {k: calc.normalize(v) for k, v in vals.items()}, "dropped": dropped}
        if len({i["currency"] for i in insts}) > 1:
            warnings.append("Local-currency price returns — instruments are in different currencies; no currency conversion applied.")
        if any(dropped.values()):
            warnings.append("Only dates on which every instrument has an observation are shown (different trading calendars); no values are filled.")
    return result


async def sectors(db, period: str) -> dict:
    ids = [i["id"] for i in INSTRUMENTS if i["group"] == "sectors"]
    series = {i: await series_for(db, i) for i in ids}
    have = {i: s for i, s in series.items() if s}
    if SECTOR_BENCHMARK not in have:
        return {"period": period, "rows": [], "as_of": None, "note": "Benchmark (SPY) history not yet collected."}
    as_of = min(s[-1][0] for s in have.values())  # common as-of date so every sector is measured over the same window
    cut = {i: [x for x in s if x[0] <= as_of] for i, s in have.items()}
    bench = calc.change(cut[SECTOR_BENCHMARK], period, "etf")
    rows = []
    for i in ids:
        inst, s = INSTRUMENT_MAP[i], cut.get(i)
        if i == SECTOR_BENCHMARK:
            continue
        ch = calc.change(s, period, "etf") if s else None
        prev_ch = None
        if ch and period != "1D":
            prev_ch = calc.change([x for x in s if x[0] <= ch["base_date"]], period, "etf")
        rows.append({**describe(inst), "return_pct": ch["pct"] if ch else None, "base_date": ch["base_date"] if ch else None,
                     "excess_pp": ch["pct"] - bench["pct"] if ch and bench and ch["base_date"] == bench["base_date"] and ch["last_date"] == bench["last_date"] else None,
                     "last_date": ch["last_date"] if ch else None,
                     "prior_return_pct": prev_ch["pct"] if prev_ch else None, "status": "eod" if s else "missing",
                     "series_notes": series[i].notes})
    ranked = sorted([r for r in rows if r["return_pct"] is not None], key=lambda r: -r["return_pct"])
    for n, r in enumerate(ranked, 1):
        r["rank"] = n
    prior = sorted([r for r in rows if r["prior_return_pct"] is not None], key=lambda r: -r["prior_return_pct"])
    for n, r in enumerate(prior, 1):
        r["prior_rank"] = n
    return {"period": period, "as_of": as_of, "benchmark": {**describe(INSTRUMENT_MAP[SECTOR_BENCHMARK]), "return_pct": bench["pct"] if bench else None},
            "rows": rows, "method": "Price returns of US Select Sector SPDR ETFs (unadjusted close, dividends excluded) vs SPY over the same common window; excess = sector − SPY in percentage points. US sector proxies only — not global sector performance."}


async def sector_intel(db, sector: str) -> dict:
    evs = await db.news_events.find({"$or": [{"ai.sectors": sector}, {"sectors": sector}]}, {"headline": 1, "quality": 1, "ai": 1, "last_published_at": 1}) \
        .sort("last_published_at", -1).to_list(8)
    run = await db.theme_runs.find_one({"status": "generated"}, sort=[("generated_at", -1)])
    themes = [t["name"] for t in (run or {}).get("themes", []) if sector in t.get("sectors", [])]
    return {"events": [{"id": str(e["_id"]), "headline": e["headline"], "quality": e.get("quality"), "ai_status": (e.get("ai") or {}).get("status"),
                        "ai_materiality": (e.get("ai") or {}).get("materiality"), "published_at": as_utc(e["last_published_at"]).isoformat()} for e in evs],
            "themes": themes, "themes_generated_at": as_utc(run["generated_at"]).isoformat() if run else None}


async def macro_series_obs(db, sid: str, start: str | None = None) -> list[tuple[str, float]]:
    inst = next((i for i in INSTRUMENTS if i["history"] == ("fred", sid)), None)
    if inst:
        return await series_for(db, inst["id"], start)
    q = {"series_id": sid, **({"date": {"$gte": start}} if start else {})}
    return [(r["date"], r["value"]) for r in await db.econ_observations.find(q, {"date": 1, "value": 1}).sort("date", 1).to_list(20000)]


async def macro_row(db, s: dict) -> dict:
    meta = await db.econ_series.find_one({"_id": s["id"]}) or {}
    obs = await macro_series_obs(db, s["id"])
    freq = meta.get("frequency_short", "M")
    last, prev = (obs[-1] if obs else None), (obs[-2] if len(obs) > 1 else None)
    latest_doc = await db.econ_observations.find_one({"series_id": s["id"], "date": last[0]}) if last else None
    state = await db.collection_state.find_one({"_id": f"series:{s['id']}"}) or {}
    return {"id": s["id"], "label": s["label"], "title": meta.get("title"), "category": s["category"], "category_label": CATEGORIES[s["category"]],
            "country": s["country"], "units": meta.get("units"), "units_short": meta.get("units_short"), "frequency": meta.get("frequency"), "frequency_short": freq,
            "seasonal_adjustment": meta.get("seasonal_adjustment"), "source": "FRED", "release_name": meta.get("release_name"),
            "latest": {"date": last[0], "value": last[1]} if last else None, "previous": {"date": prev[0], "value": prev[1]} if prev else None,
            "change": last[1] - prev[1] if last and prev else None, "yoy": calc.yoy(obs, freq) if s["transform"] == "yoy" else None,
            "published_at": (latest_doc or {}).get("realtime_start"), "retrieved_at": as_utc(state["last_success"]).isoformat() if state.get("last_success") else None,
            "status": _status(last[0] if last else None, STALE_DAYS.get(freq, 75), state) if last else "missing",
            "revisions_observed": len((latest_doc or {}).get("revisions", [])), "vintage_note": "Latest revised vintage only (FRED); earlier vintages are not reconstructed."}


async def macro(db, category: str | None, country: str | None) -> list[dict]:
    return [await macro_row(db, s) for s in MACRO if (not category or s["category"] == category) and (not country or s["country"] == country)]


def _curve_at(series_by_tenor: dict, on: str | None) -> dict:
    """Curve on the latest date ≤ `on` where every tenor has an observation (no interpolation)."""
    dates = set.intersection(*(set(d for d, _ in s) for s in series_by_tenor.values())) if all(series_by_tenor.values()) else set()
    cands = sorted(d for d in dates if not on or d <= on)
    if not cands:
        return {}
    d = cands[-1]
    return {"date": d, "points": [{"id": t, "months": CURVE_MONTHS[t], "label": INSTRUMENT_MAP[t]["name"].replace("US Treasury ", ""),
                                   "yield": dict(series_by_tenor[t])[d]} for t in CURVE]}


async def yields(db) -> dict:
    start = (date.today() - timedelta(days=3 * 365 + 30)).isoformat()
    tenors = {t: await series_for(db, t, start) for t in CURVE}
    latest = _curve_at(tenors, None)
    out = {"latest": latest, "comparisons": {}, "spreads": {}, "source": "U.S. Treasury constant-maturity yields via FRED (end-of-day)"}
    if latest:
        last = date.fromisoformat(latest["date"])
        for label, days in (("1W", 7), ("1M", 30), ("1Y", 365)):
            c = _curve_at(tenors, (last - timedelta(days=days)).isoformat())
            if c:
                c["changes_bp"] = {p["id"]: round((lp["yield"] - p["yield"]) * 100, 1) for p, lp in zip(c["points"], latest["points"])}
                out["comparisons"][label] = c
    for key, a, b in (("10y2y", "ust:10", "ust:2"), ("10y3m", "ust:10", "ust:3mo")):
        sp = calc.spread_series(tenors[a], tenors[b])
        out["spreads"][key] = {"label": f"10Y − {'2Y' if b == 'ust:2' else '3M'}", "unit": "percentage points", "series": sp,
                               "latest": sp[-1] if sp else None, "method": "Same-date constant-maturity yields; no interpolation."}
    out["credit"] = [await instrument_row(db, INSTRUMENT_MAP[i]) for i in ("spr:ig", "spr:hy", "ust:tips10", "ust:be10")]
    return out


async def calendar(db, start: str, end: str, country: str | None, category: str | None, importance: str | None, status: str | None) -> list[dict]:
    today = date.today().isoformat()
    series_by_release: dict = {}
    for m in await db.econ_series.find({"release_id": {"$ne": None}}).to_list(500):
        series_by_release.setdefault(m["release_id"], []).append(m)
    rows = []
    for ev in await db.econ_calendar.find({"date": {"$gte": start, "$lte": end}}).sort("date", 1).to_list(2000):
        linked = series_by_release.get(ev["release_id"], [])
        cats = sorted({MACRO_MAP[m["_id"]]["category"] for m in linked if m["_id"] in MACRO_MAP})
        countries = sorted({MACRO_MAP[m["_id"]]["country"] for m in linked if m["_id"] in MACRO_MAP})
        st = calc.release_status(ev["date"], today, ev.get("release_last_updated"))
        daily_only = bool(linked) and all(m.get("frequency_short") == "D" for m in linked)
        imp = "high" if ev["release_name"] in HIGH_IMPORTANCE_RELEASES else "low" if daily_only else "medium"
        if (country and country not in countries) or (category and category not in cats) or (importance and imp != importance) or (status and st != status):
            continue
        results = []
        if st == "released":
            for m in linked:
                actual = await db.econ_observations.find_one({"series_id": m["_id"], "realtime_start": ev["date"]}, sort=[("date", -1)])
                if not actual:
                    continue
                prev = await db.econ_observations.find_one({"series_id": m["_id"], "date": {"$lt": actual["date"]}}, sort=[("date", -1)])
                results.append({"series_id": m["_id"], "label": MACRO_MAP.get(m["_id"], {}).get("label", m["title"]), "units": m.get("units_short"),
                                "reference_period": actual["date"], "actual": actual["value"], "previous": prev["value"] if prev else None,
                                "previous_revised": bool(prev and prev.get("realtime_start") == ev["date"] and prev.get("revisions")),
                                "consensus": None, "surprise": None})
        rows.append({"id": f"{ev['release_id']}:{ev['date']}", "release_id": ev["release_id"], "name": ev["release_name"], "date": ev["date"],
                     "time": None, "timezone": "Time of day not supplied by FRED (date only)", "status": st, "importance": imp,
                     "importance_basis": "Rule-based: listed major releases = high; releases feeding only daily market series = low; others = medium", "countries": countries, "categories": cats,
                     "source": "FRED release calendar", "results": results,
                     "consensus_status": "unavailable", "consensus_reason": "No authorized consensus provider on current plans (Finnhub and EODHD calendars return 403)."})
    return rows


async def forecasts(db, indicator: str | None, country: str | None) -> dict:
    q = {"institution": "IMF", **({"indicator": indicator} if indicator else {}), **({"country": country} if country else {})}
    docs = await db.econ_forecasts.find(q).sort([("indicator", 1), ("country", 1), ("year", 1)]).to_list(5000)
    this_year = date.today().year
    table: dict = {}
    for d in docs:
        row = table.setdefault((d["indicator"], d["country"]), {"indicator": d["indicator"], "indicator_label": IMF_INDICATORS[d["indicator"]][0],
                                                                "unit": IMF_INDICATORS[d["indicator"]][1], "country": d["country"],
                                                                "country_label": IMF_COUNTRIES.get(d["country"], d["country"]), "values": []})
        prev = (d.get("history") or [None])[-1]
        row["values"].append({"year": d["year"], "value": d["value"], "type": "imf_projection" if d["year"] >= this_year else "imf_historical",
                              "vintage": d.get("vintage"), "previous_value": prev["value"] if prev else None,
                              "revision": d["value"] - prev["value"] if prev else None})
    return {"rows": list(table.values()), "institution": "IMF World Economic Outlook (DataMapper API)",
            "classification": f"Years ≥ {this_year} are IMF projections; earlier years are IMF historical values (recent years may be IMF estimates).",
            "vintage_note": "The API does not label the WEO edition; vintage = date MarketIQ first retrieved the value. Previous forecasts appear only after MarketIQ has observed a revision.",
            "not_consensus": "Official institutional forecasts — not economist consensus and not market-implied expectations."}
