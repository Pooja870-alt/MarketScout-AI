"""MarketScout AI — Dark-mode Streamlit workspace backed by real agent state."""

from pathlib import Path
import sys

import altair as alt
import pandas as pd
import streamlit as st

_SRC_DIR = Path(__file__).resolve().parents[2]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from marketscout.agent import AutonomousResearchAgent
from marketscout.config import AgentConfig
from marketscout.models import (
    AgentState,
    ClaimBasis,
    GroundedInsight,
    ResearchBudget,
    SolutionType,
)
from marketscout.persistence import SQLiteRepository

SAMPLE_IDEAS = [
    "An offline solar-powered soil sensor kit for rural smallholder farmers to monitor crop moisture without internet connectivity.",
    "An AI code review assistant for small engineering teams that automates security checks and detects architectural regressions via a B2B subscription.",
    "A portable water quality test strip reader for rural clinics that digitizes diagnostic strips without cloud access.",
    "A nonprofit community literacy and vocational coaching program for underserved youth using peer mentoring and donated tablets.",
    "Bio-acoustic beehive monitoring stickers paired with local beekeeper co-op alerts to reduce colony collapse without expensive lab testing.",
]


def _apply_dark_theme_css() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(circle at top right, #111C33 0%, #0B1120 45%, #070B14 100%);
        }
        .ms-card {
            background: rgba(17, 24, 39, 0.85);
            border: 1px solid rgba(56, 189, 248, 0.18);
            border-radius: 12px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.8rem;
        }
        .ms-banner {
            background: rgba(245, 158, 11, 0.12);
            border-left: 4px solid #F59E0B;
            padding: 0.75rem 1rem;
            border-radius: 6px;
            color: #FDE68A;
            margin-bottom: 1rem;
            font-size: 0.92rem;
        }
        .ms-badge {
            display: inline-block;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            margin-right: 0.4rem;
        }
        .badge-evidence { background: rgba(16, 185, 129, 0.18); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.4); }
        .badge-inference { background: rgba(56, 189, 248, 0.18); color: #7DD3FC; border: 1px solid rgba(56, 189, 248, 0.4); }
        .badge-assumption { background: rgba(245, 158, 11, 0.18); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.4); }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _get_repo() -> SQLiteRepository:
    cfg = AgentConfig()
    return SQLiteRepository(cfg.sqlite_db_path)


def _render_mock_banner(state: AgentState) -> None:
    if state.report and state.report.uses_mock_data:
        st.markdown(
            f'<div class="ms-banner"><strong>Demonstration Mode:</strong> {state.report.data_disclaimer}</div>',
            unsafe_allow_html=True,
        )


def _render_insight_list(title: str, insights: list[GroundedInsight]) -> None:
    st.markdown(f"#### {title}")
    if not insights:
        st.caption("None identified for this run.")
        return
    badge_cls = {
        ClaimBasis.OBSERVED_EVIDENCE: ("badge-evidence", "OBSERVED EVIDENCE"),
        ClaimBasis.INFERENCE: ("badge-inference", "INFERENCE"),
        ClaimBasis.ASSUMPTION: ("badge-assumption", "ASSUMPTION"),
    }
    for item in insights:
        cls_name, label = badge_cls[item.basis]
        st.markdown(
            f'<div class="ms-card"><span class="ms-badge {cls_name}">{label}</span>'
            f'<span>{item.statement}</span></div>',
            unsafe_allow_html=True,
        )


