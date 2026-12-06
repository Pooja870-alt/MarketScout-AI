"""Runtime configuration defaults for MarketScout AI."""

from pydantic import BaseModel, Field


class AgentConfig(BaseModel):
    """Configuration governing autonomous loop limits and thresholds."""

    max_iterations: int = Field(default=5, ge=1)
    max_tool_calls: int = Field(default=15, ge=1)
    max_cost_units: int = Field(default=30, ge=1)
    target_coverage_threshold: float = Field(default=0.80, ge=0.1, le=1.0)
    max_stall_iterations: int = Field(default=2, ge=1)
    min_evidence_per_objective: int = Field(default=2, ge=1)
    max_tasks_per_iteration: int = Field(default=3, ge=1)
    mock_dataset_path: str = "data/mock_landscape.json"
    sqlite_db_path: str = "data/marketscout.db"
