"""Adaptive intelligence report generator with explicit mock-data provenance."""

from marketscout.models import (
    AgentState,
    ClaimBasis,
    GroundedInsight,
    ReportSection,
    ResearchReport,
)


class ReportGenerator:
    """Builds a structured, adaptive ResearchReport from AgentState."""

    def generate(self, state: AgentState) -> ResearchReport:
        """Render sections dynamically based on the research actually executed."""
        uses_mock = any(ev.provenance.is_mock for ev in state.evidence) or not state.evidence
        disclaimer = (
            "DEMONSTRATION DATA NOTICE: This report was generated offline using MarketScout AI's "
            "local demonstration dataset and heuristic reasoning. Findings are illustrative only "
            "and must not be treated as real-world market validation."
            if uses_mock
            else "Evidence-backed research report generated from external providers."
        )

        sections: list[ReportSection] = []
        idea = state.interpreted_idea

        # 1. Idea Overview & Problem/Solution Interpretation
        if idea is not None:
            overview_lines = [
                f"**Original Idea:** {state.original_idea}",
                f"**Summary:** {idea.summary}",
                f"**Open Domain Tags:** {', '.join(idea.potential_domains)}",
                f"**Target Audience Candidates:** {', '.join(idea.target_audience)}",
                f"**Run Coverage:** {state.coverage.overall_score:.0%} across "
                f"{state.budget.current_iteration} iteration(s) and "
                f"{state.budget.tool_calls_used} tool call(s).",
            ]
            sections.append(
                ReportSection(
                    key="idea_overview",
                    title="Idea Overview",
                    content_markdown="\n\n".join(overview_lines),
                )
            )
            sections.append(
                ReportSection(
                    key="interpretation",
                    title="Problem and Solution Interpretation",
                    content_markdown=(
                        f"- **Problem Statement:** {idea.problem_statement}\n"
                        f"- **Proposed Solution:** {idea.proposed_solution}\n"
                        f"- **Extracted Capabilities:** {', '.join(idea.capabilities) or 'None explicitly stated'}"
                    ),
                )
            )

        # 2. Relevant Landscape & Competitor Profiles
        if state.competitors:
            landscape_lines = []
            for profile in state.competitors.values():
                missing = profile.missing_facets()
                missing_note = f" *(Uninvestigated facets: {', '.join(missing)})*" if missing else ""
                landscape_lines.append(
                    f"### {profile.name} (`{profile.solution_type.value.replace('_', ' ')}`)\n"
                    f"- **Summary:** {profile.summary or 'N/A'}\n"
                    f"- **Target Audience:** {', '.join(profile.target_audience) or 'Unknown'}\n"
                    f"- **Capabilities:** {', '.join(profile.capabilities) or 'Unknown'}\n"
                    f"- **Business Model / Pricing:** {profile.business_model or 'Unknown'} "
                    f"({profile.pricing_summary or 'Unknown'}){missing_note}"
                )
            sections.append(
                ReportSection(
                    key="competitor_profiles",
                    title="Competitor and Alternative Profiles",
                    content_markdown="\n\n".join(landscape_lines),
                )
            )

        # 3. Competitive Comparison (only if comparison matrix has rows)
        analysis = state.final_analysis
        if analysis and analysis.competitive.comparison_matrix:
            comp = analysis.competitive
            table_lines = [
                "| Solution | Type | Audience | Business Model | Pricing |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
            for row in comp.comparison_matrix:
                aud = ", ".join(row.target_audience[:2]) or "Unknown"
                table_lines.append(
                    f"| {row.entity_name} | {row.solution_type} | {aud} | "
                    f"{row.business_model} | {row.pricing} |"
                )
            comp_md = "\n".join(table_lines)
            if comp.shared_capabilities:
                comp_md += f"\n\n**Shared Capabilities:** {', '.join(comp.shared_capabilities)}"
            if comp.differentiating_capabilities:
                comp_md += f"\n\n**Differentiating / Proposed Capabilities:** {', '.join(comp.differentiating_capabilities)}"

            sections.append(
                ReportSection(
                    key="competitive_comparison",
                    title="Competitive Comparison",
                    content_markdown=comp_md,
                )
            )

        # 4. Observed Trends / Patterns (only if supported by evidence)
        if analysis and analysis.observed_patterns:
            sections.append(
                ReportSection(
                    key="observed_patterns",
                    title="Observed Trends and Patterns",
                    content_markdown=self._format_insights(analysis.observed_patterns),
                )
            )

        # 5. Potential Opportunities & Risks
        if analysis:
            opp = analysis.opportunity_risk
            opp_blocks = []
            if opp.differentiation_opportunities:
                opp_blocks.append(
                    "**Differentiation Opportunities**\n"
                    + self._format_insights(opp.differentiation_opportunities)
                )
            if opp.underserved_requirements:
                opp_blocks.append(
                    "**Underserved Requirements**\n"
                    + self._format_insights(opp.underserved_requirements)
                )
            if opp.feature_gaps:
                opp_blocks.append(
                    "**Observed Competitor Feature Gaps**\n"
                    + self._format_insights(opp.feature_gaps)
                )
            if opp.user_pain_points:
                opp_blocks.append(
                    "**User Pain Points**\n" + self._format_insights(opp.user_pain_points)
                )
            if opp_blocks:
                sections.append(
                    ReportSection(
                        key="opportunities",
                        title="Potential Opportunities and Pain Points",
                        content_markdown="\n\n".join(opp_blocks),
                    )
                )

            risk_blocks = []
            if opp.risks:
                risk_blocks.append("**Identified Risks**\n" + self._format_insights(opp.risks))
            if opp.constraints:
                risk_blocks.append(
                    "**Constraints & Validation Assumptions**\n"
                    + self._format_insights(opp.constraints)
                )
            if risk_blocks:
                sections.append(
                    ReportSection(
                        key="risks_limitations",
                        title="Risks, Constraints, and Assumptions",
                        content_markdown="\n\n".join(risk_blocks),
                    )
                )

        # 6. Research Gaps & Unanswered Questions
        gap_lines = [f"- **{g.gap_type.value}:** {g.description}" for g in state.coverage.gaps]
        if state.unanswered_questions:
            gap_lines.extend(
                f"- **Open Question:** {uq.question} *({uq.reason_unresolved})*"
                for uq in state.unanswered_questions[:8]
            )
        if gap_lines:
            sections.append(
                ReportSection(
                    key="research_gaps",
                    title="Research Gaps and Unanswered Questions",
                    content_markdown="\n".join(gap_lines),
                )
            )

        # 7. Adaptive Recommendations
        recommendations = self._build_recommendations(state)
        sections.append(
            ReportSection(
                key="recommendations",
                title="Recommended Next Steps",
                content_markdown="\n".join(f"- {rec}" for rec in recommendations),
            )
        )

        # 8. Evidence & Provenance Trace
        prov_lines = [
            f"- `{ev.id}` [{ev.dimension} / {ev.fact_type}] ({'MOCK' if ev.provenance.is_mock else 'LIVE'}: "
            f"{ev.provenance.source_label}): {ev.claim}"
            for ev in state.evidence[:20]
        ]
        if len(state.evidence) > 20:
            prov_lines.append(f"- *...and {len(state.evidence) - 20} additional evidence item(s).*")
        sections.append(
            ReportSection(
                key="evidence_sources",
                title="Evidence and Source Provenance",
                content_markdown="\n".join(prov_lines) or "No evidence collected.",
            )
        )

        title = f"MarketScout Intelligence Report: {idea.summary if idea else state.original_idea[:60]}"
        full_md = [f"# {title}", f"> **WARNING:** {disclaimer}", ""]
        for sec in sections:
            full_md.append(f"## {sec.title}\n\n{sec.content_markdown}\n")

        return ResearchReport(
            run_id=state.run_id,
            title=title,
            uses_mock_data=uses_mock,
            data_disclaimer=disclaimer,
            sections=sections,
            markdown="\n".join(full_md).strip(),
        )

    @staticmethod
    def _format_insights(insights: list[GroundedInsight]) -> str:
        badge_map = {
            ClaimBasis.OBSERVED_EVIDENCE: "EVIDENCE",
            ClaimBasis.INFERENCE: "INFERENCE",
            ClaimBasis.ASSUMPTION: "ASSUMPTION",
        }
        return "\n".join(
            f"- `[{badge_map[item.basis]}]` {item.statement}" for item in insights
        )

    @staticmethod
    def _build_recommendations(state: AgentState) -> list[str]:
        recs: list[str] = []
        if state.unanswered_questions:
            recs.append(
                f"Validate the top unresolved question first: '{state.unanswered_questions[0].question}'"
            )
        if state.competitors:
            recs.append(
                "Conduct 5-10 customer discovery interviews focused on why target users rely on "
                "existing manual or status-quo alternatives."
            )
        if state.coverage.gaps:
            recs.append(
                f"Re-run research with real web/market providers to close {len(state.coverage.gaps)} "
                "remaining demonstration-phase gap(s)."
            )
        if not recs:
            recs.append("Proceed to live market validation and prototype testing with target users.")
        return recs
