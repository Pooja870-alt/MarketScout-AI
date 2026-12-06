"""Coverage evaluation and research gap detection."""

from marketscout.models import (
    AgentState,
    GapType,
    ObjectiveStatus,
    Priority,
    ResearchCoverage,
    ResearchGap,
    SolutionType,
    UnansweredQuestion,
)

_PRIORITY_WEIGHTS: dict[Priority, float] = {
    Priority.HIGH: 1.5,
    Priority.MEDIUM: 1.0,
    Priority.LOW: 0.7,
}

_FACET_TO_DIMENSION: dict[str, str] = {
    "capabilities": "capabilities",
    "business_model_pricing": "business_model_pricing",
    "limitations": "risks_constraints",
    "target_audience": "audience_pain_points",
}


class RuleBasedCoverageEvaluator:
    """Computes objective coverage scores and detects actionable research gaps."""

    def __init__(self, min_evidence_per_objective: int = 2) -> None:
        self._min_evidence = max(1, min_evidence_per_objective)

    def evaluate(
        self, state: AgentState
    ) -> tuple[ResearchCoverage, list[UnansweredQuestion]]:
        """Score every objective, identify concrete gaps, and list unresolved questions."""
        objective_scores: dict[str, float] = {}
        gaps: list[ResearchGap] = []
        unanswered: list[UnansweredQuestion] = []

        weighted_sum = 0.0
        total_weight = 0.0

        for obj in state.objectives:
            ev_items = [
                ev
                for ev in state.evidence
                if ev.objective_id == obj.id or ev.dimension == obj.dimension
            ]
            score = self._score_objective(ev_items)
            obj.coverage_score = score
            objective_scores[obj.id] = score

            if score >= 0.75:
                obj.status = ObjectiveStatus.SATISFIED
            elif score > 0.0:
                obj.status = ObjectiveStatus.PARTIAL
            else:
                obj.status = ObjectiveStatus.UNEXPLORED

            weight = _PRIORITY_WEIGHTS[obj.priority]
            weighted_sum += score * weight
            total_weight += weight

            if score < 0.70:
                gap_type = (
                    GapType.MISSING_DIMENSION
                    if not ev_items
                    else (
                        GapType.LOW_CONFIDENCE
                        if self._avg_confidence(ev_items) < 0.65
                        else GapType.MISSING_DIMENSION
                    )
                )
                gaps.append(
                    ResearchGap(
                        id=f"gap_obj_{obj.id}",
                        objective_id=obj.id,
                        gap_type=gap_type,
                        description=(
                            f"Objective '{obj.title}' has limited coverage "
                            f"({score:.0%}, {len(ev_items)} evidence item(s))."
                        ),
                        priority=obj.priority,
                        suggested_dimension=obj.dimension,
                    )
                )
                for q_idx, question in enumerate(obj.questions, start=1):
                    unanswered.append(
                        UnansweredQuestion(
                            id=f"uq_{obj.id}_{q_idx}",
                            question=question,
                            objective_id=obj.id,
                            priority=obj.priority,
                            reason_unresolved=(
                                "No supporting evidence collected yet."
                                if not ev_items
                                else f"Partial coverage only ({score:.0%})."
                            ),
                        )
                    )

        # Check whether alternative/substitute solutions have been explored
        has_alternatives = any(
            comp.solution_type == SolutionType.ALTERNATIVE_SOLUTION
            for comp in state.competitors.values()
        )
        if not has_alternatives:
            gaps.append(
                ResearchGap(
                    id="gap_missing_alternatives",
                    gap_type=GapType.MISSING_ALTERNATIVES,
                    description="No indirect substitutes or manual status-quo alternatives identified yet.",
                    priority=Priority.MEDIUM,
                    suggested_dimension="alternatives",
                )
            )

        # Check discovered competitors for missing facets (drives targeted follow-up!)
        shallow_count = 0
        for profile in state.competitors.values():
            if profile.solution_type == SolutionType.ALTERNATIVE_SOLUTION:
                continue
            missing = profile.missing_facets()
            for facet in missing:
                suggested_dim = _FACET_TO_DIMENSION.get(facet)
                if not suggested_dim:
                    continue
                gaps.append(
                    ResearchGap(
                        id=f"gap_{profile.id}_{facet}",
                        entity_id=profile.id,
                        gap_type=GapType.SHALLOW_ENTITY_PROFILE,
                        description=f"Competitor '{profile.name}' is missing {facet.replace('_', ' ')}.",
                        priority=Priority.HIGH if facet == "business_model_pricing" else Priority.MEDIUM,
                        suggested_dimension=suggested_dim,
                    )
                )
                shallow_count += 1
                if shallow_count >= 4:
                    break
            if shallow_count >= 4:
                break

        # Surface interpreter uncertainties that have weak evidence backing
        if state.interpreted_idea:
            evidence_blob = " ".join(ev.claim.lower() for ev in state.evidence)
            for u_idx, uncertainty in enumerate(state.interpreted_idea.uncertainties, start=1):
                key_words = [w for w in uncertainty.lower().split() if len(w) >= 5][:3]
                if not any(word in evidence_blob for word in key_words):
                    unanswered.append(
                        UnansweredQuestion(
                            id=f"uq_unc_{u_idx}",
                            question=uncertainty,
                            priority=Priority.MEDIUM,
                            reason_unresolved="Insufficient evidence in current research findings.",
                        )
                    )

        base_overall = (weighted_sum / total_weight) if total_weight > 0 else 0.0
        high_gap_penalty = min(
            0.20,
            0.04 * sum(1 for gap in gaps if gap.priority == Priority.HIGH),
        )
        overall = round(max(0.0, min(1.0, base_overall - high_gap_penalty)), 3)

        return ResearchCoverage(
            overall_score=overall,
            objective_scores=objective_scores,
            gaps=gaps,
        ), unanswered

    def _score_objective(self, ev_items: list) -> float:
        if not ev_items:
            return 0.0
        quantity_score = min(1.0, len(ev_items) / self._min_evidence) * 0.60
        confidence_score = self._avg_confidence(ev_items) * 0.25
        distinct_sources = len({ev.provenance.source_id for ev in ev_items})
        diversity_score = 0.15 if distinct_sources >= 2 else 0.08
        return round(min(1.0, quantity_score + confidence_score + diversity_score), 3)

    @staticmethod
    def _avg_confidence(ev_items: list) -> float:
        if not ev_items:
            return 0.0
        return sum(ev.confidence for ev in ev_items) / len(ev_items)
