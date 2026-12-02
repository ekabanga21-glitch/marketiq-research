"""Scheduled market hours from exchange calendars (exchange_calendars, no paid API).

Status is derived from published schedules — it is not verified against live exchange feeds.
Add an exchange by appending a MarketDefinition.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Optional

import exchange_calendars as xc
import pandas as pd

CALENDAR_LIB_VERSION = xc.__version__


@dataclass(frozen=True)
class MarketDefinition:
    id: str
    name: str
    short: str
    exchange: str
    mic: str
    regular_labels: tuple[str, str] = ("Regular session", "Regular session")
    pre: tuple[tuple[str, timedelta], ...] = ()   # (label, starts this long before open)
    post: tuple[tuple[str, timedelta], ...] = ()  # (label, ends this long after close)
    notes: str = ""


MARKETS: list[MarketDefinition] = [
    MarketDefinition(
        id="new_york", name="New York", short="NYC", exchange="NYSE", mic="XNYS",
        pre=(("Pre-market", timedelta(hours=5, minutes=30)),), post=(("After-hours", timedelta(hours=4)),),
        notes="Regular 09:30–16:00 ET; extended hours 04:00–09:30 and 16:00–20:00 ET (scheduled, venue-dependent).",
    ),
    MarketDefinition(
        id="london", name="London", short="LON", exchange="LSE", mic="XLON", regular_labels=("Continuous trading", "Continuous trading"),
        pre=(("Opening auction", timedelta(minutes=10)),), post=(("Closing auction", timedelta(minutes=5)),),
        notes="Continuous trading 08:00–16:30 UK time; auctions shown as scheduled.",
    ),
    MarketDefinition(
        id="frankfurt", name="Frankfurt", short="FRA", exchange="Xetra (Deutsche Börse)", mic="XETR",
        regular_labels=("Continuous trading", "Continuous trading"),
        pre=(("Opening auction", timedelta(minutes=10)),), post=(("Closing auction", timedelta(minutes=5)),),
        notes="Xetra continuous trading 09:00–17:30 CET/CEST; auctions shown as scheduled.",
    ),
    MarketDefinition(
        id="tokyo", name="Tokyo", short="TYO", exchange="TSE (JPX)", mic="XTKS", regular_labels=("Morning session", "Afternoon session"),
        notes="Morning 09:00–11:30, lunch break, afternoon 12:30–15:30 JST.",
    ),
    MarketDefinition(
        id="hong_kong", name="Hong Kong", short="HKG", exchange="HKEX", mic="XHKG", regular_labels=("Morning session", "Afternoon session"),
        pre=(("Pre-opening session", timedelta(minutes=30)),), post=(("Closing auction session", timedelta(minutes=10)),),
        notes="Morning 09:30–12:00, lunch break, afternoon 13:00–16:00 HKT; half-days on Christmas, New Year and Lunar New Year eves.",
    ),
    MarketDefinition(
        id="shanghai", name="Shanghai", short="SHA", exchange="SSE", mic="XSHG", regular_labels=("Morning session", "Afternoon session"),
        pre=(("Opening call auction", timedelta(minutes=15)),),
        notes="Morning 09:30–11:30, lunch break, afternoon 13:00–15:00 CST (closing call auction 14:57–15:00). Holidays are published yearly by the exchange.",
    ),
]


@dataclass
class Segment:
    label: str
    kind: str  # open | extended | break
    start: pd.Timestamp
    end: pd.Timestamp


@lru_cache(maxsize=None)
def calendar(mic: str):
    return xc.get_calendar(mic)


def _holiday_name(cal, day: pd.Timestamp) -> Optional[str]:
    names = cal.regular_holidays.holidays(day, day, return_name=True)
    return str(names.iloc[0]) if len(names) else None


def _segments(defn: MarketDefinition, cal, session: pd.Timestamp) -> list[Segment]:
    o, c = cal.session_open(session), cal.session_close(session)
    bs, be = cal.session_break_start(session), cal.session_break_end(session)
    segs = [Segment(label, "extended", o - before, o) for label, before in defn.pre]
    if pd.notna(bs):
        segs += [Segment(defn.regular_labels[0], "open", o, bs), Segment("Lunch break", "break", bs, be),
                 Segment(defn.regular_labels[1], "open", be, c)]
    else:
        segs.append(Segment(defn.regular_labels[0], "open", o, c))
    segs += [Segment(label, "extended", c, c + after) for label, after in defn.post]
    return segs


def _iso(ts) -> Optional[str]:
    return None if ts is None or pd.isna(ts) else pd.Timestamp(ts).tz_convert("UTC").isoformat()


def market_status(defn: MarketDefinition, now: datetime) -> dict:
    cal = calendar(defn.mic)
    now_ts = pd.Timestamp(now).tz_convert("UTC")
    local = now_ts.tz_convert(cal.tz)
    today = pd.Timestamp(local.date())
    base = {"id": defn.id, "name": defn.name, "short": defn.short, "exchange": defn.exchange, "mic": defn.mic,
            "timezone": str(cal.tz), "notes": defn.notes}
    if today > cal.last_session:
        return {**base, "status": "unavailable", "status_label": "Schedule unavailable", "session_label": None,
                "closed_reason": "Exchange calendar not yet published for this date", "early_close": False,
                "regular_open": None, "regular_close": None, "next_event": None}
    is_session = cal.is_session(today)
    segs = _segments(defn, cal, today) if is_session else []
    current = next((s for s in segs if s.start <= now_ts < s.end), None)

    if current and current.kind == "open":
        regular_close = cal.session_close(today)
        next_event = {"type": "close" if current.end == regular_close else "break", "at": _iso(current.end)}
    elif current and current.kind == "break":
        next_event = {"type": "open", "at": _iso(current.end)}
    else:
        future = [s.start for s in segs if s.kind == "open" and s.start > now_ts]
        if future:
            next_event = {"type": "open", "at": _iso(future[0])}
        elif today < cal.last_session:
            next_event = {"type": "open", "at": _iso(cal.next_open(now_ts.floor("min")))}
        else:
            next_event = None  # next session falls beyond the published calendar

    if current:
        status = current.kind
        status_label = "Open" if current.kind == "open" else "Closed"
        closed_reason = None
    else:
        status, status_label = "closed", "Closed"
        if is_session:
            closed_reason = "Outside trading hours"
        elif local.weekday() >= 5:
            closed_reason = "Weekend"
        else:
            closed_reason = f"Holiday: {_holiday_name(cal, today) or 'exchange closed'}"

    early_close = bool(is_session and today in cal.early_closes)
    return {
        **base, "status": status, "status_label": status_label, "session_label": current.label if current else None,
        "closed_reason": closed_reason, "early_close": early_close,
        "regular_open": _iso(cal.session_open(today)) if is_session else None,
        "regular_close": _iso(cal.session_close(today)) if is_session else None,
        "next_event": next_event,
    }


def all_markets(now: datetime) -> dict:
    return {
        "markets": [market_status(m, now) for m in MARKETS],
        "computed_at": pd.Timestamp(now).tz_convert("UTC").isoformat(),
        "basis": "scheduled",
        "source": f"exchange_calendars {CALENDAR_LIB_VERSION} (published exchange schedules)",
        "disclaimer": "Scheduled status from exchange calendars — not verified real-time exchange status. Unscheduled halts or closures are not reflected.",
    }
