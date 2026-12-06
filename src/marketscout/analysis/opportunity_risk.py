"""Opportunity, gap, constraint, and risk synthesis with strict claim-basis separation."""

from marketscout.models import (
    AgentState,
    ClaimBasis,
    GroundedInsight,
    OpportunityRiskAnalysis,
)


class OpportunityRiskAnalyzer:
    """Distinguishes directly observed evidence from logical inferences and assumptions."""

    def analyze(
        self, state: AgentState
    ) -> tuple[OpportunityRiskAnalysis, list[GroundedInsight]]:
        """Synthesize opportunities, pain points, risks, and observed patterns."""
        pain_points: list[GroundedInsight] = []
        risks: list[GroundedInsight] = []
        constraints: list[GroundedInsight] = []
        feature_gaps: list[GroundedInsight] = []
        underserved: list[GroundedInsight] = []
        opportunities: list[GroundedInsight] = []
        patterns: list[GroundedInsight] = []

        # 1. Observed Evidence (directly backed by collected EvidenceItems)
        for ev in state.evidence:
            if ev.fact_type in {"pain_point", "adoption_pattern"}:
                pain_points.append(
                    GroundedInsight(
                        statement=ev.claim,
                        basis=ClaimBasis.OBSERVED_EVIDENCE,
                        supporting_evidence_ids=[ev.id],
                        confidence=ev.confidence,
                    )
                )
            elif ev.fact_type == "risk_limitation":
                risks.append(
                    GroundedInsight(
                        statement=ev.claim,
                        basis=ClaimBasis.OBSERVED_EVIDENCE,
                        supporting_evidence_ids=[ev.id],
                        confidence=ev.confidence,
                    )
                )
            elif ev.fact_type == "constraint_pattern":
                constraints.append(
                    GroundedInsight(
                        statement=ev.claim,
                        basis=ClaimBasis.OBSERVED_EVIDENCE,
                        supporting_evidence_ids=[ev.id],
                        confidence=ev.confidence,
                    )
                )
            elif ev.fact_type in {"pricing_pattern"}:
                patterns.append(
                    GroundedInsight(
                        statement=ev.claim,
                        basis=ClaimBasis.OBSERVED_EVIDENCE,
                        supporting_evidence_ids=[ev.id],
                        confidence=ev.confidence,
                    )
                )

        # 2. Inferences derived from competitor limitations and missing capabilities
        for profile in state.competitors.values():
            for limitation in profile.limitations:
                feature_gaps.append(
                    GroundedInsight(
                        statement=(
                            f"Competitor gap at {profile.name}: '{limitation}' creates an opening "
                            "for a solution designed to avoid this bottleneck."
                        ),
                        basis=ClaimBasis.INFERENCE,
                        supporting_evidence_ids=list(profile.evidence_ids[:2]),
                        confidence=0.72,
                    )
                )

            if profile.pricing_summary and any(
                marker in profile.pricing_summary.lower()
                for marker in ("$150", "$195", "$240", "$380", "$499", "$1,200")
            ):
                underserved.append(
                    GroundedInsight(
                        statement=(
                            f"Price-sensitive buyers may be underserved by {profile.name} "
                            f"({profile.pricing_summary})."
                        ),
                        basis=ClaimBasis.INFERENCE,
                        supporting_evidence_ids=list(profile.evidence_ids[:2]),
                        confidence=0.68,
                    )
                )

        if state.interpreted_idea and state.competitors:
            comp_blob = " ".join(
                f"{p.summary} {' '.join(p.capabilities)}".lower()
                for p in state.competitors.values()
            )
            for cap in state.interpreted_idea.capabilities:
                key_tokens = [w for w in cap.lower().split() if len(w) >= 4]
                if key_tokens and not all(tok in comp_blob for tok in key_tokens):
                    opportunities.append(
                        GroundedInsight(
                            statement=(
                                f"Potential differentiation around '{cap}', which is not uniformly "
                                "covered by discovered solutions."
                            ),
                            basis=ClaimBasis.INFERENCE,
                            supporting_evidence_ids=[ev.id for ev in state.evidence[:3]],
                            confidence=0.65,
                        )
                    )

        # 3. Explicit Assumptions requiring real-world validation
        if state.interpreted_idea:
            for uncertainty in state.interpreted_idea.uncertainties[:4]:
                constraints.append(
                    GroundedInsight(
                        statement=f"Hypothesis / Assumption to validate: {uncertainty}",
                        basis=ClaimBasis.ASSUMPTION,
                        supporting_evidence_ids=[],
                        confidence=0.45,
                    )
                )

        if not opportunities:
            opportunities.append(
                GroundedInsight(
                    statement=(
                        "Differentiation opportunity hinges on reducing friction relative to manual "
                        "status-quo alternatives; requires direct user interviews."
                    ),
                    basis=ClaimBasis.ASSUMPTION,
                    supporting_evidence_ids=[],
                    confidence=0.45,
                )
            )

        unanswered = [uq.question for uq in state.unanswered_questions]

        return (
            OpportunityRiskAnalysis(
                differentiation_opportunities=opportunities[:6],
                underserved_requirements=underserved[:6],
                feature_gaps=feature_gaps[:8],
                user_pain_points=pain_points[:6],
                constraints=constraints[:6],
                risks=risks[:6],
                unanswered_questions=unanswered,
            ),
            patterns,
        )
