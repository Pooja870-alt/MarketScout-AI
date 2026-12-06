"""Unit tests for MockResearchProvider, ToolRegistry, and the 7 research tools."""

import sys
from pathlib import Path
import unittest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from marketscout.models import ResearchTask
from marketscout.tools import (
    MockResearchProvider,
    ResearchProvider,
    build_default_registry,
)


class TestToolsAndMockProvider(unittest.TestCase):
    """Verify mock dataset matching, provenance tagging, and scoped tool behavior."""

    def setUp(self) -> None:
        self.provider = MockResearchProvider()
        self.registry = build_default_registry()

    def test_provider_conforms_to_protocol_and_is_mock(self) -> None:
        self.assertIsInstance(self.provider, ResearchProvider)
        self.assertTrue(self.provider.is_mock)

    def test_registry_contains_all_seven_tools(self) -> None:
        names = set(self.registry.names())
        self.assertEqual(
            names,
            {
                "competitor_discovery",
                "alternative_discovery",
                "capability_investigation",
                "feature_comparison",
                "business_pricing",
                "audience_pain_points",
                "risk_limitation",
            },
        )

    def test_competitor_discovery_leaves_deep_facets_missing_for_enrichment(self) -> None:
        tool = self.registry.get("competitor_discovery")
        self.assertIsNotNone(tool)
        task = ResearchTask(
            id="t1",
            objective_id="obj1",
            dimension="competitors",
            query="offline solar soil sensor farmers irrigation",
        )
        result = tool.execute(task, known_entities={}, provider=self.provider)
        self.assertGreaterEqual(len(result.competitor_updates), 1)
        self.assertTrue(all(ev.provenance.is_mock for ev in result.evidence_items))

        first = result.competitor_updates[0]
        self.assertIn("business_model_pricing", first.missing_facets())
        self.assertIn("capabilities", first.missing_facets())

    def test_alternative_discovery_returns_status_quo_substitutes_even_for_novel_ideas(self) -> None:
        tool = self.registry.get("alternative_discovery")
        task = ResearchTask(
            id="t_alt",
            objective_id="obj_alt",
            dimension="alternatives",
            query="quantum algae acoustic bioreactor",
        )
        result = tool.execute(task, known_entities={}, provider=self.provider)
        self.assertGreaterEqual(len(result.competitor_updates), 1)
        self.assertTrue(
            all(p.solution_type.value == "alternative_solution" for p in result.competitor_updates)
        )

    def test_feature_comparison_requires_two_entities(self) -> None:
        tool = self.registry.get("feature_comparison")
        self.assertEqual(tool.metadata.requires_entities, 2)
        task = ResearchTask(
            id="t_cmp",
            objective_id="obj_cmp",
            dimension="capabilities",
            query="compare code review tools",
            target_entity_ids=["mock_codeguard_ai", "mock_lintstack_oss"],
        )
        result = tool.execute(task, known_entities={}, provider=self.provider)
        self.assertEqual(len(result.evidence_items), 1)
        self.assertEqual(result.evidence_items[0].fact_type, "feature_comparison")


if __name__ == "__main__":
    unittest.main()
