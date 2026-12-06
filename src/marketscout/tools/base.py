"""Base abstractions for modular research tools and pluggable data providers."""

from abc import ABC, abstractmethod
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask


class ToolMetadata(BaseModel):
    """Describes a tool's capabilities, cost, and state preconditions."""

    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    supported_dimensions: list[str] = Field(default_factory=list)
    cost_units: int = Field(default=1, ge=1)
    requires_entities: int = Field(
        default=0,
        ge=0,
        description="Minimum competitor/alternative profiles needed in state before running.",
    )
    target_facets: list[str] = Field(
        default_factory=list,
        description="Profile facets this tool helps enrich (e.g. business_model_pricing, limitations).",
    )


class ToolExecutionResult(BaseModel):
    """Normalized output returned by any ResearchTool."""

    evidence_items: list[EvidenceItem] = Field(default_factory=list)
    competitor_updates: list[CompetitorProfile] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


@runtime_checkable
class ResearchProvider(Protocol):
    """Data-source port separating tools from mock JSON vs. live web search/APIs."""

    @property
    def is_mock(self) -> bool:
        """Whether this provider serves demonstration/mock data."""
        ...

    def search_entities(
        self,
        query: str,
        solution_types: list[str] | None = None,
        entity_ids: list[str] | None = None,
        limit: int = 4,
    ) -> list[dict[str, Any]]:
        """Search entity records matching query or explicit entity IDs."""
        ...

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        """Fetch a single entity record by ID."""
        ...

    def search_domain_notes(
        self, query: str, dimension: str | None = None, limit: int = 3
    ) -> list[dict[str, Any]]:
        """Search cross-domain pattern notes relevant to query and dimension."""
        ...


class ResearchTool(ABC):
    """Abstract base class for every research tool executable by the agent."""

    @property
    @abstractmethod
    def metadata(self) -> ToolMetadata:
        """Return static metadata describing this tool."""

    @abstractmethod
    def execute(
        self,
        task: ResearchTask,
        known_entities: dict[str, CompetitorProfile],
        provider: ResearchProvider,
    ) -> ToolExecutionResult:
        """Run the research step for `task` using `provider`."""
