"""OpenAI provider settings: model, verified prices and spending limits are owner-editable server-side settings.

Paid requests require an explicit owner approval bound to the exact model, prices and limits shown at approval time.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

AI_ACTIVATION_PHASE = 3

# Pre-filled from https://developers.openai.com/api/docs/pricing (checked 2026-12-02). Editable; re-verify before approving.
DEFAULT_SETTINGS = {
    "model": "gpt-5.4-mini",
    "input_per_million_usd": 0.75,
    "cached_input_per_million_usd": 0.075,
    "output_per_million_usd": 4.50,
    "pricing_source": "https://developers.openai.com/api/docs/pricing",
    "pricing_verified_on": "2026-12-02",
    "daily_budget_usd": 0.25,
    "monthly_budget_usd": 5.0,
    "event_max_output_tokens": 3000,
    "theme_max_output_tokens": 6000,
    "timeout_seconds": 90,
    "max_retries": 2,
    "reasoning_effort": "low",
    "auto_analysis": False,
    "approved_at": None,
    "approved_snapshot": None,
}
APPROVAL_FIELDS = ("model", "input_per_million_usd", "cached_input_per_million_usd", "output_per_million_usd",
                   "daily_budget_usd", "monthly_budget_usd", "event_max_output_tokens", "theme_max_output_tokens")


class AISettingsUpdate(BaseModel):
    model: Optional[str] = Field(default=None, min_length=3, max_length=80, pattern=r"^[A-Za-z0-9._\-]+$")
    input_per_million_usd: Optional[float] = Field(default=None, gt=0, le=100)
    cached_input_per_million_usd: Optional[float] = Field(default=None, ge=0, le=100)
    output_per_million_usd: Optional[float] = Field(default=None, gt=0, le=400)
    pricing_verified_on: Optional[str] = Field(default=None, max_length=20)
    daily_budget_usd: Optional[float] = Field(default=None, ge=0, le=5)
    monthly_budget_usd: Optional[float] = Field(default=None, ge=0, le=30)
    event_max_output_tokens: Optional[int] = Field(default=None, ge=500, le=8000)
    theme_max_output_tokens: Optional[int] = Field(default=None, ge=1000, le=12000)
    timeout_seconds: Optional[int] = Field(default=None, ge=15, le=180)
    max_retries: Optional[int] = Field(default=None, ge=0, le=3)
    reasoning_effort: Optional[Literal["none", "minimal", "low", "medium"]] = None


async def get_ai_settings(database) -> dict:
    doc = await database.ai_settings.find_one({"_id": "openai"}) or {}
    s = {**DEFAULT_SETTINGS, **{k: v for k, v in doc.items() if k in DEFAULT_SETTINGS}}
    s["approved"] = bool(s["approved_at"]) and s["approved_snapshot"] == {k: s[k] for k in APPROVAL_FIELDS}
    return s


def cost_usd(settings: dict, input_tokens: int, output_tokens: int, cached_tokens: int = 0) -> float:
    fresh = max(input_tokens - cached_tokens, 0)
    return round((fresh * settings["input_per_million_usd"] + cached_tokens * settings["cached_input_per_million_usd"]
                  + output_tokens * settings["output_per_million_usd"]) / 1e6, 6)
