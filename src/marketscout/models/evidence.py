"""Evidence items, provenance metadata, and discovered competitor/alternative profiles."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class SourceProvenance(BaseModel):
    """Tracks where a piece of evidence came from and whether it is mock data."""

    source_type: str = Field(..., min_length=1)
    source_id: str = Field(..., min_length=1)
    source_label: str = Field(..., min_length=1)
    is_mock: bool = True
    url: str | None = None
    disclaimer: str = "Demonstration mock data - not real-world research."

    @model_validator(mode="after")
    def _ensure_mock_disclaimer(self) -> "SourceProvenance":
        if self.is_mock and not self.disclaimer.strip():
            self.disclaimer = "Demonstration mock data - not real-world research."
        return self


class EvidenceItem(BaseModel):
    """An atomic finding collected by a research tool."""

    id: str = Field(..., min_length=1)
    objective_id: str | None = None
    task_id: str | None = None
    entity_id: str | None = None
    dimension: str = Field(..., min_length=1)
    fact_type: str = Field(..., min_length=1)
    claim: str = Field(..., min_length=1)
    details: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    provenance: SourceProvenance
    collected_at: datetime = Field(default_factory=utc_now)


class SolutionType(str, Enum):
    """Classification of a discovered market or landscape participant."""

    DIRECT_COMPETITOR = "direct_competitor"
    INDIRECT_COMPETITOR = "indirect_competitor"
    ALTERNATIVE_SOLUTION = "alternative_solution"


class CompetitorProfile(BaseModel):
    """Incrementally enriched profile of a competitor or alternative solution."""

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    solution_type: SolutionType
    summary: str = ""
    target_audience: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)
    business_model: str | None = None
    pricing_summary: str | None = None
    strengths: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    is_mock: bool = True

    def missing_facets(self) -> list[str]:
        """Identify profile facets that have not been investigated yet."""
        missing: list[str] = []
        if not self.capabilities and not self.features:
            missing.append("capabilities")
        if not self.target_audience:
            missing.append("target_audience")
        if self.business_model is None and self.pricing_summary is None:
            missing.append("business_model_pricing")
        if not self.limitations:
            missing.append("limitations")
        return missing

    def merge_from(self, incoming: "CompetitorProfile") -> None:
        """Merge newly discovered details into this profile without overwriting known data."""
        if not self.summary and incoming.summary:
            self.summary = incoming.summary
        for list_attr in (
            "target_audience",
            "capabilities",
            "features",
            "strengths",
            "limitations",
            "evidence_ids",
        ):
            current: list[str] = getattr(self, list_attr)
            for item in getattr(incoming, list_attr):
                if item not in current:
                    current.append(item)
        if self.business_model is None and incoming.business_model:
            self.business_model = incoming.business_model
        if self.pricing_summary is None and incoming.pricing_summary:
            self.pricing_summary = incoming.pricing_summary
