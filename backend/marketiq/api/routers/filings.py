"""Phase 6 Corporate Filings: on-demand SEC filing discovery, bounded document retrieval, text reader and search (owner-only)."""
import hashlib
import re
from html.parser import HTMLParser

from fastapi import APIRouter, Depends, HTTPException

from marketiq.api.routers.research import _j, resolve
from marketiq.auth.owner import require_owner, require_true_owner
from marketiq.core.db import db
from marketiq.core.models import utcnow
from marketiq.research.sources import SecAdapter, sec_user_agent

router = APIRouter()

FORMS = {"10-K", "10-Q", "8-K", "10-K/A", "10-Q/A", "20-F", "20-F/A", "6-K"}
DOC_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(htm|html|txt)$")
ACC_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")
MAX_BYTES, MAX_CHARS, PAGE = 12_000_000, 2_500_000, 20_000
ARCHIVE = "https://www.sec.gov/Archives/edgar/data"


class _Text(HTMLParser):
    """HTML -> plain text. Scripts, styles and hidden XBRL headers are discarded; nothing from the document is ever executed or rendered as HTML."""
    SKIP = {"script", "style", "head", "title", "noscript", "ix:header", "object", "embed", "iframe", "svg"}
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag in self.BLOCK or tag == "td":
            self.out.append("\n" if tag in self.BLOCK else " ")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(raw: str) -> str:
    p = _Text()
    p.feed(raw)
    text = "".join(p.out).replace("\xa0", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


ITEM_RE = re.compile(r"(?im)^[ \t]*item[ \t]+(\d{1,2}[a-c]?(?:\.\d{2})?)[ \t]*[.:\-\u2014\u2013]?[ \t]*([^\n]{0,90})$")


def detect_sections(text: str) -> list[dict]:
    """Best-effort 'Item N' headings; table-of-contents runs (headings packed within 400 chars) are ignored."""
    m = list(ITEM_RE.finditer(text))
    out, seen = [], set()
    for i, x in enumerate(m):
        nxt = m[i + 1].start() if i + 1 < len(m) else len(text)
        key = x.group(1).upper()
        if nxt - x.end() < 400 or key in seen:
            continue
        seen.add(key)
        out.append({"item": f"Item {key}", "title": x.group(2).strip()[:90], "offset": x.start()})
    return out


async def filing_or_404(acc: str) -> dict:
    if not ACC_RE.match(acc):
        raise HTTPException(404, "Filing not found")
    return await db.sec_filings.find_one({"_id": acc}) or _nf()


def _nf():
    raise HTTPException(404, "Filing not found")


@router.post("/filings/discover/{inst_id}")
async def discover(inst_id: str, owner: dict = Depends(require_true_owner)):
    inst = await resolve(inst_id)
    master = await db.instrument_master.find_one({"_id": inst_id}) or {}
    if not master.get("cik"):
        raise HTTPException(422, "No SEC CIK mapping for this instrument (non-SEC issuer or not in the SEC directory)")
    cik = int(master["cik"])
    sub = await SecAdapter(db, await sec_user_agent(db)).submissions(cik)
    rec = sub.get("filings", {}).get("recent", {})
    now, new = utcnow(), 0
    rows = zip(rec.get("form", []), rec.get("filingDate", []), rec.get("reportDate", []), rec.get("accessionNumber", []), rec.get("primaryDocument", []))
    for form, filed, rd, acc, doc in list(rows)[:400]:
        if form not in FORMS:
            continue
        r = await db.sec_filings.update_one({"_id": acc}, {"$setOnInsert": {  # original and amended filings are separate, never replaced
            "cik": cik, "instrument_id": inst_id, "company": sub.get("name") or inst["name"], "form": form, "is_amendment": form.endswith("/A"),
            "filed": filed, "report_date": rd or None, "primary_document": doc,
            "url": f"{ARCHIVE}/{cik}/{acc.replace('-', '')}/{doc}", "discovered_at": now}}, upsert=True)
        new += 1 if r.upserted_id else 0
    await db.sec_filings.update_many({"instrument_id": inst_id}, {"$set": {"last_checked_at": now}})
    return {"new": new, "checked_at": now.isoformat()}


@router.get("/filings")
async def list_filings(instrument_id: str, form: str = "", owner: dict = Depends(require_owner)):
    f = {"instrument_id": instrument_id, **({"form": form} if form else {})}
    rows = await db.sec_filings.find(f).sort([("filed", -1), ("_id", -1)]).to_list(300)
    docs = {d["_id"]: d for d in await db.filing_documents.find({"accession": {"$in": [r["_id"] for r in rows]}}, {"text": 0}).to_list(1000)}
    for r in rows:
        r["accession"] = r["_id"]
        r["retrieved"] = [{"key": k, "document": d["document"], "retrieved_at": d["retrieved_at"]} for k, d in docs.items() if d["accession"] == r["_id"]]
    return {"items": _j(rows), "cik_mapped": bool((await db.instrument_master.find_one({"_id": instrument_id}) or {}).get("cik"))}


@router.post("/filings/{acc}/index")
async def filing_index(acc: str, owner: dict = Depends(require_true_owner)):
    f = await filing_or_404(acc)
    if f.get("documents") is None:
        r = await SecAdapter(db, await sec_user_agent(db)).request(f"{ARCHIVE}/{f['cik']}/{acc.replace('-', '')}/index.json", None, "filing_index")
        if not r.is_success:
            raise HTTPException(502, f"SEC index unavailable (HTTP {r.status_code})")
        items = [{"name": i["name"], "type": i.get("type"), "size": i.get("size")} for i in r.json().get("directory", {}).get("item", [])
                 if DOC_RE.match(i.get("name", ""))]
        await db.sec_filings.update_one({"_id": acc}, {"$set": {"documents": items[:60]}})
        f["documents"] = items[:60]
    return {"documents": f["documents"], "primary_document": f["primary_document"]}


@router.post("/filings/{acc}/retrieve")
async def retrieve(acc: str, document: str = "", owner: dict = Depends(require_true_owner)):
    f = await filing_or_404(acc)
    doc = document or f["primary_document"]
    if not DOC_RE.match(doc) or (doc != f["primary_document"] and doc not in {d["name"] for d in f.get("documents") or []}):
        raise HTTPException(422, "Document must be the filing's primary document or listed in its SEC index")
    key = acc if doc == f["primary_document"] else f"{acc}::{doc}"
    cached = await db.filing_documents.find_one({"_id": key}, {"text": 0})
    if cached:
        return _j({**cached, "cached": True})
    url = f"{ARCHIVE}/{f['cik']}/{acc.replace('-', '')}/{doc}"
    r = await SecAdapter(db, await sec_user_agent(db)).request(url, None, "filing_document")
    if not r.is_success:
        raise HTTPException(502, f"SEC document unavailable (HTTP {r.status_code})")
    if len(r.content) > MAX_BYTES:
        raise HTTPException(413, f"Document exceeds the {MAX_BYTES // 1_000_000} MB parsing limit - use the original SEC link")
    raw = r.content.decode(r.encoding or "utf-8", errors="replace")
    text = html_to_text(raw) if doc.endswith(("htm", "html")) else raw
    truncated = len(text) > MAX_CHARS
    text = text[:MAX_CHARS]
    rec = {"_id": key, "accession": acc, "document": doc, "url": url, "text": text, "version": hashlib.sha256(text.encode()).hexdigest()[:16], "chars": len(text), "truncated": truncated,
           "sections": detect_sections(text), "section_method": "Automatic 'Item' heading detection (best-effort; verify against the original)",
           "retrieved_at": utcnow(), "bytes": len(r.content)}
    await db.filing_documents.replace_one({"_id": key}, rec, upsert=True)
    rec.pop("text")
    return _j({**rec, "cached": False})


async def doc_or_404(key: str) -> dict:
    return await db.filing_documents.find_one({"_id": key}) or _nf()


@router.get("/filings/doc/{key}")
async def read(key: str, offset: int = 0, owner: dict = Depends(require_owner)):
    d = await doc_or_404(key)
    offset = max(0, min(offset, d["chars"]))
    f = await db.sec_filings.find_one({"_id": d["accession"]}) or {}
    return _j({"key": key, "accession": d["accession"], "document": d["document"], "url": d["url"], "company": f.get("company"), "form": f.get("form"),
               "filed": f.get("filed"), "chars": d["chars"], "truncated": d["truncated"], "sections": d["sections"], "section_method": d["section_method"],
               "offset": offset, "text": d["text"][offset:offset + PAGE], "retrieved_at": d["retrieved_at"],
               "version": d.get("version") or hashlib.sha256(d["text"].encode()).hexdigest()[:16]})


@router.get("/filings/doc/{key}/search")
async def search(key: str, q: str, owner: dict = Depends(require_owner)):
    q = q.strip()[:100]
    if len(q) < 2:
        raise HTTPException(422, "Search term too short")
    d = await doc_or_404(key)
    hits = []
    for m in re.finditer(re.escape(q), d["text"], re.IGNORECASE):
        s = max(0, m.start() - 200)
        hits.append({"offset": m.start(), "excerpt": d["text"][s:m.end() + 200]})
        if len(hits) >= 50:
            break
    return {"query": q, "hits": hits, "limited": len(hits) >= 50}