def _render_dashboard(state: AgentState | None, repo: SQLiteRepository) -> None:
    st.title("MarketScout AI")
    st.caption("Autonomous, domain-agnostic idea research & competitive intelligence agent (Phase 1 offline demonstration).")

    history = repo.list_runs(limit=10)
    if state is None:
        st.info("No active run loaded. Head to **Idea Input Workspace** to launch an autonomous investigation or load a saved run from **Saved History**.")
        if history:
            st.subheader("Recent Saved Runs")
            st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
        return

    _render_mock_banner(state)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Status", state.status.value.replace("_", " ").title())
    c2.metric("Coverage", f"{state.coverage.overall_score:.0%}")
    c3.metric("Iterations", f"{state.budget.current_iteration}/{state.budget.max_iterations}")
    c4.metric("Tool Calls", f"{state.budget.tool_calls_used}/{state.budget.max_tool_calls}")
    c5.metric("Entities Found", len(state.competitors))

    if state.interpreted_idea:
        st.markdown(
            f"""
            <div class="ms-card">
                <strong>Interpreted Summary:</strong> {state.interpreted_idea.summary}<br/>
                <strong>Problem:</strong> {state.interpreted_idea.problem_statement}<br/>
                <strong>Open Domains:</strong> {', '.join(state.interpreted_idea.potential_domains)}
            </div>
            """,
            unsafe_allow_html=True,
        )

    if state.objectives:
        st.subheader("Objective Coverage Breakdown")
        obj_df = pd.DataFrame(
            [
                {
                    "Objective": obj.title,
                    "Priority": obj.priority.value.upper(),
                    "Status": obj.status.value,
                    "Coverage": round(obj.coverage_score * 100, 1),
                }
                for obj in state.objectives
            ]
        )
        chart = (
            alt.Chart(obj_df)
            .mark_bar(cornerRadiusEnd=6)
            .encode(
                x=alt.X("Coverage:Q", scale=alt.Scale(domain=[0, 100]), title="Coverage (%)"),
                y=alt.Y("Objective:N", sort="-x", title=""),
                color=alt.Color("Priority:N", scale=alt.Scale(domain=["HIGH", "MEDIUM", "LOW"], range=["#38BDF8", "#818CF8", "#64748B"])),
                tooltip=["Objective", "Priority", "Status", "Coverage"],
            )
            .properties(height=260)
        )
        st.altair_chart(chart, use_container_width=True)


def _render_idea_workspace(repo: SQLiteRepository) -> None:
    st.header("Idea Input Workspace")
    st.write("Describe **any** idea in natural language—software, hardware, healthcare, agriculture, services, or interdisciplinary concepts.")

    preset = st.selectbox("Optional example idea", ["(Write my own)"] + SAMPLE_IDEAS)
    default_text = "" if preset == "(Write my own)" else preset
    idea_text = st.text_area(
        "Your Idea Description",
        value=default_text,
        height=130,
        placeholder="Example: A mobile tool that helps local repair shops diagnose appliance faults offline...",
    )

    col1, col2, col3, col4 = st.columns(4)
    max_iters = col1.slider("Max Iterations", 1, 8, 5)
    max_calls = col2.slider("Max Tool Calls", 2, 25, 15)
    max_cost = col3.slider("Max Cost Units", 4, 50, 30)
    target_cov = col4.slider("Target Coverage", 0.50, 1.00, 0.80, step=0.05)

    if st.button("Run Autonomous Research", type="primary"):
        if not idea_text.strip():
            st.error("Please enter an idea description before starting research.")
            return
        with st.spinner("Agent interpreting idea, planning, executing tools, and evaluating gaps..."):
            config = AgentConfig(
                max_iterations=max_iters,
                max_tool_calls=max_calls,
                max_cost_units=max_cost,
                target_coverage_threshold=target_cov,
            )
            agent = AutonomousResearchAgent(config=config, repository=repo)
            budget = ResearchBudget(
                max_iterations=max_iters,
                max_tool_calls=max_calls,
                max_cost_units=max_cost,
            )
            state = agent.run(idea_text.strip(), budget=budget)
            st.session_state["active_state"] = state
        st.success(
            f"Run `{state.run_id}` finished with status **{state.status.value}** "
            f"({state.coverage.overall_score:.0%} coverage across {state.budget.current_iteration} iteration(s))."
        )


