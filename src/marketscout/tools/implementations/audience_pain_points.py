"""Tool for investigating target audiences and user pain points."""

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import (
    make_evidence,
    resolve_target_records,
    to_solution_type,
)


class AudiencePainPointTool(ResearchTool):
    """Investigates target user segments, pain points, and switching friction."""

    _METADATA = ToolMetadata(
        name="audience_pain_points",
        description="Investigates user pain points, segment needs, and adoption friction.",
        supported_dimensions=["audience_pain_points"],
        cost_units=1,
        requires_entities=0,
        target_facets=["target_audience"],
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
            pains = rec.get("pain_points", [])
            audience = rec.get("target_audience", [])
            if not pains and not audience:
                continue

            ev = make_evidence(
                task=task,
                provider=provider,
                source_id=eid,
                source_label=name,
                fact_type="pain_point",
                claim=(
                    f"Audience ({', '.join(audience)}) experiences: "
                    f"{'; '.join(pains) if pains else 'segment needs around ' + rec.get('summary', '')}"
                ),
                entity_id=eid,
                details={"target_audience": audience, "pain_points": pains},
                confidence=0.76,
            )
            evidence_items.append(ev)
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=name,
                    solution_type=to_solution_type(rec["solution_type"]),
                    target_audience=list(audience),
                    evidence_ids=[ev.id],
                    is_mock=provider.is_mock,
                )
            )

        for note in provider.search_domain_notes(task.query, dimension="audience_pain_points", limit=2):
            evidence_items.append(
                make_evidence(
                    task=task,
                    provider=provider,
                    source_id=note["id"],
                    source_label="Mock Domain Pattern Note",
                    fact_type="adoption_pattern",
                    claim=note["claim"],
                    details={"trend": note.get("trend", "")},
                    confidence=0.72,
                )
            )

        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=[f"Gathered {len(evidence_items)} audience/pain-point finding(s)."],
        )
