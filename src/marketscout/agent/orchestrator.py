"""Stateful autonomous research loop orchestrator."""

from typing import Protocol

from marketscout.agent.evaluator import RuleBasedCoverageEvaluator
from marketscout.agent.interpreter import HeuristicIdeaInterpreter
from marketscout.agent.planner import RuleBasedResearchPlanner
from marketscout.agent.protocols import (
    CoverageEvaluator,
    IdeaInterpreter,
    ResearchPlanner,
    ToolSelector,
)
from marketscout.agent.tool_selector import ScoringToolSelector
from marketscout.config import AgentConfig
from marketscout.models import (
    AgentState,
    ExecutedAction,
    FinalAnalysis,
    ObjectiveStatus,
    Priority,
    ResearchBudget,
    ResearchReport,
    RunStatus,
    TaskStatus,
    ToolSelectionRecord,
)
from marketscout.tools import MockResearchProvider, ResearchProvider, ToolRegistry, build_default_registry


class CompetitiveAnalyzerProtocol(Protocol):
    def analyze(self, state: AgentState): ...


class OpportunityAnalyzerProtocol(Protocol):
    def analyze(self, state: AgentState): ...


class ReportGeneratorProtocol(Protocol):
    def generate(self, state: AgentState) -> ResearchReport: ...


class RunRepositoryProtocol(Protocol):
    def save_run(self, state: AgentState) -> None: ...