def _render_research_activity(state: AgentState) -> None:
    st.header("Research Activity & Agent Decisions")
    _render_mock_banner(state)

    st.subheader("Agent Decision Trace")
    for dec in state.decisions:
        st.markdown(
            f'<div class="ms-card"><strong>[Iteration {dec.iteration} · {dec.stage.upper()}]</strong> '
            f'{dec.decision}<br/><span style="color:#9CA3AF;">Rationale: {dec.rationale}</span></div>',
            unsafe_allow_html=True,
        )

    st.subheader("Executed Tool Actions")
    if state.executed_actions:
        act_df = pd.DataFrame(
            [
                {
                    "Iteration": a.iteration,
                    "Tool": a.tool_name,
                    "Query": a.query,
                    "Cost": a.cost_units,
                    "Evidence Added": a.evidence_count,
                    "Success": a.success,
                }
                for a in state.executed_actions
            ]
        )
        st.dataframe(act_df, use_container_width=True, hide_index=True)
    else:
        st.info("No tool actions executed.")


def _render_research_plan(state: AgentState) -> None:
    st.header("Dynamic Research Plan & Gaps")
    _render_mock_banner(state)

    st.caption(f"Plan revisions from gap-driven replanning: **{state.plan.revision_count}**")

    if state.plan.tasks:
        task_df = pd.DataFrame(
            [
                {
                    "ID": t.id,
                    "Iteration Created": t.created_in_iteration,
                    "Dimension": t.dimension,
                    "Priority": t.priority.value,
                    "Status": t.status.value,
                    "Query": t.query,
                    "Rationale": t.rationale,
                }
                for t in state.plan.tasks
            ]
        )
        st.dataframe(task_df, use_container_width=True, hide_index=True)

    st.subheader("Detected Research Gaps")
    if state.coverage.gaps:
        for gap in state.coverage.gaps:
            st.warning(f"[{gap.priority.value.upper()} · {gap.gap_type.value}] {gap.description}")
    else:
        st.success("No unresolved gaps detected.")


def _render_competitor_profiles(state: AgentState) -> None:
    st.header("Competitor & Alternative Profiles")
    _render_mock_banner(state)

    if not state.competitors:
        st.info("No competitor or alternative profiles were discovered in this run.")
        return

    filter_type = st.multiselect(
        "Filter by solution type",
        options=[s.value for s in SolutionType],
        default=[s.value for s in SolutionType],
    )

    for profile in state.competitors.values():
        if profile.solution_type.value not in filter_type:
            continue
        missing = profile.missing_facets()
        with st.expander(
            f"{profile.name} — {profile.solution_type.value.replace('_', ' ').title()}",
            expanded=True,
        ):
            st.write(profile.summary)
            col1, col2 = st.columns(2)
            col1.markdown(f"**Target Audience:** {', '.join(profile.target_audience) or 'Unknown'}")
            col1.markdown(f"**Business Model:** {profile.business_model or 'Unknown'}")
            col1.markdown(f"**Pricing:** {profile.pricing_summary or 'Unknown'}")
            col2.markdown(f"**Capabilities:** {', '.join(profile.capabilities) or 'Unknown'}")
            col2.markdown(f"**Strengths:** {', '.join(profile.strengths) or 'Unknown'}")
            col2.markdown(f"**Limitations:** {', '.join(profile.limitations) or 'Unknown'}")
            if missing:
                st.caption(f"Uninvestigated facets: {', '.join(missing)}")


