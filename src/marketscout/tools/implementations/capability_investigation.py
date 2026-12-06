"""Tool for investigating capabilities, features, and strengths of solutions."""

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import (
    make_evidence,
    resolve_target_records,
    to_solution_type,
)


class CapabilityInvestigationTool(ResearchTool):
    """Extracts functional capabilities, features, and strengths for relevant entities."""

    _METADATA = ToolMetadata(
        name="capability_investigation",
        description="Investigates technical and operational capabilities of discovered or matching solutions.",
        supported_dimensions=["capabilities"],
        cost_units=2,
        requires_entities=0,
        target_facets=["capabilities"],
    )

    @property
    def metadata(self) -> ToolMetadata:
        return self._METADATA

    def execute(
        self,
        task: ResearchTask,
        known_entities: dict[str, CompetitorProfile],
        provider: ResearchProvider,
    ) -> ToolExecutionResult:
        records = resolve_target_records(task, known_entities, provider, limit=4)
        evidence_items: list[EvidenceItem] = []
        profiles: list[CompetitorProfile] = []

        for rec in records:
            eid = rec["id"]
            name = rec["name"]
            caps = rec.get("capabilities", [])
            feats = rec.get("features", [])
            strengths = rec.get("strengths", [])
            if not caps and not feats:
                continue

            ev = make_evidence(
                task=task,
                provider=provider,
                source_id=eid,
                source_label=name,
                fact_type="capability",
                claim=f"{name} capabilities: {', '.join(caps)}. Key features: {', '.join(feats)}.",
                entity_id=eid,
                details={
                    "capabilities": caps,
                    "features": feats,
                    "strengths": strengths,
                },
                confidence=0.82,
            )
            evidence_items.append(ev)
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=name,
                    solution_type=to_solution_type(rec["solution_type"]),
                    summary=rec.get("summary", ""),
                    capabilities=list(caps),
                    features=list(feats),
                    strengths=list(strengths),
                    evidence_ids=[ev.id],
                    is_mock=provider.is_mock,
                )
            )

        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=[f"Investigated capabilities for {len(profiles)} solution(s)."],
        )
