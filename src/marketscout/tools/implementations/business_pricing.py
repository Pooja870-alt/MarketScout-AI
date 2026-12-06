"""Tool for investigating business models, pricing structures, and funding patterns."""

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import (
    make_evidence,
    resolve_target_records,
    to_solution_type,
)


class BusinessPricingTool(ResearchTool):
    """Investigates monetization, pricing structures, or institutional funding models."""

    _METADATA = ToolMetadata(
        name="business_pricing",
        description="Investigates business models, pricing tiers, and sustainability/funding patterns.",
        supported_dimensions=["business_model_pricing", "sustainability_funding"],
        cost_units=2,
        requires_entities=0,
        target_facets=["business_model_pricing"],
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
            biz = rec.get("business_model")
            pricing = rec.get("pricing_summary")
            if not biz and not pricing:
                continue

            ev = make_evidence(
                task=task,
                provider=provider,
                source_id=eid,
                source_label=name,
                fact_type="pricing_model",
                claim=f"{name} uses '{biz}' with pricing '{pricing}'.",
                entity_id=eid,
                details={"business_model": biz, "pricing_summary": pricing},
                confidence=0.80,
            )
            evidence_items.append(ev)
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=name,
                    solution_type=to_solution_type(rec["solution_type"]),
                    business_model=biz,
                    pricing_summary=pricing,
                    evidence_ids=[ev.id],
                    is_mock=provider.is_mock,
                )
            )

        for note in provider.search_domain_notes(task.query, dimension=task.dimension, limit=2):
            evidence_items.append(
                make_evidence(
                    task=task,
                    provider=provider,
                    source_id=note["id"],
                    source_label="Mock Domain Pattern Note",
                    fact_type="pricing_pattern",
                    claim=note["claim"],
                    details={"trend": note.get("trend", "")},
                    confidence=0.70,
                )
            )

        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=[f"Collected business model/pricing evidence across {len(profiles)} entity(ies)."],
        )
