"""Tool for investigating risks, limitations, and operational/regulatory constraints."""

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import (
    make_evidence,
    resolve_target_records,
    to_solution_type,
)


class RiskLimitationTool(ResearchTool):
    """Investigates solution weaknesses, deployment barriers, and regulatory/operational risks."""

    _METADATA = ToolMetadata(
        name="risk_limitation",
        description="Investigates competitor limitations, structural risks, and deployment constraints.",
        supported_dimensions=["risks_constraints"],
        cost_units=1,
        requires_entities=0,
        target_facets=["limitations"],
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
            limitations = rec.get("limitations", [])
            risks = rec.get("risks", [])
            if not limitations and not risks:
                continue

            ev = make_evidence(
                task=task,
                provider=provider,
                source_id=eid,
                source_label=name,
                fact_type="risk_limitation",
                claim=(
                    f"{name} limitations: {'; '.join(limitations)}. "
                    f"Landscape risks: {'; '.join(risks)}."
                ),
                entity_id=eid,
                details={"limitations": limitations, "risks": risks},
                confidence=0.79,
            )
            evidence_items.append(ev)
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=name,
                    solution_type=to_solution_type(rec["solution_type"]),
                    limitations=list(limitations),
                    evidence_ids=[ev.id],
                    is_mock=provider.is_mock,
                )
            )

        for note in provider.search_domain_notes(task.query, dimension="risks_constraints", limit=2):
            evidence_items.append(
                make_evidence(
                    task=task,
                    provider=provider,
                    source_id=note["id"],
                    source_label="Mock Domain Pattern Note",
                    fact_type="constraint_pattern",
                    claim=note["claim"],
                    details={"trend": note.get("trend", "")},
                    confidence=0.72,
                )
            )

        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=[f"Collected {len(evidence_items)} risk/limitation finding(s)."],
        )
