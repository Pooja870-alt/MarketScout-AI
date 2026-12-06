"""Tool for discovering non-direct substitutes and status-quo alternatives."""

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import make_evidence, to_solution_type


class AlternativeSolutionTool(ResearchTool):
    """Identifies manual workarounds, behavioral substitutes, and non-direct alternatives."""

    _METADATA = ToolMetadata(
        name="alternative_discovery",
        description="Discovers non-obvious alternatives, manual workflows, and status-quo substitutes.",
        supported_dimensions=["alternatives", "competitors"],
        cost_units=2,
        requires_entities=0,
        target_facets=["summary", "target_audience", "strengths"],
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
            solution_types=["alternative_solution"],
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
                fact_type="alternative_solution",
                claim=f"Alternative workaround — {name}: {rec['summary']}",
                entity_id=eid,
                details={
                    "strengths": rec.get("strengths", []),
                    "target_audience": rec.get("target_audience", []),
                },
                confidence=0.78,
            )
            evidence_items.append(ev)
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=name,
                    solution_type=to_solution_type(rec["solution_type"]),
                    summary=rec.get("summary", ""),
                    target_audience=list(rec.get("target_audience", [])),
                    strengths=list(rec.get("strengths", [])),
                    evidence_ids=[ev.id],
                    is_mock=provider.is_mock,
                )
            )

        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=[f"Found {len(profiles)} non-direct alternative(s)."],
        )