class AutonomousResearchAgent:
    """Coordinates idea interpretation, planning, tool execution, gap detection, and replanning."""

    def __init__(
        self,
        config: AgentConfig | None = None,
        interpreter: IdeaInterpreter | None = None,
        planner: ResearchPlanner | None = None,
        tool_selector: ToolSelector | None = None,
        registry: ToolRegistry | None = None,
        provider: ResearchProvider | None = None,
        evaluator: CoverageEvaluator | None = None,
        competitive_analyzer: CompetitiveAnalyzerProtocol | None = None,
        opportunity_analyzer: OpportunityAnalyzerProtocol | None = None,
        report_generator: ReportGeneratorProtocol | None = None,
        repository: RunRepositoryProtocol | None = None,
    ) -> None:
        self.config = config or AgentConfig()
        self.interpreter = interpreter or HeuristicIdeaInterpreter()
        self.planner = planner or RuleBasedResearchPlanner()
        self.tool_selector = tool_selector or ScoringToolSelector()
        self.registry = registry or build_default_registry()
        self.provider = provider or MockResearchProvider(self.config.mock_dataset_path)
        self.evaluator = evaluator or RuleBasedCoverageEvaluator(
            min_evidence_per_objective=self.config.min_evidence_per_objective
        )
        self._competitive_analyzer = competitive_analyzer
        self._opportunity_analyzer = opportunity_analyzer
        self._report_generator = report_generator
        self._repository = repository

    def run(
        self, raw_idea: str, budget: ResearchBudget | None = None
    ) -> AgentState:
        """Execute a complete autonomous research run and return the final AgentState."""
        active_budget = budget or ResearchBudget(
            max_iterations=self.config.max_iterations,
            max_tool_calls=self.config.max_tool_calls,
            max_cost_units=self.config.max_cost_units,
        )
        state = AgentState(original_idea=raw_idea, budget=active_budget)

        # 1. Idea Interpretation
        state.status = RunStatus.INTERPRETING
        interpreted = self.interpreter.interpret(raw_idea)
        state.interpreted_idea = interpreted
        state.log_decision(
            stage="interpretation",
            decision=f"Interpreted idea across {len(interpreted.potential_domains)} open domain tag(s)",
            rationale=(
                f"Identified {len(interpreted.capabilities)} capability cue(s) and "
                f"{len(interpreted.uncertainties)} uncertainty(ies)."
            ),
            metadata={"domains": interpreted.potential_domains},
        )

        # 2. Initial Research Planning
        state.status = RunStatus.PLANNING
        objectives, plan = self.planner.create_plan(interpreted)
        state.objectives = objectives
        state.plan = plan
        state.log_decision(
            stage="planning",
            decision=f"Created initial plan with {len(objectives)} objectives and {len(plan.tasks)} tasks",
            rationale="Prioritized dimensions and uncertainties extracted from interpreted idea.",
        )

        # 3. Autonomous Iterative Loop
        stall_iterations = 0
        termination_reason = "Completed planned research loop."

        while state.budget.can_continue():
            state.budget.current_iteration += 1
            iteration = state.budget.current_iteration
            state.status = RunStatus.RESEARCHING

            pending = state.plan.pending_tasks()
            if not pending:
                state.coverage, state.unanswered_questions = self.evaluator.evaluate(state)
                if not state.coverage.gaps:
                    termination_reason = "All tasks completed and no research gaps remain."
                    break

                # Attempt replanning before declaring stall
                added = self._attempt_replan(state, iteration)
                if not added:
                    termination_reason = "No pending tasks remain and replanning yielded no new tasks."
                    break
                pending = state.plan.pending_tasks()

            batch = pending[: self.config.max_tasks_per_iteration]
            new_evidence_count = 0

            for task in batch:
                if not state.budget.can_continue(include_iteration_limit=False):
                    termination_reason = (
                        state.budget.exhaustion_reason(include_iteration_limit=False)
                        or "Budget exhausted."
                    )
                    break

                choice = self.tool_selector.select_tool(task, state, self.registry)
                if choice is None:
                    # Check if waiting on discovery tasks vs permanently unrunnable
                    has_discovery_pending = any(
                        t.id != task.id and "competitor_discovery" in t.preferred_tool_hints
                        for t in state.plan.pending_tasks()
                    )
                    if has_discovery_pending:
                        state.log_decision(
                            stage="tool_selection",
                            decision=f"Deferred task '{task.id}'",
                            rationale="Waiting for entity discovery prerequisites or higher-priority tasks.",
                        )
                    else:
                        state.plan.mark_task_status(task.id, TaskStatus.SKIPPED)
                        state.log_decision(
                            stage="tool_selection",
                            decision=f"Skipped task '{task.id}'",
                            rationale="No eligible unused tool fits remaining budget or preconditions.",
                        )
                    continue

                tool, score, rationale = choice
                if not state.budget.can_continue(
                    next_cost=tool.metadata.cost_units,
                    include_iteration_limit=False,
                ):
                    termination_reason = (
                        state.budget.exhaustion_reason(
                            next_cost=tool.metadata.cost_units,
                            include_iteration_limit=False,
                        )
                        or "Cost budget insufficient."
                    )
                    break

                state.selected_tools.append(
                    ToolSelectionRecord(
                        iteration=iteration,
                        task_id=task.id,
                        tool_name=tool.metadata.name,
                        score=score,
                        rationale=rationale,
                    )
                )
                state.log_decision(
                    stage="tool_selection",
                    decision=f"Selected '{tool.metadata.name}' for task '{task.id}'",
                    rationale=rationale,
                    metadata={"query": task.query, "score": score},
                )

                new_evidence_count += self._execute_tool_task(state, task, tool, iteration)

            # 4. Evaluate Research Coverage & Detect Gaps
            state.coverage, state.unanswered_questions = self.evaluator.evaluate(state)
            high_gaps = [
                g for g in state.coverage.gaps if g.priority == Priority.HIGH and not g.resolved
            ]
            state.log_decision(
                stage="evaluation",
                decision=f"Iteration {iteration} coverage: {state.coverage.overall_score:.0%}",
                rationale=(
                    f"Detected {len(state.coverage.gaps)} gap(s) "
                    f"({len(high_gaps)} high priority)."
                ),
                metadata={"overall_score": state.coverage.overall_score},
            )

            # 5. Stopping Criterion A: Sufficient Coverage
            if (
                state.coverage.overall_score >= self.config.target_coverage_threshold
                and not high_gaps
            ):
                termination_reason = (
                    f"Reached target coverage ({state.coverage.overall_score:.0%} >= "
                    f"{self.config.target_coverage_threshold:.0%}) with no high-priority gaps."
                )
                break

            # 6. Replanning if needed
            added_tasks: list = []
            if state.coverage.gaps and state.budget.can_continue():
                added_tasks = self._attempt_replan(state, iteration)

            # 7. Stopping Criterion B: Stall Guard
            if new_evidence_count == 0 and not added_tasks and not state.plan.pending_tasks():
                stall_iterations += 1
                if stall_iterations >= self.config.max_stall_iterations:
                    termination_reason = (
                        f"Stopped after {stall_iterations} consecutive iteration(s) "
                        "without new evidence or replanned tasks."
                    )
                    break
            else:
                stall_iterations = 0

            if not state.budget.can_continue():
                termination_reason = state.budget.exhaustion_reason() or "Budget exhausted."
                break
        else:
            termination_reason = state.budget.exhaustion_reason() or "Research budget exhausted."

        state.log_decision(
            stage="termination",
            decision="Exited autonomous research loop",
            rationale=termination_reason,
            metadata={
                "iterations_used": state.budget.current_iteration,
                "tool_calls_used": state.budget.tool_calls_used,
                "cost_units_used": state.budget.cost_units_used,
            },
        )

        # Mark remaining incomplete objectives as UNRESOLVED when loop stops early
        for obj in state.objectives:
            if obj.status in {ObjectiveStatus.UNEXPLORED, ObjectiveStatus.PARTIAL}:
                obj.status = ObjectiveStatus.UNRESOLVED

        # 8. Post-Research Competitive & Opportunity/Risk Analysis + Report
        state.status = RunStatus.ANALYZING
        self._finalize_analysis_and_report(state)

        exhausted = state.budget.exhaustion_reason() is not None
        if exhausted and state.coverage.overall_score < self.config.target_coverage_threshold:
            state.status = RunStatus.BUDGET_EXHAUSTED
        else:
            state.status = RunStatus.COMPLETED

        if self._repository is not None:
            self._repository.save_run(state)

        return state

    def _execute_tool_task(
        self, state: AgentState, task, tool, iteration: int
    ) -> int:
        state.plan.mark_task_status(task.id, TaskStatus.IN_PROGRESS)
        try:
            result = tool.execute(task, state.competitors, self.provider)
            for profile in result.competitor_updates:
                state.upsert_competitor(profile)
            added = state.add_evidence(result.evidence_items)
            touched = [p.id for p in result.competitor_updates]

            state.record_action(
                ExecutedAction(
                    iteration=iteration,
                    task_id=task.id,
                    tool_name=tool.metadata.name,
                    query=task.query,
                    cost_units=tool.metadata.cost_units,
                    evidence_count=added,
                    entities_touched=touched,
                    success=True,
                )
            )
            state.plan.mark_task_status(task.id, TaskStatus.COMPLETED)
            return added
        except Exception as exc:  # Defensive boundary around pluggable tools
            state.record_action(
                ExecutedAction(
                    iteration=iteration,
                    task_id=task.id,
                    tool_name=tool.metadata.name,
                    query=task.query,
                    cost_units=tool.metadata.cost_units,
                    evidence_count=0,
                    success=False,
                    error_message=str(exc),
                )
            )
            state.plan.mark_task_status(task.id, TaskStatus.FAILED)
            state.log_decision(
                stage="execution_error",
                decision=f"Tool '{tool.metadata.name}' failed on task '{task.id}'",
                rationale=str(exc),
            )
            return 0

    def _attempt_replan(self, state: AgentState, iteration: int) -> list:
        if state.interpreted_idea is None:
            return []

        pending_dims = {t.dimension for t in state.plan.pending_tasks()}
        actionable_gaps = [
            gap
            for gap in state.coverage.gaps
            if not gap.resolved
            and (
                gap.entity_id is not None
                or gap.suggested_dimension not in pending_dims
                or gap.priority == Priority.HIGH
            )
        ]
        if not actionable_gaps:
            return []

        added = self.planner.replan(
            interpreted=state.interpreted_idea,
            objectives=state.objectives,
            plan=state.plan,
            gaps=actionable_gaps,
            iteration=iteration,
        )
        if added:
            state.status = RunStatus.REPLANNING
            state.log_decision(
                stage="replanning",
                decision=f"Replanned {len(added)} targeted follow-up task(s)",
                rationale=(
                    "Addressed gaps: "
                    + "; ".join(t.rationale for t in added[:3])
                ),
                metadata={"new_task_ids": [t.id for t in added]},
            )
        return added

    def _finalize_analysis_and_report(self, state: AgentState) -> None:
        # Lazy imports keep agent core independent when custom analyzers are injected
        from marketscout.analysis.competitive import CompetitiveAnalyzer
        from marketscout.analysis.opportunity_risk import OpportunityRiskAnalyzer
        from marketscout.reporting.generator import ReportGenerator

        comp_analyzer = self._competitive_analyzer or CompetitiveAnalyzer()
        opp_analyzer = self._opportunity_analyzer or OpportunityRiskAnalyzer()
        reporter = self._report_generator or ReportGenerator()

        competitive = comp_analyzer.analyze(state)
        opp_risk, patterns = opp_analyzer.analyze(state)
        state.final_analysis = FinalAnalysis(
            competitive=competitive,
            opportunity_risk=opp_risk,
            observed_patterns=patterns,
        )
        state.report = reporter.generate(state)
