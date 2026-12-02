"""Owner preferences: defaults and validated update model."""
from typing import Literal, Optional
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator

DEFAULT_PREFERENCES = {
    "time_zone": "America/New_York",
    "theme": "dark",
    "number_locale": "en-US",
    "ai_key_mode": "emergent_universal",
    "news_collection_interval_minutes": 30,
    "daily_ai_limit": 150,
    "monthly_budget_usd": 30.0,
    "budget_warning_pct": 80,
    "demo_mode": False,
    "sidebar_collapsed": False,
}

_TIMEZONES = available_timezones()
MONTHLY_BUDGET_CAP_USD = 30.0  # owner-approved operating budget ceiling


class PreferencesUpdate(BaseModel):
    time_zone: Optional[str] = None
    theme: Optional[Literal["dark", "light"]] = None
    number_locale: Optional[Literal["en-US", "en-GB", "de-DE", "fr-FR"]] = None
    ai_key_mode: Optional[Literal["emergent_universal", "own_openai"]] = None
    news_collection_interval_minutes: Optional[int] = Field(default=None, ge=15, le=1440)
    daily_ai_limit: Optional[int] = Field(default=None, ge=0, le=2000)
    monthly_budget_usd: Optional[float] = Field(default=None, ge=0, le=MONTHLY_BUDGET_CAP_USD)
    budget_warning_pct: Optional[int] = Field(default=None, ge=50, le=100)
    demo_mode: Optional[bool] = None
    sidebar_collapsed: Optional[bool] = None

    @field_validator("time_zone")
    @classmethod
    def valid_zone(cls, v):
        if v is not None and v not in _TIMEZONES:
            raise ValueError("Unknown IANA time zone")
        return v
