"""SQLite persistence layer for saving and inspecting AgentState runs."""

from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Any

from marketscout.models import AgentState


class SQLiteRepository:
    """Stores complete AgentState JSON snapshots and indexed run metadata in SQLite."""

    def __init__(self, db_path: str | Path = "data/marketscout.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS research_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    original_idea TEXT NOT NULL,
                    idea_summary TEXT NOT NULL,
                    overall_coverage REAL NOT NULL,
                    iterations_used INTEGER NOT NULL,
                    tool_calls_used INTEGER NOT NULL,
                    competitor_count INTEGER NOT NULL,
                    uses_mock_data INTEGER NOT NULL,
                    state_json TEXT NOT NULL
                )
                """
            )

    def save_run(self, state: AgentState) -> None:
        """Insert or update a research run snapshot."""
        summary = state.interpreted_idea.summary if state.interpreted_idea else state.original_idea[:120]
        uses_mock = 1 if (state.report is None or state.report.uses_mock_data) else 0
        payload = state.model_dump_json()

        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO research_runs (
                    run_id, created_at, updated_at, status, original_idea,
                    idea_summary, overall_coverage, iterations_used, tool_calls_used,
                    competitor_count, uses_mock_data, state_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    status = excluded.status,
                    idea_summary = excluded.idea_summary,
                    overall_coverage = excluded.overall_coverage,
                    iterations_used = excluded.iterations_used,
                    tool_calls_used = excluded.tool_calls_used,
                    competitor_count = excluded.competitor_count,
                    uses_mock_data = excluded.uses_mock_data,
                    state_json = excluded.state_json
                """,
                (
                    state.run_id,
                    state.created_at.isoformat(),
                    state.updated_at.isoformat(),
                    state.status.value,
                    state.original_idea,
                    summary,
                    float(state.coverage.overall_score),
                    int(state.budget.current_iteration),
                    int(state.budget.tool_calls_used),
                    len(state.competitors),
                    uses_mock,
                    payload,
                ),
            )

    def get_run(self, run_id: str) -> AgentState | None:
        """Load and deserialize a saved AgentState by run_id."""
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT state_json FROM research_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        return AgentState.model_validate_json(row["state_json"])

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent research runs sorted newest first."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT run_id, created_at, updated_at, status, original_idea,
                       idea_summary, overall_coverage, iterations_used,
                       tool_calls_used, competitor_count, uses_mock_data
                FROM research_runs
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_run(self, run_id: str) -> bool:
        """Delete a run by run_id; returns True if a row was removed."""
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute(
                "DELETE FROM research_runs WHERE run_id = ?",
                (run_id,),
            )
            return cursor.rowcount > 0
