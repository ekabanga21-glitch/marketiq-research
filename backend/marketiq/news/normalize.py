"""Normalization, hashing and headline similarity for news deduplication."""
import hashlib
import html
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|cmpid|ocid)")
_TAGS = re.compile(r"<[^>]+>")
_WORD = re.compile(r"[a-z0-9$%.]+")
STOPWORDS = set("a an the of to in on for and or by with at from as is are was were be its it this that new says said after over into amid will".split())


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False) if not _TRACKING.match(k.lower())]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", parts.netloc.lower().removeprefix("www."), path, urlencode(sorted(query)), ""))


def clean_text(value: str | None, limit: int = 1000) -> str:
    # Untrusted provider text: strip markup, keep plain text only.
    text = html.unescape(_TAGS.sub(" ", value or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def tokens(headline: str) -> set[str]:
    return {w.strip(".") for w in _WORD.findall(headline.lower()) if w.strip(".") and w not in STOPWORDS and len(w) > 1}


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def content_hash(headline: str, description: str) -> str:
    basis = " ".join(sorted(tokens(headline))) + "|" + clean_text(description, 300).lower()
    return hashlib.sha256(basis.encode()).hexdigest()
