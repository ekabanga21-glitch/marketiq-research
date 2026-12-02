"""Pure, tested calculations. Never forward-fill; return None when comparable observations are unavailable."""
from bisect import bisect_right
from datetime import date, timedelta

PERIOD_DAYS = {"1W": 7, "1M": 30, "3M": 91, "6M": 182, "1Y": 365, "3Y": 1095, "5Y": 1826}
PERIODS = ["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y"]
# How far before the target date a base observation may be, by frequency (beyond this the change is "unavailable").
TOLERANCE = {"D": 6, "W": 10, "M": 40, "Q": 100, "A": 380}
RATE_KINDS = {"yield", "spread"}


def target_date(period: str, last: date) -> date | None:
    if period == "YTD":
        return date(last.year, 1, 1) - timedelta(days=1)
    return last - timedelta(days=PERIOD_DAYS[period]) if period in PERIOD_DAYS else None


def base_obs(series: list[tuple[str, float]], period: str, freq: str = "D"):
    """series sorted ascending [(iso_date, value)]. Returns (base_date, base_value) or None."""
    if len(series) < 2:
        return None
    if period == "1D":
        if freq != "D" or (date.fromisoformat(series[-1][0]) - date.fromisoformat(series[-2][0])).days > 5:
            return None  # not a one-session change (lower frequency or a gap in stored observations)
        return series[-2]
    last = date.fromisoformat(series[-1][0])
    tgt = target_date(period, last)
    dates = [d for d, _ in series]
    i = bisect_right(dates, tgt.isoformat()) - 1
    if i < 0:
        return None  # history does not reach back to the period start
    d = date.fromisoformat(series[i][0])
    if (tgt - d).days > TOLERANCE.get(freq, 6):
        return None
    return series[i]


def change(series, period: str, kind: str, freq: str = "D") -> dict | None:
    b = base_obs(series, period, freq)
    if not b:
        return None
    last_d, last_v = series[-1]
    out = {"period": period, "base_date": b[0], "base_value": b[1], "last_date": last_d, "last_value": last_v, "abs": last_v - b[1]}
    if kind in RATE_KINDS:
        out["bp"] = round((last_v - b[1]) * 100, 1)  # yields/spreads: basis points, never a "return"
        out["pct"] = None
    else:
        out["pct"] = (last_v / b[1] - 1) * 100 if b[1] else None
    return out


def window(series, period: str, freq: str = "D", start: str | None = None, end: str | None = None):
    if start:
        return [(d, v) for d, v in series if d >= start and (not end or d <= end)]
    if period == "1D":
        return series[-2:]
    b = base_obs(series, period, freq)
    if not b:
        return None
    return [(d, v) for d, v in series if d >= b[0]]


def align(many: dict[str, list[tuple[str, float]]]):
    """Intersection of observation dates only (no forward-fill). Returns (dates, {id: values}, dropped_counts)."""
    common = set.intersection(*(set(d for d, _ in s) for s in many.values())) if many else set()
    dates = sorted(common)
    out = {k: [dict(s)[d] for d in dates] for k, s in many.items()}
    dropped = {k: len(s) - len(dates) for k, s in many.items()}
    return dates, out, dropped


def normalize(values: list[float]) -> list[float]:
    return [v / values[0] * 100 for v in values] if values and values[0] else []


def yoy(series: list[tuple[str, float]], freq: str) -> dict | None:
    """Year-over-year % change using the observation exactly 12 months / 4 quarters / 52 weeks earlier."""
    if not series:
        return None
    d, v = series[-1]
    last = date.fromisoformat(d)
    lookup = dict(series)
    if freq in ("M", "Q", "A"):
        prior = date(last.year - 1, last.month, last.day).isoformat()
    elif freq == "W":
        prior = (last - timedelta(weeks=52)).isoformat()
    else:
        return None
    pv = lookup.get(prior)
    if pv in (None, 0):
        return None
    return {"date": d, "prior_date": prior, "pct": (v / pv - 1) * 100}


def spread_series(a: list[tuple[str, float]], b: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """a − b on identical observation dates only, in percentage points."""
    bm = dict(b)
    return [(d, round(v - bm[d], 4)) for d, v in a if d in bm]


def surprise(actual: float | None, consensus: float | None, actual_unit: str | None, consensus_unit: str | None) -> float | None:
    if actual is None or consensus is None or not actual_unit or actual_unit != consensus_unit:
        return None
    return actual - consensus


def release_status(release_date: str, today: str, release_last_updated: str | None) -> str:
    if release_date > today:
        return "scheduled"
    if release_last_updated and release_last_updated[:10] >= release_date:
        return "released"
    return "unconfirmed"  # date passed but no evidence of publication — never assumed released
