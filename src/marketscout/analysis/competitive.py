"""Post-research competitive landscape analyzer."""

from collections import Counter

from marketscout.models import (
    AgentState,
    ClaimBasis,
    CompetitiveAnalysis,
    FeatureComparisonRow,
    GroundedInsight,
    SolutionType,
)


class CompetitiveAnalyzer:
    """Synthesizes discovered competitors, alternatives, capabilities, and business models."""

    def analyze(self, state: AgentState) -> CompetitiveAnalysis:
        """Build a structured CompetitiveAnalysis grounded in collected state."""
        direct: list[str] = []
        indirect: list[str] = []
        alternatives: list[str] = []
        matrix: list[FeatureComparisonRow] = []
        cap_counter: Counter[str] = Counter()
        cap_display: dict[str, str] = {}

        for profile in state.competitors.values():
            if profile.solution_type == SolutionType.DIRECT_COMPETITOR:
                direct.append(profile.name)
            elif profile.solution_type == SolutionType.INDIRECT_COMPETITOR:
                indirect.append(profile.name)
            else:
                alternatives.append(profile.name)

            for cap in profile.capabilities:
                norm = cap.strip().lower()
                if norm:
                    cap_counter[norm] += 1
                    cap_display.setdefault(norm, cap.strip())

            matrix.append(
                FeatureComparisonRow(
                    entity_id=profile.id,
                    entity_name=profile.name,
                    solution_type=profile.solution_type.value.replace("_", " "),
                    capabilities=list(profile.capabilities),
                    target_audience=list(profile.target_audience),
                    business_model=profile.business_model or "Unknown",
                    pricing=profile.pricing_summary or "Unknown",
                )
            )

        shared_caps = [
            cap_display[norm] for norm, count in cap_counter.items() if count >= 2
        ]
        diff_caps = [
            cap_display[norm] for norm, count in cap_counter.items() if count == 1
        ]

        # Include capabilities proposed by the user's idea not yet seen verbatim in competitors
        if state.interpreted_idea:
            existing_blob = " ".join(cap_counter.keys())
            for idea_cap in state.interpreted_idea.capabilities:
                if idea_cap.lower() not in existing_blob:
                    diff_caps.append(f"[Proposed] {idea_cap}")

        audience_notes = self._build_audience_notes(state)
        biz_notes = self._build_business_model_notes(state)

        return CompetitiveAnalysis(
            direct_competitors=direct,
            indirect_competitors=indirect,
            alternative_solutions=alternatives,
            shared_capabilities=shared_caps,
            differentiating_capabilities=diff_caps[:10],
            comparison_matrix=matrix,
            audience_overlap_notes=audience_notes,
            business_model_notes=biz_notes,
        )

    @staticmethod
    def _build_audience_notes(state: AgentState) -> list[GroundedInsight]:
        notes: list[GroundedInsight] = []
        idea_audiences = (
            state.interpreted_idea.target_audience if state.interpreted_idea else []
        )
        audience_tokens = {
            word.lower()
            for aud in idea_audiences
            for word in aud.split()
            if len(word) >= 4
        }

        for profile in state.competitors.values():
            if not profile.target_audience:
                continue
            comp_tokens = {
                word.lower()
                for aud in profile.target_audience
                for word in aud.split()
                if len(word) >= 4
            }
            overlap = audience_tokens & comp_tokens
            if overlap:
                notes.append(
                    GroundedInsight(
                        statement=(
                            f"{profile.name} overlaps on target audience terms ({', '.join(sorted(overlap))}): "
                            f"serves {', '.join(profile.target_audience)}."
                        ),
                        basis=ClaimBasis.OBSERVED_EVIDENCE,
                        supporting_evidence_ids=list(profile.evidence_ids[:3]),
                        confidence=0.78,
                    )
                )
        if not notes and state.competitors:
            notes.append(
                GroundedInsight(
                    statement=(
                        "Discovered solutions target adjacent segments without exact audience phrasing overlap; "
                        "verify buyer/user fit directly."
                    ),
                    basis=ClaimBasis.INFERENCE,
                    supporting_evidence_ids=[ev.id for ev in state.evidence[:2]],
                    confidence=0.60,
                )
            )
        return notes

    @staticmethod
    def _build_business_model_notes(state: AgentState) -> list[GroundedInsight]:
        notes: list[GroundedInsight] = []
        known_models = [
            p for p in state.competitors.values() if p.business_model or p.pricing_summary
        ]
        for profile in known_models[:5]:
            notes.append(
                GroundedInsight(
                    statement=(
                        f"{profile.name}: {profile.business_model or 'Unspecified model'} "
                        f"({profile.pricing_summary or 'Pricing unknown'})."
                    ),
                    basis=ClaimBasis.OBSERVED_EVIDENCE,
                    supporting_evidence_ids=list(profile.evidence_ids[:2]),
                    confidence=0.80,
                )
            )

        pricing_patterns = [
            ev for ev in state.evidence if ev.fact_type == "pricing_pattern"
        ]
        for ev in pricing_patterns:
            notes.append(
                GroundedInsight(
                    statement=ev.claim,
                    basis=ClaimBasis.OBSERVED_EVIDENCE,
                    supporting_evidence_ids=[ev.id],
                    confidence=ev.confidence,
                )
            )
        return notes
