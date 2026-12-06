"""Tests for CompetitiveAnalyzer, OpportunityRiskAnalyzer, ReportGenerator, SQLite, and CLI."""

import sys
import tempfile
from pathlib import Path
import unittest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from marketscout.agent import AutonomousResearchAgent
from marketscout.cli import main as cli_main
from marketscout.config import AgentConfig
from marketscout.models import ClaimBasis
from marketscout.persistence import SQLiteRepository


class TestAnalysisReportPersistence(unittest.TestCase):
    """Verify analysis grounding, adaptive reporting, SQLite round-trips, and CLI."""

    def test_full_pipeline_analysis_report_and_sqlite_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_marketscout.db"
            repo = SQLiteRepository(db_path)
            config = AgentConfig(
                max_iterations=4,
                max_tool_calls=12,
                max_cost_units=25,
                sqlite_db_path=str(db_path),
            )
            agent = AutonomousResearchAgent(config=config, repository=repo)
            state = agent.run(
                "A nonprofit community literacy and vocational coaching program for underserved youth."
            )

            # Competitive analysis populated
            self.assertIsNotNone(state.final_analysis)
            comp = state.final_analysis.competitive
            self.assertGreater(len(comp.comparison_matrix), 0)

            # Opportunity & Risk distinguishes OBSERVED_EVIDENCE vs INFERENCE vs ASSUMPTION
            opp = state.final_analysis.opportunity_risk
            bases = {
                item.basis
                for item in (
                    opp.user_pain_points
                    + opp.risks
                    + opp.feature_gaps
                    + opp.constraints
                    + opp.differentiation_opportunities
                )
            }
            self.assertIn(ClaimBasis.ASSUMPTION, bases)
            self.assertTrue(
                ClaimBasis.OBSERVED_EVIDENCE in bases or ClaimBasis.INFERENCE in bases
            )

            # Report includes prominent mock data disclaimer
            self.assertIsNotNone(state.report)
            self.assertTrue(state.report.uses_mock_data)
            self.assertIn("DEMONSTRATION DATA NOTICE", state.report.markdown)
            self.assertGreaterEqual(len(state.report.sections), 5)

            # SQLite persistence round-trip
            runs = repo.list_runs()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0]["run_id"], state.run_id)

            loaded = repo.get_run(state.run_id)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.run_id, state.run_id)
            self.assertEqual(loaded.original_idea, state.original_idea)
            self.assertEqual(len(loaded.competitors), len(state.competitors))
            self.assertEqual(loaded.report.markdown, state.report.markdown)

            self.assertTrue(repo.delete_run(state.run_id))
            self.assertIsNone(repo.get_run(state.run_id))

    def test_cli_runs_cleanly_without_saving(self) -> None:
        exit_code = cli_main(
            [
                "Reusable QR-tracked food containers for local takeout restaurants.",
                "--max-iterations",
                "2",
                "--max-tool-calls",
                "5",
                "--no-save",
            ]
        )
        self.assertEqual(exit_code, 0)


if __name__ == "__main__":
    unittest.main()
