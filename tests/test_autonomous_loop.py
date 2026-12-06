"""End-to-end tests for tool selection, gap evaluation, replanning, and loop termination."""

import sys
from pathlib import Path
import unittest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from marketscout.agent import (
    AutonomousResearchAgent,
    RuleBasedCoverageEvaluator,
    ScoringToolSelector,
)
from marketscout.config import AgentConfig
from marketscout.models import (
    AgentState,
    CompetitorProfile,
    ResearchBudget,
    ResearchTask,
    RunStatus,
    SolutionType,
)
from marketscout.tools import ResearchProvider, ResearchTool, ToolMetadata, build_default_registry


class _FailingTool(ResearchTool):
    @property
    def metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="failing_tool",
            description="Test tool that raises an error.",
            supported_dimensions=["competitors"],
            cost_units=1,
        )

    def execute(
        self,
        task: ResearchTask,
        known_entities: dict[str, CompetitorProfile],
        provider: ResearchProvider,
    ):
        raise RuntimeError("Simulated provider timeout")


class TestAutonomousLoop(unittest.TestCase):
    """Verify real autonomous decision-making, replanning, and stopping criteria."""

    def test_tool_selector_enforces_entity_preconditions_and_dedup(self) -> None:
        registry = build_default_registry()
        selector = ScoringToolSelector()
        state = AgentState(original_idea="AI code review assistant for small teams")

        cmp_task = ResearchTask(
            id="t_cmp",
            objective_id="obj_1",
            dimension="capabilities",
            query="compare code review capabilities",
            preferred_tool_hints=["feature_comparison"],
        )
        # With 0 entities, feature_comparison (requires_entities=2) cannot run; capability_investigation runs instead
        choice = selector.select_tool(cmp_task, state, registry)
        self.assertIsNotNone(choice)
        self.assertEqual(choice[0].metadata.name, "capability_investigation")

        # Add 2 entities; feature_comparison becomes eligible
        state.upsert_competitor(
            CompetitorProfile(
                id="mock_codeguard_ai",
                name="CodeGuard AI",
                solution_type=SolutionType.DIRECT_COMPETITOR,
            )
        )
        state.upsert_competitor(
            CompetitorProfile(
                id="mock_lintstack_oss",
                name="LintStack OSS",
                solution_type=SolutionType.INDIRECT_COMPETITOR,
            )
        )
        choice_after = selector.select_tool(cmp_task, state, registry)
        self.assertIsNotNone(choice_after)
        self.assertEqual(choice_after[0].metadata.name, "feature_comparison")

    def test_autonomous_loop_runs_multi_iteration_replanning_and_completes(self) -> None:
        config = AgentConfig(
            max_iterations=5,
            max_tool_calls=15,
            max_cost_units=30,
            target_coverage_threshold=0.78,
            max_tasks_per_iteration=3,
        )
        agent = AutonomousResearchAgent(config=config)
        state = agent.run(
            "An offline solar-powered soil sensor kit for rural smallholder farmers "
            "to monitor crop moisture without internet connectivity."
        )

        self.assertIn(state.status, {RunStatus.COMPLETED, RunStatus.BUDGET_EXHAUSTED})
        self.assertIsNotNone(state.interpreted_idea)
        self.assertGreaterEqual(state.budget.current_iteration, 2)
        self.assertGreater(len(state.competitors), 0)
        self.assertGreater(len(state.evidence), 3)
        self.assertGreater(len(state.decisions), 3)
        self.assertIsNotNone(state.final_analysis)
        self.assertIsNotNone(state.report)
        self.assertTrue(state.report.uses_mock_data)

        # Ensure no exact duplicate (tool_name, normalized_query) succeeded twice
        seen_pairs = [
            (a.tool_name, " ".join(a.query.lower().split()))
            for a in state.executed_actions
            if a.success
        ]
        self.assertEqual(len(seen_pairs), len(set(seen_pairs)))

    def test_tight_budget_halts_gracefully_with_budget_exhausted(self) -> None:
        config = AgentConfig(
            max_iterations=2,
            max_tool_calls=2,
            max_cost_units=4,
            target_coverage_threshold=0.95,
            max_tasks_per_iteration=2,
        )
        agent = AutonomousResearchAgent(config=config)
        budget = ResearchBudget(max_iterations=2, max_tool_calls=2, max_cost_units=4)
        state = agent.run(
            "An AI code review assistant for small engineering teams via B2B subscription.",
            budget=budget,
        )

        self.assertLessEqual(state.budget.tool_calls_used, 2)
        self.assertLessEqual(state.budget.cost_units_used, 4)
        self.assertEqual(state.status, RunStatus.BUDGET_EXHAUSTED)
        self.assertTrue(
            any(d.stage == "termination" for d in state.decisions)
        )

    def test_coverage_evaluator_detects_shallow_profiles_and_triggers_replan(self) -> None:
        config = AgentConfig(
            max_iterations=4,
            max_tool_calls=12,
            max_cost_units=25,
            target_coverage_threshold=0.90,
            max_tasks_per_iteration=2,
        )
        agent = AutonomousResearchAgent(config=config)
        state = agent.run("Portable water quality test strip reader for rural clinics.")

        self.assertGreaterEqual(state.plan.revision_count, 1)
        self.assertTrue(
            any(d.stage == "replanning" for d in state.decisions),
            "Expected replanning decision to be logged when shallow competitor profiles exist.",
        )

    def test_tool_exception_is_recorded_without_crashing_agent(self) -> None:
        registry = build_default_registry()
        registry.register(_FailingTool())
        evaluator = RuleBasedCoverageEvaluator()
        self.assertIsNotNone(evaluator)

        config = AgentConfig(max_iterations=1, max_tool_calls=2, max_cost_units=4)
        agent = AutonomousResearchAgent(config=config, registry=registry)
        # Inject a high-priority hint to force failing_tool on a direct run check
        state = AgentState(original_idea="Test error resilience")
        task = ResearchTask(
            id="t_fail",
            objective_id="obj_1",
            dimension="competitors",
            query="test resilience",
            preferred_tool_hints=["failing_tool"],
        )
        state.plan.add_tasks([task])
        added = agent._execute_tool_task(state, task, _FailingTool(), iteration=1)
        self.assertEqual(added, 0)
        self.assertFalse(state.executed_actions[0].success)
        self.assertIn("timeout", state.executed_actions[0].error_message.lower())


if __name__ == "__main__":
    unittest.main()
