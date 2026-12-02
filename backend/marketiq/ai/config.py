"""AI engine configuration. Inactive until Phase 3: no model is selected and no request can be sent.

Model choice, pricing and keys are server-side settings so application logic never depends on a vendor/model.
"""
import os
from dataclasses import dataclass
from typing import Optional

AI_ACTIVATION_PHASE = 3
TIERS = ("standard", "advanced")


@dataclass(frozen=True)
class ModelPrice:
    input_per_million_usd: float
    output_per_million_usd: float


# Filled in Phase 3 from the provider's published price list once models are chosen.
PRICING: dict[str, ModelPrice] = {}


def ai_enabled() -> bool:
    return os.environ.get("AI_ENGINE_ENABLED", "false").lower() == "true"


def model_for(tier: str) -> Optional[str]:
    if tier not in TIERS:
        raise ValueError(f"Unknown AI tier: {tier}")
    return os.environ.get(f"AI_{tier.upper()}_MODEL") or None


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = PRICING[model]
    return round(input_tokens / 1e6 * price.input_per_million_usd + output_tokens / 1e6 * price.output_per_million_usd, 6)
