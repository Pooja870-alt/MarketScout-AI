"""Unit tests for Milestone 2: HeuristicIdeaInterpreter and RuleBasedResearchPlanner."""

import sys
from pathlib import Path
import unittest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from marketscout.agent import (
    HeuristicIdeaInterpreter,
    IdeaInterpreter,
    ResearchPlanner,
    RuleBasedResearchPlanner,
)
from marketscout.models import GapType, Priority, ResearchGap


class TestInterpreterAndPlanner(unittest.TestCase):
    """Verify domain-agnostic interpretation and adaptive planning across diverse ideas."""

    def setUp(self) -> None:
        self.interpreter = HeuristicIdeaInterpreter()
        self.planner = RuleBasedResearchPlanner()

    def test_protocol_conformance(self) -> None:
        self.assertIsInstance(self.interpreter, IdeaInterpreter)
        self.assertIsInstance(self.planner, ResearchPlanner)

    def test_empty_idea_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            self.interpreter.interpret("   \n\t ")

    def test_diverse_ideas_produce_distinct_interpretations_and_plans(self) -> None:
        saas_idea = (
            "An AI code review assistant for small engineering teams that automates "
            "security checks and detects architectural regressions via a B2B subscription."
        )
        agri_hardware_idea = (
            "An offline solar-powered soil sensor kit for rural smallholder farmers "
            "to monitor crop moisture without internet connectivity."
        )
        social_idea = (
            "A nonprofit community literacy and vocational coaching program for underserved "
            "youth using peer mentoring and donated tablets."
        )

        interp_saas = self.interpreter.interpret(saas_idea)
        interp_agri = self.interpreter.interpret(agri_hardware_idea)
        interp_social = self.interpreter.interpret(social_idea)

        # Target audiences and open domains differ meaningfully
        self.assertTrue(any("engineering" in a.lower() for a in interp_saas.target_audience))
        self.assertTrue(any("farmer" in a.lower() for a in interp_agri.target_audience))
        self.assertTrue(any("youth" in a.lower() for a in interp_social.target_audience))

        self.assertIn("software / digital tooling", interp_saas.potential_domains)
        self.assertIn("physical product / hardware", interp_agri.potential_domains)
        self.assertIn("social impact / community access", interp_social.potential_domains)

        # Uncertainties adapt to hardware/rural vs AI/SaaS
        self.assertTrue(
            any("manufacturing" in u.lower() for u in interp_agri.uncertainties)
        )
        self.assertTrue(
            any("data quality" in u.lower() for u in interp_saas.uncertainties)
        )

        # Plans diverge in dimensions, queries, and risk priorities
        objs_saas, plan_saas = self.planner.create_plan(interp_saas)
        objs_agri, plan_agri = self.planner.create_plan(interp_agri)
        objs_social, plan_social = self.planner.create_plan(interp_social)

        dims_saas = {o.dimension for o in objs_saas}
        dims_social = {o.dimension for o in objs_social}
        self.assertIn("business_model_pricing", dims_saas)
        self.assertIn("sustainability_funding", dims_social)

        # Hardware + agriculture should elevate risks_constraints to HIGH priority
        agri_risk_obj = next(o for o in objs_agri if o.dimension == "risks_constraints")
        self.assertEqual(agri_risk_obj.priority, Priority.HIGH)

        # Generated task queries contain idea-specific keywords, not identical templates
        saas_queries = {t.query for t in plan_saas.tasks}
        agri_queries = {t.query for t in plan_agri.tasks}
        self.assertTrue(saas_queries.isdisjoint(agri_queries))

    def test_unconventional_interdisciplinary_idea_supported(self) -> None:
        idea = (
            "Bio-acoustic beehive monitoring stickers paired with local beekeeper co-op alerts "
            "to reduce colony collapse without expensive lab testing."
        )
        interpreted = self.interpreter.interpret(idea)
        objectives, plan = self.planner.create_plan(interpreted)

        self.assertGreaterEqual(len(objectives), 4)
        self.assertGreaterEqual(len(plan.tasks), 4)
        self.assertIn("expensive lab testing", interpreted.problem_statement.lower())
        self.assertTrue(
            any("beehive" in d or "bio-acoustic" in d for d in interpreted.potential_domains)
        )

    def test_replan_creates_targeted_non_duplicate_tasks(self) -> None:
        idea = "Portable water quality test strip reader for rural clinics."
        interpreted = self.interpreter.interpret(idea)
        objectives, plan = self.planner.create_plan(interpreted)
        initial_count = len(plan.tasks)

        gaps = [
            ResearchGap(
                id="gap_1",
                objective_id=objectives[0].id,
                entity_id="comp_aquacheck",
                gap_type=GapType.SHALLOW_ENTITY_PROFILE,
                description="Missing pricing and business model for comp_aquacheck",
                priority=Priority.HIGH,
                suggested_dimension="business_model_pricing",
            ),
            ResearchGap(
                id="gap_2",
                gap_type=GapType.MISSING_ALTERNATIVES,
                description="No non-digital or manual workaround alternatives found yet",
                priority=Priority.MEDIUM,
                suggested_dimension="alternatives",
            ),
        ]

        added_first = self.planner.replan(
            interpreted=interpreted,
            objectives=objectives,
            plan=plan,
            gaps=gaps,
            iteration=1,
        )
        self.assertEqual(len(added_first), 2)
        self.assertEqual(plan.revision_count, 1)
        self.assertEqual(len(plan.tasks), initial_count + 2)
        self.assertEqual(added_first[0].target_entity_ids, ["comp_aquacheck"])
        self.assertIn("business_pricing", added_first[0].preferred_tool_hints)

        # Calling replan again with identical unresolved gaps should not duplicate tasks
        added_second = self.planner.replan(
            interpreted=interpreted,
            objectives=objectives,
            plan=plan,
            gaps=gaps,
            iteration=2,
        )
        self.assertEqual(len(added_second), 0)
        self.assertEqual(plan.revision_count, 1)


if __name__ == "__main__":
    unittest.main()
