"""Structured-output contracts (single source for the OpenAI strict JSON schema and server-side validation)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    cached_tokens: int = 0


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Driver = Literal["revenue", "margins", "capital_expenditure", "cash_flow", "profitability", "interest_rates", "discount_rates",
                 "credit_risk", "economic_growth", "inflation", "currency", "regulation", "demand", "supply"]


class Fact(Strict):
    statement: str
    statement_type: Literal["reported_fact", "publisher_claim", "management_statement", "official_announcement", "official_forecast"]
    source_ids: list[str]


class Company(Strict):
    name: str
    ticker: str
    ticker_basis: Literal["provider_metadata", "stated_in_source", "not_identified"]


class Implication(Strict):
    entity: str
    entity_type: Literal["company", "sector", "industry", "asset_class", "region", "economy"]
    direction: Literal["positive", "negative", "mixed", "neutral", "uncertain"]
    horizon: Literal["short", "medium", "long", "unclear"]
    drivers: list[Driver]
    rationale: str
    basis: Literal["ai_interpretation", "hypothetical"]


class IndustryLink(Strict):
    description: str
    link_type: Literal["direct", "indirect"]
    evidence_source_ids: list[str]


class EventAnalysisOut(Strict):
    insufficient_evidence: bool
    summary: str
    confirmed_facts: list[Fact]
    category: str
    companies: list[Company]
    regions: list[str]
    sectors: list[str]
    industries: list[str]
    asset_classes: list[str]
    materiality_score: int
    materiality_explanation: str
    novelty: Literal["new", "incremental", "repeated", "unclear"]
    evidence_quality: Literal["strong", "moderate", "limited", "insufficient"]
    source_relevance: Literal["high", "medium", "low"]
    redundancy_noise: str
    speculation_level: Literal["none", "low", "moderate", "high"]
    ai_quality: Literal["material", "emerging", "contextual", "noise", "unclassified"]
    classification_reasons: list[str]
    why_it_matters: str
    transmission_channels: list[str]
    implications: list[Implication]
    industry_links: list[IndustryLink]
    uncertainties: list[str]
    counterarguments: list[str]
    monitor: list[str]
    supporting_source_ids: list[str]
    evidence_limitations: str


class ThemeOut(Strict):
    name: str
    description: str
    why_it_matters: str
    supporting_event_ids: list[str]
    companies: list[str]
    regions: list[str]
    sectors: list[str]
    industries: list[str]
    implications: list[str]
    evidence_strength: Literal["strong", "moderate", "limited"]
    uncertainties: list[str]
    counterarguments: list[str]
    monitor: list[str]


class ThemesOut(Strict):
    insufficient_evidence: bool
    limitations: str
    themes: list[ThemeOut]


def strict_schema(model: type[BaseModel]) -> dict:
    def clean(node):
        if isinstance(node, dict):
            return {k: clean(v) for k, v in node.items() if k != "title"}
        if isinstance(node, list):
            return [clean(v) for v in node]
        return node
    schema = clean(model.model_json_schema())
    for d in [schema, *schema.get("$defs", {}).values()]:
        if d.get("type") == "object":
            d["required"] = list(d["properties"])
    return schema
