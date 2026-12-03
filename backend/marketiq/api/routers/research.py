"""Phase 5 research API: asset directory/search/profile, ETF manual data, assumptions, watchlists, portfolios, bonds (owner-only)."""
import csv
import io
import re
from datetime import date, datetime
from typing import Literal, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo import UpdateOne

from marketiq.audit import audit
from marketiq.auth.owner import require_owner, require_true_owner
from marketiq.core.db import db
from marketiq.core.models import as_utc, utcnow
from marketiq.markets import service
from marketiq.markets.adapters import AlphaVantageAdapter, FinnhubQuoteAdapter, redact
from marketiq.markets.catalog import INSTRUMENT_MAP, INSTRUMENTS
from marketiq.markets.collect import _store_prices, _ready
from marketiq.research import analytics as an
from marketiq.research.sources import FinnhubResearch, SecAdapter, sec_user_agent, shares_outstanding, statements
from marketiq.usage.service import _sum, day_start

router = APIRouter()
AV_RESERVE = 4  # Alpha Vantage requests kept free each day for Phase 4 market collection
CLASS = {"Common Stock": "equity", "ADR": "equity", "REIT": "equity", "ETP": "etf", "Closed-End Fund": "fund", "PUBLIC": "equity"}


def _j(v):
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, dict):
        return {("id" if k == "_id" else k): _j(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_j(x) for x in v]
    return as_utc(v).isoformat() if isinstance(v, datetime) else v


def as_instrument(m: dict) -> dict:
    """Master record → the Phase 4 instrument shape so existing price/chart services are reused."""
    return {"id": m["_id"], "name": m["name"], "group": m["asset_class"], "kind": "etf" if m["asset_class"] == "etf" else "equity", "unit": f"{m.get('currency') or 'Unknown currency'} per share",
            "currency": m.get("currency") or None, "country": m.get("country"), "history": ("alpha_vantage", m["ticker"]), "quote": ("finnhub", m["ticker"]),
            "proxy_for": None, "exchange": m.get("exchange"), "symbol": m["ticker"], "base_currency": None, "quote_currency": None, "sector": m.get("sector"),
            "directory": True, "security_type": m.get("security_type") or None, "mic": m.get("mic"), "note": "Alpha Vantage daily close (unadjusted, ~100 trading days on the free plan)", "adjustment": "Unadjusted — price return only", "priority": 9}


async def resolve(inst_id: str) -> dict:
    if inst_id in INSTRUMENT_MAP:
        return INSTRUMENT_MAP[inst_id]
    m = await db.instrument_master.find_one({"_id": inst_id})
    if not m:
        raise HTTPException(status_code=404, detail="Unknown instrument")
    return as_instrument(m)


@router.post("/assets/directory/refresh")
async def refresh_directory(owner: dict = Depends(require_true_owner)):
    now, ops, counts = utcnow(), {}, {}
    sec = await SecAdapter(db, await sec_user_agent(db)).tickers()
    for cik, name, ticker, exch in sec:
        if ticker:
            ops[ticker.upper()] = {"ticker": ticker.upper(), "name": name, "exchange": exch, "cik": int(cik), "country": "United States", "asset_class": "equity", "currency": "USD"}
    try:
        for s in await FinnhubResearch(db).symbols_us():
            t = (s.get("symbol") or "").upper()
            if not t or "." in t and t not in ops:
                continue
            rec = ops.setdefault(t, {"ticker": t, "name": s.get("description") or t, "country": "United States", "currency": s.get("currency") or "USD"})
            rec.update(asset_class=CLASS.get(s.get("type"), rec.get("asset_class", "other")), security_type=s.get("type"), mic=s.get("mic"), figi=s.get("figi"))
    except Exception as exc:  # SEC directory alone is still usable
        counts["finnhub_error"] = redact(str(exc))
    res = await db.instrument_master.bulk_write([UpdateOne({"_id": f"{'etf' if r['asset_class'] == 'etf' else 'eq' if r['asset_class'] == 'equity' else 'oth'}:{t.lower()}.us"},
                                                           {"$set": {**r, "directory_updated_at": now}}, upsert=True) for t, r in ops.items()], ordered=False)
    await db.collection_state.update_one({"_id": "directory:us"}, {"$set": {"provider": "sec_edgar", "last_success": now, "last_error": None}}, upsert=True)
    await audit("asset_directory_refreshed", owner["user_id"], {"instruments": len(ops)})
    return {"instruments": len(ops), "upserted": res.upserted_count, **counts}


@router.get("/assets/search")
async def search(owner: dict = Depends(require_owner), q: str = "", asset_class: Optional[str] = None, exchange: Optional[str] = None,
                 sector: Optional[str] = None, limit: int = 40):
    rx = re.compile(re.escape(q.strip()), re.I) if q.strip() else None
    f = {**({"$or": [{"ticker": q.strip().upper()}, {"name": rx}, {"ticker": rx}]} if rx else {}), **({"asset_class": asset_class} if asset_class else {}),
         **({"exchange": exchange} if exchange else {}), **({"sector": sector} if sector else {})}
    rows = await db.instrument_master.find(f).limit(300).to_list(300)
    ql = q.strip().lower()
    rows.sort(key=lambda r: (r["ticker"] != ql.upper(), not r["name"].lower().startswith(ql), len(r["ticker"])))
    bench = [{"_id": i["id"], "ticker": i["symbol"], "name": i["name"], "asset_class": i["group"], "exchange": i["exchange"], "country": i["country"], "benchmark": True}
             for i in INSTRUMENTS if rx and (rx.search(i["name"]) or rx.search(i["symbol"]))][:10]
    st = await db.collection_state.find_one({"_id": "directory:us"}) or {}
    bench_ids = {b["_id"] for b in bench}
    rows = rows[:min(limit, 100)]
    return {"items": _j(bench + [r for r in rows if r["_id"] not in bench_ids]), "directory_size": await db.instrument_master.estimated_document_count(),
            "directory_updated_at": _j(st.get("last_success")), "note": "Local cached directory search — no provider request."}


async def _research(inst_id: str) -> dict:
    return await db.asset_research.find_one({"_id": inst_id}) or {}


@router.get("/assets/{inst_id}")
async def asset_profile(inst_id: str, owner: dict = Depends(require_owner)):
    inst = await resolve(inst_id)
    master = await db.instrument_master.find_one({"_id": inst_id}) or {}
    r = await _research(inst_id)
    row = await service.instrument_row(db, inst)
    out = {"instrument": {**master, **service.describe(inst), "id": inst_id}, "market": row, "research": {k: v for k, v in r.items() if k != "companyfacts"}}
    if r.get("statements_annual"):
        sic = (r.get("company") or {}).get("sic")
        price = row["quote"]["price"] if row.get("quote") else row.get("value")
        out["ratios_annual"] = an.ratios(r["statements_annual"], sic)
        out["valuation"] = an.valuation(r["statements_annual"], price, (r.get("shares_outstanding") or {}).get("value"), sic)
        out["industry_type"] = an.industry_type(sic)
    t = inst["symbol"]
    arts = await db.news_articles.find({"tickers": t}, {"headline": 1, "publisher": 1, "url": 1, "published_at": 1, "event_id": 1, "quality": 1}).sort("published_at", -1).to_list(15)
    out["news"] = _j(arts)
    out["watchlists"] = _j(await db.watchlists.find({"items.instrument_id": inst_id, "deleted_at": None}, {"name": 1}).to_list(50))
    out["etf_manual"] = _j(await db.etf_manual.find({"instrument_id": inst_id}).sort("entered_at", -1).to_list(200))
    out["assumptions"] = _j(await db.research_assumptions.find({"instrument_id": inst_id, "deleted_at": None}).sort("created_at", -1).to_list(100))
    out["consensus_status"] = {"eps_quarterly_estimate_and_surprise": "Finnhub (free): last 4 quarters actual vs Finnhub EPS estimate",
                               "upcoming_eps_revenue_estimates": "Finnhub earnings calendar (free)",
                               "unavailable": "Analyst count, high/low, EBITDA/FCF estimates, revision history (Finnhub /stock/eps-estimate → 403 on free plan)"}
    return _j(out)


@router.post("/assets/{inst_id}/refresh")
async def refresh_asset(inst_id: str, owner: dict = Depends(require_true_owner)):
    inst = await resolve(inst_id)
    master = await db.instrument_master.find_one({"_id": inst_id}) or {}
    t, now, done, errors = inst["symbol"], utcnow(), [], {}
    upd: dict = {"refreshed_at": now}
    if master.get("cik"):
        sec = SecAdapter(db, await sec_user_agent(db))
        try:
            sub = await sec.submissions(master["cik"])
            rec = sub.get("filings", {}).get("recent", {})
            filings = [{"form": f, "filed": d, "report_date": rd, "accession": a,
                        "url": f"https://www.sec.gov/Archives/edgar/data/{master['cik']}/{a.replace('-', '')}/{p}"}
                       for f, d, rd, a, p in zip(rec.get("form", []), rec.get("filingDate", []), rec.get("reportDate", []), rec.get("accessionNumber", []), rec.get("primaryDocument", []))
                       if f in {"10-K", "10-Q", "8-K", "10-K/A", "10-Q/A", "20-F", "6-K", "DEF 14A"}][:40]
            upd["company"] = {"name": sub.get("name"), "sic": sub.get("sic"), "sic_description": sub.get("sicDescription"), "fiscal_year_end": sub.get("fiscalYearEnd"),
                              "state_of_incorporation": sub.get("stateOfIncorporation"), "website": sub.get("website") or None, "exchanges": sub.get("exchanges"),
                              "business_address": (sub.get("addresses") or {}).get("business"), "source": "SEC EDGAR submissions"}
            upd["filings"] = filings
            facts = await sec.companyfacts(master["cik"])
            upd["statements_annual"] = statements(facts, True, 6)
            upd["statements_quarterly"] = statements(facts, False, 8)
            upd["shares_outstanding"] = shares_outstanding(facts)
            await db.instrument_master.update_one({"_id": inst_id}, {"$set": {"industry": sub.get("sicDescription")}})
            done.append("sec")
        except Exception as exc:
            errors["sec"] = redact(str(exc))
    fh = FinnhubResearch(db)
    if (await _ready(db, "finnhub"))[0]:
        for key, fn in (("profile", fh.profile), ("earnings", fh.earnings), ("earnings_calendar", fh.earnings_calendar)):
            try:
                upd[key] = await fn(t)
                done.append(key)
            except Exception as exc:
                errors[key] = redact(str(exc))
        if upd.get("profile", {}).get("finnhubIndustry"):
            await db.instrument_master.update_one({"_id": inst_id}, {"$set": {"sector": upd["profile"]["finnhubIndustry"]}})
        try:
            q = await FinnhubQuoteAdapter(db).quote(t)
            await db.quotes.update_one({"_id": inst_id}, {"$set": {**q, "provider": "finnhub", "symbol": t, "retrieved_at": now}}, upsert=True)
            done.append("quote")
        except Exception as exc:
            errors["quote"] = redact(str(exc))
    if upd.get("earnings"):  # keep every consensus vintage we observe; never overwrite earlier pre-release values
        for e in upd["earnings"]:
            await db.consensus_estimates.update_one({"instrument_id": inst_id, "source": "finnhub", "metric": "eps", "period": e.get("period"), "estimate": e.get("estimate")},
                                                    {"$setOnInsert": {"first_seen": now, **e}}, upsert=True)
    if inst["history"][0] != "alpha_vantage":  # catalog series collected by its own provider are never overwritten with another provider's closes
        errors["price_history"] = f"History is collected by the scheduled {inst['history'][0]} job; not replaced from another provider."
    elif not inst_id.startswith(("idx:", "ust:", "spr:", "fx:", "cmd:", "vol:", "cry:")):
        cfg = await db.provider_configs.find_one({"provider_id": "alpha_vantage"}) or {}
        used = await _sum(db, {"provider_id": "alpha_vantage", "occurred_at": {"$gte": day_start(now)}}, "units")
        if cfg.get("daily_request_limit", 0) - used > AV_RESERVE and (await _ready(db, "alpha_vantage"))[0]:
            try:
                rows = await AlphaVantageAdapter(db).daily(t)
                await _store_prices(db, inst, rows, "alpha_vantage")
                await db.collection_state.update_one({"_id": f"inst:{inst_id}"}, {"$set": {"provider": "alpha_vantage", "last_success": now, "last_error": None,
                                                                                          "last_date": rows[-1]["date"] if rows else None}}, upsert=True)
                done.append("price_history")
            except Exception as exc:
                errors["price_history"] = redact(str(exc))
        else:
            errors["price_history"] = f"Skipped: Alpha Vantage daily allowance reserved for market collection ({AV_RESERVE} kept free)"
    await db.asset_research.update_one({"_id": inst_id}, {"$set": {**upd, "last_errors": errors}}, upsert=True)
    await audit("asset_refreshed", owner["user_id"], {"instrument": inst_id, "done": done})
    return {"done": done, "errors": errors}


ETF_FIELDS = {"issuer": "text", "objective": "text", "underlying_index": "text", "inception_date": "date", "investment_style": "text", "geographic_mandate": "text",
              "aum_usd": "number", "expense_ratio_pct": "pct", "holdings_count": "int", "distribution_frequency": "text", "distribution_yield_pct": "pct",
              "sec_yield_pct": "pct", "nav": "number", "effective_duration_years": "number", "average_maturity_years": "number", "ytm_pct": "pct",
              "credit_quality": "text", "top_holding": "text", "sector_exposure": "text", "country_exposure": "text"}


class EtfEntry(BaseModel):
    field: str
    value: str = Field(min_length=1, max_length=300)
    source_name: str = Field(min_length=2, max_length=120)
    source_url: str = Field(min_length=4, max_length=500)
    effective_date: str
    definition: str = Field(default="", max_length=300)


def _validate_etf(e: EtfEntry):
    if e.field not in ETF_FIELDS:
        raise ValueError(f"Unknown field {e.field}")
    date.fromisoformat(e.effective_date)
    kind, v = ETF_FIELDS[e.field], e.value.strip()
    if kind in ("number", "pct", "int"):
        n = float(v.rstrip("%"))
        if kind == "pct" and not -100 <= n <= 100 or kind == "int" and n != int(n) or n < 0 and kind != "pct":
            raise ValueError(f"Invalid value for {e.field}")
        return int(n) if kind == "int" else n
    if kind == "date":
        return date.fromisoformat(v).isoformat()
    return v


async def _store_etf(inst_id, e: EtfEntry, value):
    await db.etf_manual.insert_one({"instrument_id": inst_id, **e.model_dump(), "value": value, "status": "owner_entered", "entered_at": utcnow()})


@router.post("/assets/{inst_id}/etf-data")
async def add_etf(inst_id: str, body: EtfEntry, owner: dict = Depends(require_owner)):
    await resolve(inst_id)
    try:
        v = _validate_etf(body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    await _store_etf(inst_id, body, v)
    return {"stored": 1}


@router.post("/assets/{inst_id}/etf-data/csv")
async def import_etf_csv(inst_id: str, csv_text: str = Body(..., embed=True, max_length=50000), owner: dict = Depends(require_owner)):
    await resolve(inst_id)
    rows, errors = list(csv.DictReader(io.StringIO(csv_text))), []
    valid = []
    for n, r in enumerate(rows, 2):
        try:
            e = EtfEntry(**{k: (r.get(k) or "").strip() for k in EtfEntry.model_fields})
            valid.append((e, _validate_etf(e)))
        except Exception as exc:
            errors.append(f"line {n}: {str(exc)[:120]}")
    if errors:
        raise HTTPException(status_code=422, detail={"errors": errors[:20], "note": "Nothing imported — fix all rows first"})
    for e, v in valid:
        await _store_etf(inst_id, e, v)
    return {"stored": len(valid)}


class Assumption(BaseModel):
    metric: str = Field(min_length=2, max_length=60)
    period: str = Field(min_length=2, max_length=20)
    value: float
    unit: str = Field(min_length=1, max_length=20)
    rationale: str = Field(default="", max_length=500)


@router.post("/assets/{inst_id}/assumptions")
async def add_assumption(inst_id: str, body: Assumption, owner: dict = Depends(require_owner)):
    await resolve(inst_id)
    await db.research_assumptions.insert_one({"instrument_id": inst_id, **body.model_dump(), "category": "owner_research_assumption", "created_at": utcnow(), "deleted_at": None})
    return {"stored": True}


# ---------------- Watchlists ----------------
class WatchlistIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    priority: Literal["high", "normal", "low"] = "normal"


class ItemIn(BaseModel):
    instrument_id: str
    tags: list[str] = Field(default_factory=list, max_length=10)
    note: str = Field(default="", max_length=1000)
    status: Literal["researching", "monitoring", "on_hold", "archived"] = "monitoring"


def _oid(i):
    try:
        return ObjectId(i)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Not found")


@router.get("/watchlists")
async def list_watchlists(owner: dict = Depends(require_owner)):
    lists = await db.watchlists.find({"deleted_at": None}).sort("created_at", 1).to_list(100)
    for wl in lists:
        for it in wl["items"]:
            try:
                inst = await resolve(it["instrument_id"])
            except HTTPException:
                continue
            row = await service.instrument_row(db, inst)
            it.update(name=inst["name"], symbol=inst["symbol"], asset_class=inst["group"], sector=inst.get("sector"), value=row["value"], last_date=row["last_date"],
                      status_data=row["status"], quote=row.get("quote"), change_1d=row["changes"].get("1D"))
            it["recent_news"] = await db.news_articles.count_documents({"tickers": inst["symbol"]})
            cal = ((await _research(it["instrument_id"])).get("earnings_calendar") or [])
            it["next_earnings"] = next((c for c in cal if c.get("date", "") >= date.today().isoformat()), None)
    return {"items": _j(lists)}


@router.post("/watchlists")
async def create_watchlist(body: WatchlistIn, owner: dict = Depends(require_owner)):
    res = await db.watchlists.insert_one({**body.model_dump(), "items": [], "created_at": utcnow(), "deleted_at": None})
    return {"id": str(res.inserted_id)}


@router.put("/watchlists/{wid}")
async def update_watchlist(wid: str, body: WatchlistIn, owner: dict = Depends(require_owner)):
    await db.watchlists.update_one({"_id": _oid(wid), "deleted_at": None}, {"$set": body.model_dump()})
    return {"ok": True}


@router.delete("/watchlists/{wid}")
async def delete_watchlist(wid: str, owner: dict = Depends(require_owner)):
    await db.watchlists.update_one({"_id": _oid(wid)}, {"$set": {"deleted_at": utcnow()}})
    return {"ok": True}


@router.post("/watchlists/{wid}/items")
async def add_item(wid: str, body: ItemIn, owner: dict = Depends(require_owner)):
    await resolve(body.instrument_id)
    res = await db.watchlists.update_one({"_id": _oid(wid), "deleted_at": None, "items.instrument_id": {"$ne": body.instrument_id}},
                                         {"$push": {"items": {**body.model_dump(), "added_at": utcnow()}}})
    if not res.modified_count:
        raise HTTPException(status_code=409, detail="Already in this watchlist")
    return {"ok": True}


@router.put("/watchlists/{wid}/items/{inst_id}")
async def update_item(wid: str, inst_id: str, body: ItemIn, owner: dict = Depends(require_owner)):
    await db.watchlists.update_one({"_id": _oid(wid), "items.instrument_id": inst_id},
                                   {"$set": {"items.$.tags": body.tags, "items.$.note": body.note, "items.$.status": body.status}})
    return {"ok": True}


@router.delete("/watchlists/{wid}/items/{inst_id}")
async def remove_item(wid: str, inst_id: str, owner: dict = Depends(require_owner)):
    await db.watchlists.update_one({"_id": _oid(wid)}, {"$pull": {"items": {"instrument_id": inst_id}}})
    return {"ok": True}


# ---------------- Model portfolios (hypothetical) ----------------
class Position(BaseModel):
    instrument_id: str
    target_weight: float = Field(ge=0, le=100)
    current_value: Optional[float] = Field(default=None, ge=0)


# Portfolio eligibility allowlist: (id prefix, kind) pairs with a supported price-return methodology. Everything else is rejected.
PORTFOLIO_ELIGIBLE = {("eq:", "equity"), ("etf:", "etf"), ("idx:", "index")}  # generic "other" (oth:) directory classes are never eligible


# Directory records must carry a positively identified security type (Finnhub classification); missing, generic or other types are rejected.
VERIFIED_TYPES = {"eq:": {"Common Stock", "ADR", "REIT"}, "etf:": {"ETP"}}


def kind_issue(inst: dict) -> Optional[str]:
    prefix = inst["id"].split(":", 1)[0] + ":"
    if inst.get("directory") and (prefix, inst.get("kind")) in PORTFOLIO_ELIGIBLE and inst.get("security_type") not in VERIFIED_TYPES.get(prefix, ()):
        return (f"{inst['name']} has {'no verified security type' if not inst.get('security_type') else 'security type ' + repr(inst['security_type'])} in the instrument "
                f"directory; only positively identified common stocks, ADRs, REITs and ETPs can be portfolio holdings or benchmarks.")
    if (prefix, inst.get("kind")) in PORTFOLIO_ELIGIBLE:
        return None
    what = ("a spot commodity price" if inst.get("kind") == "commodity" else "an unidentified 'other' directory security type" if prefix == "oth:"
            else f"a {inst.get('kind') or 'unknown'} series")
    return (f"{inst['name']} is {what}, not a supported security price — it cannot be a portfolio holding or performance benchmark "
            f"(supported: equities, ETFs incl. commodity ETFs, index exposure).")


US_MICS = {"XNYS", "XNAS", "ARCX", "BATS", "XASE", "IEXG"}  # NYSE-session venues; OTC and unknown venues are not verified


def nyse_issue(insts: list[dict]) -> Optional[str]:
    """Daily risk uses the NYSE session calendar, so every series must trade on US sessions: directory and catalog ETFs are US-listed; catalog indices only if US."""
    bad = [i["name"] for i in insts if not ((i["mic"] in US_MICS) if i.get("directory") else (i["id"].startswith("etf:") or i.get("country") == "United States"))]
    return (f"Daily risk metrics unavailable: {', '.join(bad)} trade(s) on non-US exchange sessions and no verified calendar for them is available; "
            "NYSE sessions are not applied to other markets.") if bad else None


def currency_issue(inst: dict, base: str) -> Optional[str]:
    if not inst.get("currency"):
        return f"{inst['name']}: currency unknown — performance not calculated."
    if inst["currency"] != base:
        return f"{inst['name']} is priced in {inst['currency']}, not {base}; no currency conversion is applied, so performance is not calculated."
    return None


async def _check_instruments(body):
    for iid in [p.instrument_id for p in body.positions] + ([body.benchmark_id] if body.benchmark_id else []):
        issue = kind_issue(await resolve(iid))
        if issue:
            raise HTTPException(422, issue)


def _check_weights(body):
    total = body.cash_weight + sum(p.target_weight for p in body.positions)
    if abs(total - 100) > 0.01:
        raise HTTPException(422, f"Target weights plus cash must equal 100% (currently {total:.2f}%)")
    ids = [p.instrument_id for p in body.positions]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Each instrument may appear only once")


class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    base_currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    initial_value: float = Field(gt=0, le=1e12)
    benchmark_id: Optional[str] = None
    cash_weight: float = Field(default=0, ge=0, le=100)
    positions: list[Position] = Field(default_factory=list, max_length=40)
    notes: str = Field(default="", max_length=2000)


@router.get("/portfolios")
async def list_portfolios(owner: dict = Depends(require_owner)):
    return {"items": _j(await db.model_portfolios.find({"deleted_at": None}).sort("created_at", 1).to_list(100))}


@router.post("/portfolios")
async def create_portfolio(body: PortfolioIn, owner: dict = Depends(require_owner)):
    _check_weights(body)
    await _check_instruments(body)
    res = await db.model_portfolios.insert_one({**body.model_dump(), "created_at": utcnow(), "deleted_at": None})
    return {"id": str(res.inserted_id)}


@router.put("/portfolios/{pid}")
async def update_portfolio(pid: str, body: PortfolioIn, owner: dict = Depends(require_owner)):
    _check_weights(body)
    await _check_instruments(body)
    await db.model_portfolios.update_one({"_id": _oid(pid), "deleted_at": None}, {"$set": {**body.model_dump(), "updated_at": utcnow()}})
    return {"ok": True}


@router.post("/portfolios/{pid}/duplicate")
async def duplicate_portfolio(pid: str, owner: dict = Depends(require_owner)):
    p = await db.model_portfolios.find_one({"_id": _oid(pid), "deleted_at": None})
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    p.pop("_id")
    res = await db.model_portfolios.insert_one({**p, "name": f"{p['name']} (copy)", "created_at": utcnow()})
    return {"id": str(res.inserted_id)}


@router.delete("/portfolios/{pid}")
async def delete_portfolio(pid: str, owner: dict = Depends(require_owner)):
    await db.model_portfolios.update_one({"_id": _oid(pid)}, {"$set": {"deleted_at": utcnow()}})
    return {"ok": True}


@router.get("/portfolios/{pid}/analytics")
async def portfolio_analytics(pid: str, owner: dict = Depends(require_owner)):
    p = await db.model_portfolios.find_one({"_id": _oid(pid), "deleted_at": None})
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    notes, merged = [], {}
    for x in p["positions"]:  # same instrument twice = one larger holding (meaning preserved); stored record untouched
        m = merged.setdefault(x["instrument_id"], {**x, "target_weight": 0, "current_value": 0})
        m["target_weight"] += x["target_weight"]
        m["current_value"] = None if m["current_value"] is None or x.get("current_value") is None else m["current_value"] + x["current_value"]
    if len(merged) < len(p["positions"]):
        notes.append("Duplicate positions of the same instrument are combined for analysis; edit the portfolio to consolidate them.")
    positions = list(merged.values())
    total_w = sum(x["target_weight"] for x in positions) + p["cash_weight"]
    insts = {x["instrument_id"]: await resolve(x["instrument_id"]) for x in positions}
    alloc: dict = {"asset_class": {}, "sector": {}, "country": {}, "currency": {}}
    for x in positions:
        i = insts[x["instrument_id"]]
        for k, v in (("asset_class", {"equities": "equity (index)", "sectors": "etf", "fixed_income": "fixed income"}.get(i["group"], i["group"])), ("sector", i.get("sector") or "Unclassified"), ("country", i.get("country") or "Unclassified"), ("currency", i.get("currency") or "Unclassified")):
            alloc[k][v] = alloc[k].get(v, 0) + x["target_weight"]
    if p["cash_weight"]:
        for k in alloc:
            alloc[k]["Cash"] = alloc[k].get("Cash", 0) + p["cash_weight"]
    cv = [x for x in positions if x.get("current_value") is not None]
    drift = None
    if cv and len(cv) == len(positions):
        tot = sum(x["current_value"] for x in cv) + p["initial_value"] * p["cash_weight"] / 100
        drift = [{"instrument_id": x["instrument_id"], "target": x["target_weight"], "current": x["current_value"] / tot * 100,
                  "deviation_pp": x["current_value"] / tot * 100 - x["target_weight"]} for x in cv]
    weights = sorted(positions, key=lambda x: -x["target_weight"])
    idx = [insts[k]["name"] for k in insts if insts[k]["kind"] in ("index", "commodity")]
    if idx:
        notes.append("Hypothetical index/commodity exposure (not a directly investable security): " + ", ".join(idx) + ".")
    out = {"total_weight": total_w, "complete": abs(total_w - 100) < 0.01, "allocation": alloc, "drift": drift,
           "largest": [{"instrument_id": x["instrument_id"], "name": insts[x["instrument_id"]]["name"], "weight": x["target_weight"]} for x in weights[:5]],
           "concentration_hhi": sum((x["target_weight"] / 100) ** 2 for x in positions),
           "look_through": "Direct exposure only — ETF look-through requires dated holdings data (not available on current plans).",
           "performance": None, "notes": notes, "data_notes": []}
    base = p.get("base_currency") or "USD"
    blockers = [m for m in ([kind_issue(i) for i in insts.values()] + [currency_issue(i, base) for i in insts.values()]) if m]
    if not out["complete"]:
        blockers.insert(0, f"Weights sum to {total_w:.2f}% — must equal 100% (not normalized automatically).")
    if blockers:
        out["performance_reason"] = " ".join(blockers)
        return _j(out)
    if not positions:
        out["performance"] = {"type": "Cash only — constant nominal value (no interest modeled)", "start": None, "end": None, "dates": [], "values": [],
                              "benchmark_values": None, "risk": {"observations": 0, "cumulative_return_pct": 0.0, "annualized_volatility_pct": 0.0, "max_drawdown_pct": 0.0},
                              "method": "100% cash held at constant nominal value; no historical interest income is assumed.", "benchmark_note": None, "data_notes": []}
        return _j(out)
    bad = await db.price_history.distinct("instrument_id", {"instrument_id": {"$in": list(insts) + ([p["benchmark_id"]] if p.get("benchmark_id") else [])},
                                                             "value": {"$lte": 0}})
    if bad:
        out["performance_reason"] = ("Zero or negative price observations in " + ", ".join(bad) +
                                     " — price returns are undefined, so performance is not calculated.")
        return _j(out)
    series = {k: await service.series_for(db, k) for k in insts}
    out["data_notes"] = [f"{insts[k]['name']}: {n}" for k, s in series.items() for n in s.notes]
    missing = [insts[k]["name"] for k, s in series.items() if len(s) < 2]
    if missing:
        out["performance_reason"] = "Insufficient history for: " + ", ".join(missing)
        return _j(out)
    bh = an.buy_and_hold(series, {x["instrument_id"]: x["target_weight"] for x in positions}, p["cash_weight"], p["initial_value"])
    if not bh or len(bh["dates"]) < 60:
        out["performance_reason"] = f"Insufficient History: {len(bh['dates']) if bh else 0} common observations (60 required)."
        return _j(out)
    bench_vals, bench_note = None, None
    if p.get("benchmark_id"):
        bi = await resolve(p["benchmark_id"])
        bench_note = kind_issue(bi) or currency_issue(bi, base)
        if not bench_note:
            bser = await service.series_for(db, p["benchmark_id"])
            out["data_notes"] += [f"{bi['name']} (benchmark): {n}" for n in bser.notes]
            bs = dict(bser)
            if all(d in bs for d in bh["dates"]):
                bench_vals = [bs[d] for d in bh["dates"]]
            else:
                bench_note = "Benchmark lacks observations on the portfolio's start, end or intermediate dates — relative metrics omitted."
        bench_note = bench_note and f"Benchmark: {bench_note}"
    rf = await service.series_for(db, "ust:3mo", bh["start"])
    rf_daily = sum(v for _, v in rf) / len(rf) / 100 / 252 if rf else None
    out["performance"] = {"type": "Hypothetical buy-and-hold simulation (no rebalancing, cash held at constant nominal value)", "start": bh["start"], "end": bh["end"],
                          "dates": bh["dates"], "values": bh["values"], "benchmark_values": bench_vals,
                          "risk": an.risk_metrics(bh["values"], bench_vals, rf_daily, dates=bh["dates"],
                                                  calendar_issue=nyse_issue(list(insts.values()) + ([bi] if bench_vals else []))),
                          "method": "Price returns (not total returns) on dates where every position has an observation (no fill). Risk uses only returns between "
                                    "consecutive sessions; annualization √252; Sharpe uses the average 3-month Treasury yield /252. Not actual realized performance.",
                          "benchmark_note": bench_note, "data_notes": out["data_notes"]}
    return _j(out)


class Scenario(BaseModel):
    shocks_by_asset_class: dict[str, float] = Field(default_factory=dict)
    shocks_by_position: dict[str, float] = Field(default_factory=dict)


@router.post("/portfolios/{pid}/scenario")
async def portfolio_scenario(pid: str, body: Scenario, owner: dict = Depends(require_owner)):
    p = await db.model_portfolios.find_one({"_id": _oid(pid), "deleted_at": None})
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    rows, total = [], 0.0
    for x in p["positions"]:
        i = await resolve(x["instrument_id"])
        shock = body.shocks_by_position.get(x["instrument_id"], body.shocks_by_asset_class.get(i["group"]))
        eff = x["target_weight"] * shock / 100 if shock is not None else None
        total += eff or 0
        rows.append({"instrument_id": x["instrument_id"], "name": i["name"], "weight": x["target_weight"], "assumed_return_pct": shock, "contribution_pp": eff})
    return {"rows": rows, "portfolio_effect_pct": total, "label": "Hypothetical arithmetic scenario from owner-entered assumptions — not a forecast.",
            "unassigned": [r["name"] for r in rows if r["assumed_return_pct"] is None]}


class BondIn(BaseModel):
    face: float = Field(gt=0, le=1e9)
    coupon_rate_pct: float = Field(ge=0, le=50)
    frequency: Literal[1, 2, 4, 12] = 2
    years_to_maturity: float = Field(gt=0, le=100)
    price: Optional[float] = Field(default=None, gt=0)
    ytm_pct: Optional[float] = Field(default=None, gt=-10, le=100)
    redemption: Optional[float] = Field(default=None, gt=0)
    issuer: str = ""
    rating: str = ""
    rating_source: str = ""


@router.post("/bonds/analyze")
async def analyze_bond(body: BondIn, owner: dict = Depends(require_owner)):
    if (body.price is None) == (body.ytm_pct is None):
        raise HTTPException(status_code=422, detail="Provide exactly one of price or yield")
    try:
        res = an.bond_analytics(body.face, body.coupon_rate_pct, body.frequency, body.years_to_maturity, body.price, body.ytm_pct, body.redemption)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    curve = await service.yields(db)
    bench = None
    if curve.get("latest"):
        months = body.years_to_maturity * 12
        pt = min(curve["latest"]["points"], key=lambda x: abs(x["months"] - months))
        if abs(pt["months"] - months) <= max(3, months * 0.1):
            bench = {"tenor": pt["label"], "yield_pct": pt["yield"], "date": curve["latest"]["date"], "spread_bp": (res["ytm_pct"] - pt["yield"]) * 100,
                     "note": "Simple maturity-matched spread vs nearest Treasury constant-maturity yield — not an option-adjusted spread."}
    return {**res, "benchmark": bench, "inputs": body.model_dump(), "label": "Hypothetical calculation from owner-entered terms"}
