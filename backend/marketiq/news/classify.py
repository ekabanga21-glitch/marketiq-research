"""Transparent rule-based news classification (Phase 2). Not a judgement of truth or market impact."""
import re
from datetime import datetime, timedelta

QUALITY_ORDER = ["material", "emerging", "contextual", "noise", "unclassified"]
QUALITY_LABELS = {"material": "Material development", "emerging": "Emerging development", "contextual": "Contextual information",
                  "noise": "Potential market noise", "unclassified": "Unclassified"}

CATEGORIES = [
    ("monetary_policy", r"\b(fomc|federal open market committee|discount rate|monetary policy committee|governing council|monetary policy|policy rate|interest rates?|federal funds|rate decision|bank rate|deposit facility|quantitative)\b"),
    ("economic_release", r"\b(cpi|consumer price|inflation|employment situation|payrolls?|unemployment|gdp|pmi|retail sales|producer price|ppi|jolts|industrial production|wages?)\b"),
    ("earnings", r"\b(earnings|quarterly results|eps|net income|revenue|profit)\b"),
    ("guidance", r"\b(guidance|outlook|forecasts?|raises? (its )?(full-year|annual)|cuts? (its )?(full-year|annual))\b"),
    ("regulatory", r"\b(sec charges|charges|enforcement|settle(s|d|ment)?|penalt(y|ies)|fine[sd]?|sanction|rule|regulat\w*|approv\w*|supervis\w*|stress test)\b"),
    ("m_and_a", r"\b(acquir\w*|merger|takeover|buyout|to buy|deal to)\b"),
    ("corporate_action", r"\b(dividend|buyback|repurchase|stock split|ipo|offering)\b"),
    ("speech", r"\b(speech|remarks|testimony|speaks|interview|conference)\b"),
]
OPINION = re.compile(r"\b(opinion|column|commentary|analysis|why |should you|what .* means|could|might|explainer)\b", re.I)
UNCONFIRMED = re.compile(r"\b(reportedly|sources say|people familiar|rumou?r|considering|weighs|in talks|exploring)\b", re.I)
UPDATE = re.compile(r"\b(update[sd]?|revis\w+|correct\w+|raises|lowers|cuts|amend\w*)\b", re.I)
FINANCIAL = re.compile(r"\b(market|stocks?|shares|bonds?|yields?|dollar|euro|oil|gold|bank|credit|treasur\w*|investors?|economy|trade|tariffs?)\b", re.I)
OFFICIAL_CATEGORIES = {"monetary_policy", "economic_release", "regulatory"}
HARD_CATEGORIES = {"earnings", "guidance", "m_and_a", "corporate_action", "regulatory", "monetary_policy", "economic_release"}


def event_category(text: str) -> str:
    low = text.lower()
    return next((name for name, pattern in CATEGORIES if re.search(pattern, low)), "other")


def content_type(source_type: str, text: str) -> str:
    if source_type in ("central_bank", "statistics_agency", "regulator"):
        return "official_announcement"
    if OPINION.search(text):
        return "opinion_commentary"
    if UNCONFIRMED.search(text):
        return "unconfirmed_report"
    return "reported_development" if source_type == "news_publisher" else "unknown"


def classify(*, headline: str, description: str, source_type: str, published_at: datetime, collected_at: datetime,
             relation: str, corroborating_sources: int) -> dict:
    text = f"{headline} {description}"
    category = event_category(text)
    ctype = content_type(source_type, text)
    reasons = [f"Source type: {source_type.replace('_', ' ')}", f"Content type: {ctype.replace('_', ' ')}",
               f"Event category (keyword rules): {category.replace('_', ' ')}"]

    if relation == "duplicate":
        quality = "noise"
        reasons.append("Redundant: same content already stored from another link")
    elif ctype == "official_announcement" and category in OFFICIAL_CATEGORIES:
        quality = "material"
        reasons.append("Official release in a high-priority category")
    elif ctype == "official_announcement":
        quality = "contextual"
        reasons.append("Official publication outside the high-priority categories (e.g. speech, notice)")
    elif ctype == "opinion_commentary":
        quality = "contextual" if category != "other" else "noise"
        reasons.append("Opinion/commentary rather than a new development")
    elif ctype == "unconfirmed_report":
        quality = "emerging" if category in HARD_CATEGORIES else "noise"
        reasons.append("Unconfirmed claim — awaiting official confirmation")
    elif category in HARD_CATEGORIES:
        quality = "material" if corroborating_sources >= 1 or source_type == "news_publisher" else "emerging"
        reasons.append("Reported development in a high-priority category")
    elif FINANCIAL.search(text):
        quality = "contextual"
        reasons.append("General financial relevance (keyword match)")
    else:
        quality = "unclassified"
        reasons.append("No rule matched with confidence")

    if relation == "update":
        reasons.append("Appears to update an existing event")
    if corroborating_sources:
        reasons.append(f"Reported by {corroborating_sources + 1} independent sources")
    if collected_at - published_at > timedelta(days=7):
        reasons.append("Older than 7 days when collected (freshness reduced)")
        if quality in ("material", "emerging"):
            quality = "contextual"
    return {"quality": quality, "quality_reasons": reasons, "category": category, "content_type": ctype}
