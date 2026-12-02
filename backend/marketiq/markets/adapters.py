"""Market/macro provider adapters (shared retry, allowance and usage tracking via ProviderAdapter). Responses are validated before storage."""
import asyncio
import math
import os
import re
from datetime import UTC, date, datetime

from marketiq.providers.base import ProviderAdapter

SECRET_ENVS = ("FRED_API_KEY", "EODHD_API_KEY", "ALPHA_VANTAGE_API_KEY", "FINNHUB_API_KEY")


class ProviderDataError(Exception):
    pass


def redact(text: str) -> str:
    for env in SECRET_ENVS:
        if os.environ.get(env):
            text = text.replace(os.environ[env], "***")
    return re.sub(r"(api_key|api_token|apikey|token)=[^&\s]+", r"\1=***", text)[:300]


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _day(v: str) -> str | None:
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except ValueError:
        return None


class FredAdapter(ProviderAdapter):
    provider_id, base_url = "fred", "https://api.stlouisfed.org/fred"

    async def _get(self, path, params, op):
        await asyncio.sleep(0.7)  # stay well under FRED's 120 requests/minute
        r = await self.request(path, {**params, "api_key": os.environ["FRED_API_KEY"], "file_type": "json"}, op)
        if not r.is_success:
            raise ProviderDataError(f"FRED HTTP {r.status_code}")
        return r.json()

    async def observations(self, series_id: str, start: str) -> list[dict]:
        body = await self._get("/series/observations", {"series_id": series_id, "observation_start": start}, f"observations:{series_id}")
        out = []
        for o in body.get("observations", []):
            d, v = _day(o.get("date")), _num(o.get("value"))  # FRED uses "." for missing — skipped, never filled
            if d and v is not None:
                out.append({"date": d, "value": v, "realtime_start": _day(o.get("realtime_start"))})
        return out

    async def series_meta(self, series_id: str) -> dict:
        s = (await self._get("/series", {"series_id": series_id}, f"series:{series_id}"))["seriess"][0]
        rel = (await self._get("/series/release", {"series_id": series_id}, f"series_release:{series_id}")).get("releases") or [{}]
        return {"title": s["title"], "units": s["units"], "units_short": s["units_short"], "frequency": s["frequency"], "frequency_short": s["frequency_short"],
                "seasonal_adjustment": s["seasonal_adjustment"], "seasonal_adjustment_short": s["seasonal_adjustment_short"], "last_updated": s["last_updated"],
                "observation_start": s["observation_start"], "observation_end": s["observation_end"], "notes": (s.get("notes") or "")[:600],
                "release_id": rel[0].get("id"), "release_name": rel[0].get("name"), "release_link": rel[0].get("link")}

    async def release_dates(self, start: str, end: str) -> list[dict]:
        body = await self._get("/releases/dates", {"realtime_start": start, "realtime_end": end, "include_release_dates_with_no_data": "true",
                                                   "limit": 1000, "sort_order": "asc"}, "release_dates")
        return [{"release_id": x["release_id"], "release_name": x["release_name"], "date": _day(x["date"]),
                 "release_last_updated": x.get("release_last_updated")} for x in body.get("release_dates", []) if _day(x.get("date"))]


class EodhdAdapter(ProviderAdapter):
    provider_id, base_url, max_retries = "eodhd", "https://eodhd.com/api", 1

    async def eod(self, code: str, start: str) -> tuple[list[dict], str | None]:
        r = await self.request(f"/eod/{code}", {"api_token": os.environ["EODHD_API_KEY"], "fmt": "json", "from": start}, f"eod:{code}")
        if not r.is_success:
            raise ProviderDataError(f"EODHD HTTP {r.status_code}: {redact(r.text[:120])}")
        rows = r.json()
        if not isinstance(rows, list):
            raise ProviderDataError("EODHD unexpected response")
        warning = next((x.get("warning") for x in rows if isinstance(x, dict) and x.get("warning")), None)
        out = [{"date": _day(x.get("date")), "value": _num(x.get("close")), "adj_close": _num(x.get("adjusted_close"))}
               for x in rows if isinstance(x, dict)]
        return [x for x in out if x["date"] and x["value"] is not None and x["value"] > 0], warning


class AlphaVantageAdapter(ProviderAdapter):
    provider_id, base_url, max_retries = "alpha_vantage", "https://www.alphavantage.co", 0

    async def daily(self, symbol: str) -> list[dict]:
        await asyncio.sleep(2)  # free key: about one request per second
        r = await self.request("/query", {"function": "TIME_SERIES_DAILY", "symbol": symbol, "outputsize": "compact",
                                          "apikey": os.environ["ALPHA_VANTAGE_API_KEY"]}, f"daily:{symbol}")
        body = r.json() if r.is_success else {}
        series = body.get("Time Series (Daily)")
        if not series:
            raise ProviderDataError("Alpha Vantage: " + redact(str(body.get("Note") or body.get("Information") or body.get("Error Message") or r.status_code)))
        out = [{"date": _day(d), "value": _num(v.get("4. close"))} for d, v in series.items()]
        return [x for x in out if x["date"] and x["value"] is not None and x["value"] > 0]


class FinnhubQuoteAdapter(ProviderAdapter):
    provider_id, base_url, max_retries = "finnhub", "https://finnhub.io/api/v1", 1

    def default_headers(self):
        return {"X-Finnhub-Token": os.environ["FINNHUB_API_KEY"]}

    async def quote(self, symbol: str) -> dict:
        r = await self.request("/quote", {"symbol": symbol}, f"quote:{symbol}")
        if not r.is_success:
            raise ProviderDataError(f"Finnhub HTTP {r.status_code}")
        q = r.json()
        price, prev, ts = _num(q.get("c")), _num(q.get("pc")), q.get("t")
        if not price or not ts:
            raise ProviderDataError("Finnhub returned no quote")
        return {"price": price, "prev_close": prev, "as_of": datetime.fromtimestamp(int(ts), tz=UTC)}


class ImfAdapter(ProviderAdapter):
    provider_id, base_url, max_retries = "imf", "https://www.imf.org/external/datamapper/api/v1", 1

    async def indicator(self, code: str) -> dict:
        r = await self.request(f"/{code}", None, f"weo:{code}")
        if not r.is_success:
            raise ProviderDataError(f"IMF HTTP {r.status_code}")
        values = (r.json().get("values") or {}).get(code)
        if not isinstance(values, dict):
            raise ProviderDataError("IMF unexpected response")
        return {c: {int(y): _num(v) for y, v in years.items() if _num(v) is not None and str(y).isdigit()} for c, years in values.items()}
