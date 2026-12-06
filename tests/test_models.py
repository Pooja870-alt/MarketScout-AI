"""Unit tests for Milestone 1 domain models, state transitions, and budget guards."""

import sys
from pathlib import Path
import unittest

# Allow running directly with `python -m unittest` without requiring editable install.
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from marketscout.config import AgentConfig
from marketscout.models import (
    AgentState,
    ClaimBasis,
    CompetitorProfile,
    EvidenceItem,
    ExecutedAction,
    GroundedInsight,
    InterpretedIdea,
    Priority,
    ResearchBudget,
    ResearchDimension,
    ResearchObjective,
    ResearchPlan,
    ResearchTask,
    RunStatus,
    SolutionType,
    SourceProvenance,
    TaskStatus,
)


class TestConfigAndModels(unittest.TestCase):
    """Verify Milestone 1 data contracts, invariants, and serialization."""

    def test_config_defaults_are_valid(self) -> None:
        cfg = AgentConfig()
        self.assertGreaterEqual(cfg.max_iterations, 1)
        self.assertGreaterEqual(cfg.max_tool_calls, 1)
        self.assertGreaterEqual(cfg.max_cost_units, 1)
        self.assertAlmostEqual(cfg.target_coverage_threshold, 0.80)

    def test_source_provenance_enforces_mock_disclaimer(self) -> None:
        prov = SourceProvenance(
            source_type="mock_dataset",
            source_id="ent_01",
            source_label="Mock Landscape DB",
            is_mock=True,
            disclaimer="",
        )
        self.assertTrue(prov.is_mock)
        self.assertIn("mock", prov.disclaimer.lower())

    def test_research_budget_guards_all_limits(self) -> None:
        budget = ResearchBudget(max_iterations=3, max_tool_calls=2, max_cost_units=5)
        self.assertTrue(budget.can_continue(next_cost=2))

        budget.consume(cost_units=4, tool_calls=1)
        self.assertEqual(budget.remaining_tool_calls(), 1)
        self.assertEqual(budget.remaining_cost_units(), 1)
        self.assertFalse(budget.can_continue(next_cost=2))
        self.assertIn("cost budget", budget.exhaustion_reason(next_cost=2).lower())

        budget.consume(cost_units=1, tool_calls=1)
        self.assertFalse(budget.can_continue(next_cost=0))
        self.assertIn("tool call limit", budget.exhaustion_reason(next_cost=0).lower())

        iter_budget = ResearchBudget(max_iterations=2, current_iteration=2)
        self.assertFalse(iter_budget.can_continue())
        self.assertIn("iteration limit", iter_budget.exhaustion_reason().lower())

    def test_research_plan_priority_ordering_and_replan_revision(self) -> None:
        plan = ResearchPlan()
        t_low = ResearchTask(
            id="t_low",
            objective_id="obj_1",
            dimension="pricing",
            query="pricing model",
            priority=Priority.LOW,
        )
        t_high = ResearchTask(
            id="t_high",
            objective_id="obj_1",
            dimension="competitors",
            query="direct competitors",
            priority=Priority.HIGH,
        )
        plan.add_tasks([t_low, t_high], is_replan=False)
        self.assertEqual(plan.revision_count, 0)
        self.assertEqual([t.id for t in plan.pending_tasks()], ["t_high", "t_low"])

        t_replan = ResearchTask(
            id="t_replan",
            objective_id="obj_1",
            dimension="risks",
            query="regulatory constraints",
            priority=Priority.HIGH,
            created_in_iteration=1,
        )
        plan.add_tasks([t_replan], is_replan=True)
        self.assertEqual(plan.revision_count, 1)
        self.assertTrue(plan.mark_task_status("t_high", TaskStatus.COMPLETED))
        self.assertEqual([t.id for t in plan.pending_tasks()], ["t_replan", "t_low"])

    def test_competitor_profile_incremental_merge_and_missing_facets(self) -> None:
        initial = CompetitorProfile(
            id="comp_1",
            name="AgriSense",
            solution_type=SolutionType.DIRECT_COMPETITOR,
            summary="Soil moisture sensor network",
            evidence_ids=["ev_1"],
        )
        self.assertEqual(
            initial.missing_facets(),
            ["capabilities", "target_audience", "business_model_pricing", "limitations"],
        )

        enrichment = CompetitorProfile(
            id="comp_1",
            name="AgriSense",
            solution_type=SolutionType.DIRECT_COMPETITOR,
            capabilities=["Soil telemetry", "SMS alerts"],
            target_audience=["Smallholder farms"],
            business_model="Hardware + annual subscription",
            pricing_summary="$120 device + $5/month",
            limitations=["Requires cellular coverage"],
            evidence_ids=["ev_1", "ev_2"],
        )
        initial.merge_from(enrichment)
        self.assertEqual(initial.missing_facets(), [])
        self.assertEqual(initial.evidence_ids, ["ev_1", "ev_2"])
        self.assertEqual(initial.pricing_summary, "$120 device + $5/month")

    def test_agent_state_observability_dedup_and_json_roundtrip(self) -> None:
        state = AgentState(original_idea="Offline solar-powered irrigation advisor for rural farmers")
        state.interpreted_idea = InterpretedIdea(
            raw_idea=state.original_idea,
            summary="Low-power offline irrigation advisory unit",
            problem_statement="Farmers lack timely watering guidance without internet",
            proposed_solution="Solar sensor + local advisory rules",
            target_audience=["Rural smallholder farmers"],
            capabilities=["Offline sensing", "Watering scheduling"],
            potential_domains=["Agriculture", "IoT hardware"],
            research_dimensions=[
                ResearchDimension(
                    name="competitors",
                    description="Existing irrigation sensors and advisory tools",
                )
            ],
            uncertainties=["Unit affordability in low-income regions"],
        )
        state.objectives.append(
            ResearchObjective(
                id="obj_1",
                title="Map existing irrigation alternatives",
                dimension="competitors",
                priority=Priority.HIGH,
            )
        )

        state.log_decision(
            stage="planning",
            decision="Prioritize competitor discovery first",
            rationale="No baseline entities exist in state yet.",
        )
        action = ExecutedAction(
            iteration=1,
            task_id="t_1",
            tool_name="competitor_discovery",
            query="offline irrigation sensor farmers",
            cost_units=2,
            evidence_count=1,
        )
        state.record_action(action)
        self.assertEqual(state.budget.tool_calls_used, 1)
        self.assertEqual(state.budget.cost_units_used, 2)
        self.assertTrue(state.has_executed("competitor_discovery", "  Offline IRRIGATION sensor farmers "))
        self.assertFalse(state.has_executed("pricing_tool", "offline irrigation sensor farmers"))

        ev = EvidenceItem(
            id="ev_1",
            objective_id="obj_1",
            task_id="t_1",
            dimension="competitors",
            fact_type="competitor_summary",
            claim="Mock example competitor targets commercial farms.",
            provenance=SourceProvenance(
                source_type="mock_dataset",
                source_id="mock_agri_01",
                source_label="Mock Agriculture Catalog",
            ),
        )
        self.assertEqual(state.add_evidence([ev, ev]), 1)

        state.upsert_competitor(
            CompetitorProfile(
                id="mock_agri_01",
                name="HydroPulse",
                solution_type=SolutionType.INDIRECT_COMPETITOR,
                summary="Cloud-connected commercial farm controller",
            )
        )
        state.status = RunStatus.RESEARCHING

        serialized = state.model_dump_json()
        restored = AgentState.model_validate_json(serialized)
        self.assertEqual(restored.run_id, state.run_id)
        self.assertEqual(restored.status, RunStatus.RESEARCHING)
        self.assertEqual(restored.budget.cost_units_used, 2)
        self.assertEqual(len(restored.decisions), 1)
        self.assertIn("mock_agri_01", restored.competitors)

        insight = GroundedInsight(
            statement="Commercial sensors depend on cloud connectivity",
            basis=ClaimBasis.OBSERVED_EVIDENCE,
            supporting_evidence_ids=["ev_1"],
            confidence=0.8,
        )
        self.assertEqual(insight.basis, ClaimBasis.OBSERVED_EVIDENCE)


if __name__ == "__main__":
    unittest.main()
