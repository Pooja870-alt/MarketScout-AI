"""Shared helper utilities for research tool implementations."""

from typing import Any
from uuid import uuid4

from marketscout.models import (
    CompetitorProfile,
    EvidenceItem,
    ResearchTask,
    SolutionType,
    SourceProvenance,
)
from marketscout.tools.base import ResearchProvider


def build_provenance(
    provider: ResearchProvider, source_id: str, source_label: str
) -> SourceProvenance:
    """Create a provenance record honoring provider.is_mock."""
    if hasattr(provider, "build_provenance"):
        return provider.build_provenance(source_id=source_id, source_label=source_label)
    return SourceProvenance(
        source_type="external_provider" if not provider.is_mock else "mock_dataset",
        source_id=source_id,
        source_label=source_label,
        is_mock=provider.is_mock,
    )


def make_evidence(
    task: ResearchTask,
    provider: ResearchProvider,
    source_id: str,
    source_label: str,
    fact_type: str,
    claim: str,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
    confidence: float = 0.75,
) -> EvidenceItem:
    """Construct a structured EvidenceItem linked to a task and optional entity."""
    return EvidenceItem(
        id=f"ev_{uuid4().hex[:10]}",
        objective_id=task.objective_id,
        task_id=task.id,
        entity_id=entity_id,
        dimension=task.dimension,
        fact_type=fact_type,
        claim=claim,
        details=details or {},
        confidence=confidence,
        provenance=build_provenance(provider, source_id, source_label),
    )


def resolve_target_records(
    task: ResearchTask,
    known_entities: dict[str, CompetitorProfile],
    provider: ResearchProvider,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Resolve entity records from explicit task targets, known state entities, or search."""
    if task.target_entity_ids:
        records = provider.search_entities(
            query=task.query, entity_ids=task.target_entity_ids, limit=limit
        )
        if records:
            return records

    if known_entities:
        known_ids = list(known_entities.keys())[:limit]
        records = provider.search_entities(
            query=task.query, entity_ids=known_ids, limit=limit
        )
        if records:
            return records

    return provider.search_entities(query=task.query, limit=limit)


def to_solution_type(raw_value: str) -> SolutionType:
    """Convert raw dataset solution_type string to SolutionType enum safely."""
    try:
        return SolutionType(raw_value)
    except ValueError:
        return SolutionType.INDIRECT_COMPETITOR
