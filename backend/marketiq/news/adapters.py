"""News provider adapters returning standardized raw items."""
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

from marketiq.providers.base import ProviderAdapter


@dataclass(frozen=True)
class Feed:
    id: str
    publisher: str
    url: str
    source_type: str
    region: str
    asset_classes: tuple[str, ...]


OFFICIAL_FEEDS = [
    Feed("fed_press", "Federal Reserve Board", "https://www.federalreserve.gov/feeds/press_all.xml", "central_bank", "United States", ("Fixed income", "Currencies")),
    Feed("ecb_press", "European Central Bank", "https://www.ecb.europa.eu/rss/press.html", "central_bank", "Euro area", ("Fixed income", "Currencies")),
    Feed("boe_news", "Bank of England", "https://www.bankofengland.co.uk/rss/news", "central_bank", "United Kingdom", ("Fixed income", "Currencies")),
    Feed("bls_latest", "U.S. Bureau of Labor Statistics", "https://www.bls.gov/feed/bls_latest.rss", "statistics_agency", "United States", ("Macroeconomics",)),
    Feed("sec_press", "U.S. Securities and Exchange Commission", "https://www.sec.gov/news/pressreleases.rss", "regulator", "United States", ("Equities",)),
]


@dataclass
class RawItem:
    provider_id: str
    provider_article_id: Optional[str]
    url: str
    headline: str
    description: str
    publisher: str
    author: Optional[str]
    published_at: datetime
    language: str
    region: str
    source_type: str
    asset_classes: list[str]
    tickers: list[str]
    feed_id: str


def _date(value: str | None) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _text(node, *names) -> Optional[str]:
    for name in names:
        found = node.find(name)
        if found is not None:
            return found.get("href") or (found.text or "").strip() or None
    return None


def parse_feed(xml_text: str, feed: Feed) -> list[RawItem]:
    root = ET.fromstring(xml_text)
    atom = "{http://www.w3.org/2005/Atom}"
    nodes = root.findall(".//item") or root.findall(f".//{atom}entry")
    items = []
    for n in nodes:
        link = _text(n, "link", f"{atom}link")
        title = _text(n, "title", f"{atom}title")
        published = _date(_text(n, "pubDate", "{http://purl.org/dc/elements/1.1/}date", f"{atom}updated", f"{atom}published"))
        if not (link and title and published):
            continue
        guid = _text(n, "guid", f"{atom}id")
        items.append(RawItem("official_rss", f"{feed.id}:{guid}" if guid else None, link, title, _text(n, "description", f"{atom}summary") or "",
                             feed.publisher, _text(n, "author", "{http://purl.org/dc/elements/1.1/}creator"), published, "en",
                             feed.region, feed.source_type, list(feed.asset_classes), [], feed.id))
    return items


class RssAdapter(ProviderAdapter):
    provider_id = "official_rss"

    def default_headers(self) -> dict[str, str]:
        # Official sites (SEC) require a declared User-Agent with contact details.
        return {"User-Agent": os.environ.get("SEC_USER_AGENT") or f"MarketIQ private research {os.environ['OWNER_EMAIL'].split(',')[0]}"}

    async def fetch(self, feed: Feed, cache_headers: dict) -> tuple[list[RawItem], dict, int]:
        response = await self.request(feed.url, operation=f"rss:{feed.id}", headers=cache_headers)
        if response.status_code == 304:
            return [], cache_headers, 304
        response.raise_for_status()
        new_cache = {k: v for k, v in (("If-None-Match", response.headers.get("etag")), ("If-Modified-Since", response.headers.get("last-modified"))) if v}
        return parse_feed(response.text, feed), new_cache, response.status_code


class FinnhubNewsAdapter(ProviderAdapter):
    provider_id = "finnhub"
    base_url = "https://finnhub.io/api/v1"

    def default_headers(self) -> dict[str, str]:
        return {"X-Finnhub-Token": os.environ["FINNHUB_API_KEY"]}

    async def fetch(self, min_id: int) -> list[RawItem]:
        data = await self.get_json("/news", {"category": "general", "minId": min_id}, operation="news:general")
        return [RawItem("finnhub", str(d["id"]), d["url"], d.get("headline", ""), d.get("summary", ""), d.get("source") or "Unknown",
                        None, datetime.fromtimestamp(d["datetime"], tz=timezone.utc), "en", "Unknown", "news_publisher", [],
                        [t for t in (d.get("related") or "").split(",") if t], "finnhub_general")
                for d in data if d.get("url") and d.get("headline") and d.get("datetime")]