def _render_comparison_matrix(state: AgentState) -> None:
    st.header("Competitive Comparison Matrix")
    _render_mock_banner(state)

    if not state.final_analysis or not state.final_analysis.competitive.comparison_matrix:
        st.info("No comparison matrix generated for this run.")
        return

    comp = state.final_analysis.competitive
    rows = [
        {
            "Solution": r.entity_name,
            "Type": r.solution_type,
            "Capabilities": ", ".join(r.capabilities) or "Unknown",
            "Target Audience": ", ".join(r.target_audience) or "Unknown",
            "Business Model": r.business_model,
            "Pricing": r.pricing,
        }
        for r in comp.comparison_matrix
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    col1, col2 = st.columns(2)
    col1.subheader("Shared Capabilities")
    col1.write(", ".join(comp.shared_capabilities) or "None identified")
    col2.subheader("Differentiating / Proposed")
    col2.write(", ".join(comp.differentiating_capabilities) or "None identified")


def _render_opportunity_analysis(state: AgentState) -> None:
    st.header("Opportunity & Risk Analysis")
    _render_mock_banner(state)

    if not state.final_analysis:
        st.info("No final analysis available.")
        return

    opp = state.final_analysis.opportunity_risk
    col1, col2 = st.columns(2)
    with col1:
        _render_insight_list("Differentiation Opportunities", opp.differentiation_opportunities)
        _render_insight_list("Underserved Requirements", opp.underserved_requirements)
        _render_insight_list("Feature Gaps", opp.feature_gaps)
    with col2:
        _render_insight_list("User Pain Points", opp.user_pain_points)
        _render_insight_list("Identified Risks", opp.risks)
        _render_insight_list("Constraints & Validation Assumptions", opp.constraints)


def _render_report(state: AgentState) -> None:
    st.header("Structured Intelligence Report")
    _render_mock_banner(state)

    if not state.report:
        st.info("No report generated.")
        return

    st.download_button(
        label="Download Markdown Report",
        data=state.report.markdown,
        file_name=f"marketscout_{state.run_id}.md",
        mime="text/markdown",
    )

    for section in state.report.sections:
        with st.expander(section.title, expanded=True):
            st.markdown(section.content_markdown)


def _render_history(repo: SQLiteRepository) -> None:
    st.header("Saved Research History")
    runs = repo.list_runs(limit=50)
    if not runs:
        st.info("No saved runs found in local SQLite storage yet.")
        return

    df = pd.DataFrame(runs)
    st.dataframe(df, use_container_width=True, hide_index=True)

    run_ids = [r["run_id"] for r in runs]
    selected = st.selectbox("Select a run to inspect", run_ids)
    col1, col2 = st.columns([1, 4])
    if col1.button("Load Selected Run"):
        loaded = repo.get_run(selected)
        if loaded:
            st.session_state["active_state"] = loaded
            st.success(f"Loaded run `{selected}` into active workspace.")
    if col2.button("Delete Selected Run"):
        if repo.delete_run(selected):
            st.warning(f"Deleted run `{selected}`.")
            st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="MarketScout AI",
        page_icon="🧭",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _apply_dark_theme_css()
    repo = _get_repo()

    if "active_state" not in st.session_state:
        recent = repo.list_runs(limit=1)
        st.session_state["active_state"] = repo.get_run(recent[0]["run_id"]) if recent else None

    state: AgentState | None = st.session_state.get("active_state")

    st.sidebar.title("MarketScout AI")
    st.sidebar.caption("Phase 1 · Offline Autonomous Agent")
    page = st.sidebar.radio(
        "Workspace",
        [
            "Dashboard",
            "Idea Input Workspace",
            "Research Activity",
            "Research Plan",
            "Competitor Profiles",
            "Comparison Matrix",
            "Opportunity Analysis",
            "Research Report",
            "Saved History",
        ],
    )

    if page == "Dashboard":
        _render_dashboard(state, repo)
    elif page == "Idea Input Workspace":
        _render_idea_workspace(repo)
    elif page == "Saved History":
        _render_history(repo)
    elif state is None:
        st.info("Run an idea in **Idea Input Workspace** or load a saved run first.")
    elif page == "Research Activity":
        _render_research_activity(state)
    elif page == "Research Plan":
        _render_research_plan(state)
    elif page == "Competitor Profiles":
        _render_competitor_profiles(state)
    elif page == "Comparison Matrix":
        _render_comparison_matrix(state)
    elif page == "Opportunity Analysis":
        _render_opportunity_analysis(state)
    elif page == "Research Report":
        _render_report(state)


if __name__ == "__main__":
    main()
