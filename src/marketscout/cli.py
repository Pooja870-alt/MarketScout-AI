"""Command-line interface for running MarketScout AI locally."""

import argparse
from pathlib import Path
import sys

# Ensure `src/` is importable when invoked directly as a script
_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from marketscout.agent import AutonomousResearchAgent
from marketscout.config import AgentConfig
from marketscout.models import ResearchBudget
from marketscout.persistence import SQLiteRepository


def main(argv: list[str] | None = None) -> int:
    """Run an autonomous research session from the command line."""
    parser = argparse.ArgumentParser(
        prog="marketscout",
        description="MarketScout AI — Autonomous domain-agnostic idea research agent (offline mock phase).",
    )
    parser.add_argument("idea", help="Natural-language description of the idea to investigate.")
    parser.add_argument("--max-iterations", type=int, default=5, help="Maximum loop iterations.")
    parser.add_argument("--max-tool-calls", type=int, default=15, help="Maximum tool executions.")
    parser.add_argument("--max-cost", type=int, default=30, help="Maximum cost units.")
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Do not save the run into local SQLite history.",
    )
    args = parser.parse_args(argv)

    config = AgentConfig(
        max_iterations=args.max_iterations,
        max_tool_calls=args.max_tool_calls,
        max_cost_units=args.max_cost,
    )
    repo = None if args.no_save else SQLiteRepository(config.sqlite_db_path)
    agent = AutonomousResearchAgent(config=config, repository=repo)

    budget = ResearchBudget(
        max_iterations=args.max_iterations,
        max_tool_calls=args.max_tool_calls,
        max_cost_units=args.max_cost,
    )
    state = agent.run(args.idea, budget=budget)

    print("=" * 72)
    print(f"Run ID      : {state.run_id}")
    print(f"Status      : {state.status.value}")
    print(
        f"Budget Used : {state.budget.current_iteration}/{state.budget.max_iterations} iters, "
        f"{state.budget.tool_calls_used}/{state.budget.max_tool_calls} calls, "
        f"{state.budget.cost_units_used}/{state.budget.max_cost_units} cost"
    )
    print(f"Coverage    : {state.coverage.overall_score:.0%}")
    print(f"Competitors : {len(state.competitors)} | Evidence Items: {len(state.evidence)}")
    print(f"Plan Revs   : {state.plan.revision_count}")
    print("=" * 72)
    print("\n--- Decision Trace ---")
    for dec in state.decisions:
        print(f"[Iter {dec.iteration} | {dec.stage}] {dec.decision} -> {dec.rationale}")

    if state.report:
        print("\n" + state.report.markdown)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
