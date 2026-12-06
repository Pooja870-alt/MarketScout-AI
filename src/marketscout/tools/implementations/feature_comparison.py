"""Tool for cross-entity feature and capability comparison."""

from collections import Counter

from marketscout.models import CompetitorProfile, EvidenceItem, ResearchTask
from marketscout.tools.base import ResearchProvider, ResearchTool, ToolExecutionResult, ToolMetadata
from marketscout.tools.implementations._helpers import (
    make_evidence,
    resolve_target_records,
    to_solution_type,
)


class FeatureComparisonTool(ResearchTool):
    """Compares capabilities across multiple discovered competitors/alternatives."""

    _METADATA = ToolMetadata(
        name="feature_comparison",
        description="Builds side-by-side feature and capability comparisons once >=2 entities exist.",
        supported_dimensions=["capabilities", "competitors"],
        cost_units=2,
        requires_entities=2,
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
        records = resolve_target_records(task, known_entities, provider, limit=5)
        if len(records) < 2:
            return ToolExecutionResult(
                notes=["Feature comparison deferred: fewer than 2 entities resolved."]
            )

        evidence_items: list[EvidenceItem] = []
        profiles: list[CompetitorProfile] = []
        cap_counts: Counter[str] = Counter()

        for rec in records:
            eid = rec["id"]
            caps = rec.get("capabilities", [])
            for cap in caps:
                cap_counts[cap.lower()] += 1
            profiles.append(
                CompetitorProfile(
                    id=eid,
                    name=rec["name"],
                    solution_type=to_solution_type(rec["solution_type"]),
                    capabilities=list(caps),
                    features=list(rec.get("features", [])),
                    is_mock=provider.is_mock,
                )
            )

        compared_names = [rec["name"] for rec in records]
        unique_caps = [cap for cap, count in cap_counts.items() if count == 1]
        repeated_caps = [cap for cap, count in cap_counts.items() if count > 1]

        ev = make_evidence(
            task=task,
            provider=provider,
            source_id="cross_entity_comparison",
            source_label="Feature Comparison Matrix",
            fact_type="feature_comparison",
            claim=(
                f"Compared {len(records)} solutions ({', '.join(compared_names)}). "
                f"Common capabilities: {', '.join(repeated_caps) or 'none overlapping directly'}. "
                f"Distinctive capabilities observed: {', '.join(unique_caps[:6])}."
            ),
            details={
                "compared_entity_ids": [rec["id"] for rec in records],
                "shared_capabilities": repeated_caps,
                "distinctive_capabilities": unique_caps,
            },
            confidence=0.80,
        )
        evidence_items.append(ev)
        for profile in profiles:
            profile.evidence_ids.append(ev.id)

        return ToolExecutionResult(
            evidence_items=evidence_items,
            competitor_updates=profiles,
            notes=[f"Generated feature comparison across {len(records)} entities."],
        )
