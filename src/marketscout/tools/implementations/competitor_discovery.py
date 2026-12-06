"""Tool for discovering direct and indirect competing solutions."""

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import make_evidence, to_solution_type


class CompetitorDiscoveryTool(ResearchTool):
    """Discovers direct and indirect competitors matching the idea landscape."""

    _METADATA = ToolMetadata(
        name="competitor_discovery",
        description="Discovers direct and indirect competing solutions and initial positioning.",
        supported_dimensions=["competitors"],
        cost_units=2,
        requires_entities=0,
        target_facets=["summary", "target_audience"],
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
        records = provider.search_entities(
            query=task.query,
            solution_types=["direct_competitor", "indirect_competitor"],
            entity_ids=task.target_entity_ids or None,
            limit=3,
        )

        evidence_items: list[EvidenceItem] = []
        profiles: list[CompetitorProfile] = []

        for rec in records:
            eid = rec["id"]
            name = rec["name"]
            ev = make_evidence(
                task=task,
                provider=provider,
                source_id=eid,
                source_label=name,
                fact_type="competitor_summary",
                claim=f"{name} ({rec['solution_type'].replace('_', ' ')}): {rec['summary']}",
                entity_id=eid,
                details={
                    "solution_type": rec["solution_type"],
                    "target_audience": rec.get("target_audience", []),
                },
                confidence=0.80,
            )
            evidence_items.append(ev)
            # Initial discovery intentionally populates summary & audience only,
            # leaving capabilities/pricing/limitations for follow-up enrichment tools.
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=name,
                    solution_type=to_solution_type(rec["solution_type"]),
                    summary=rec.get("summary", ""),
                    target_audience=list(rec.get("target_audience", [])),
                    evidence_ids=[ev.id],
                    is_mock=provider.is_mock,
                )
            )

        notes = (
            [f"Discovered {len(profiles)} competing solution(s) for query '{task.query}'."]
            if profiles
            else [f"No direct/indirect competitors matched '{task.query}'."]
        )
        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=notes,
        )
