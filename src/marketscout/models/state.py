"""Observable, serializable AgentState and budget/decision tracking models."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from marketscout.models.analysis import FinalAnalysis, ResearchReport
from marketscout.models.evidence import CompetitorProfile, EvidenceItem, utc_now
from marketscout.models.idea import InterpretedIdea
from marketscout.models.planning import Priority, ResearchObjective, ResearchPlan


class RunStatus(str, Enum):
    """Lifecycle states of an autonomous research run."""

    INITIALIZED = "initialized"
    INTERPRETING = "interpreting"
    PLANNING = "planning"
    RESEARCHING = "researching"
    REPLANNING = "replanning"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    FAILED = "failed"


class GapType(str, Enum):
    """Categories of research gaps detected during coverage evaluation."""

    MISSING_DIMENSION = "missing_dimension"
    SHALLOW_ENTITY_PROFILE = "shallow_entity_profile"
    MISSING_ALTERNATIVES = "missing_alternatives"
    LOW_CONFIDENCE = "low_confidence"
    UNANSWERED_QUESTION = "unanswered_question"


class ResearchGap(BaseModel):
    """A specific gap or weakness identified by the coverage evaluator."""

    id: str = Field(..., min_length=1)
    objective_id: str | None = None
    entity_id: str | None = None
    gap_type: GapType
    description: str = Field(..., min_length=1)
    priority: Priority = Priority.MEDIUM
    suggested_dimension: str = Field(..., min_length=1)
    resolved: bool = False


class UnansweredQuestion(BaseModel):
    """A research question that remains insufficiently answered."""

    id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    objective_id: str | None = None
    priority: Priority = Priority.MEDIUM
    reason_unresolved: str = "Not yet investigated"


class ResearchCoverage(BaseModel):
    """Quantifies how well collected evidence satisfies research objectives."""

    overall_score: float = Field(default=0.0, ge=0.0, le=1.0)
    objective_scores: dict[str, float] = Field(default_factory=dict)
    gaps: list[ResearchGap] = Field(default_factory=list)


class ResearchBudget(BaseModel):
    """Enforces hard bounds on iterations, tool calls, and abstract cost units."""

    max_iterations: int = Field(default=5, ge=1)
    current_iteration: int = Field(default=0, ge=0)
    max_tool_calls: int = Field(default=15, ge=1)
    tool_calls_used: int = Field(default=0, ge=0)
    max_cost_units: int = Field(default=30, ge=1)
    cost_units_used: int = Field(default=0, ge=0)

    def remaining_iterations(self) -> int:
        return max(0, self.max_iterations - self.current_iteration)

    def remaining_tool_calls(self) -> int:
        return max(0, self.max_tool_calls - self.tool_calls_used)

    def remaining_cost_units(self) -> int:
        return max(0, self.max_cost_units - self.cost_units_used)

    def exhaustion_reason(
        self, next_cost: int = 1, include_iteration_limit: bool = True
    ) -> str | None:
        """Return a human-readable exhaustion reason if limits prevent another call."""
        if include_iteration_limit and self.current_iteration >= self.max_iterations:
            return f"Reached iteration limit ({self.max_iterations})."
        if self.tool_calls_used >= self.max_tool_calls:
            return f"Reached tool call limit ({self.max_tool_calls})."
        if self.cost_units_used + next_cost > self.max_cost_units:
            return (
                f"Insufficient cost budget ({self.remaining_cost_units()} remaining, "
                f"{next_cost} needed)."
            )
        return None

    def can_continue(
        self, next_cost: int = 1, include_iteration_limit: bool = True
    ) -> bool:
        """Return True if another iteration/tool action can run within budget."""
        return (
            self.exhaustion_reason(
                next_cost=next_cost,
                include_iteration_limit=include_iteration_limit,
            )
            is None
        )

    def consume(self, cost_units: int = 1, tool_calls: int = 1) -> None:
        """Record budget consumption from a tool execution."""
        self.tool_calls_used += max(0, tool_calls)
        self.cost_units_used += max(0, cost_units)


class ToolSelectionRecord(BaseModel):
    """Records why a particular tool was chosen for a research task."""

    iteration: int = Field(ge=0)
    task_id: str
    tool_name: str
    score: float = 0.0
    rationale: str = ""


class ExecutedAction(BaseModel):
    """Audit record of a single tool invocation."""

    action_id: str = Field(default_factory=lambda: f"act_{uuid4().hex[:8]}")
    iteration: int = Field(ge=0)
    task_id: str | None = None
    tool_name: str = Field(..., min_length=1)
    query: str = ""
    cost_units: int = Field(default=1, ge=0)
    evidence_count: int = Field(default=0, ge=0)
    entities_touched: list[str] = Field(default_factory=list)
    success: bool = True
    error_message: str | None = None
    executed_at: datetime = Field(default_factory=utc_now)


class AgentDecision(BaseModel):
    """Explicit reasoning trace entry explaining a control-flow decision."""

    iteration: int = Field(ge=0)
    stage: str = Field(..., min_length=1)
    decision: str = Field(..., min_length=1)
    rationale: str = Field(..., min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)


class AgentState(BaseModel):
    """Complete, serializable state of a single MarketScout AI research run."""

    run_id: str = Field(default_factory=lambda: f"run_{uuid4().hex[:10]}")
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    status: RunStatus = RunStatus.INITIALIZED

    original_idea: str = Field(..., min_length=1)
    interpreted_idea: InterpretedIdea | None = None
    objectives: list[ResearchObjective] = Field(default_factory=list)
    plan: ResearchPlan = Field(default_factory=ResearchPlan)

    selected_tools: list[ToolSelectionRecord] = Field(default_factory=list)
    executed_actions: list[ExecutedAction] = Field(default_factory=list)
    competitors: dict[str, CompetitorProfile] = Field(default_factory=dict)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    unanswered_questions: list[UnansweredQuestion] = Field(default_factory=list)

    coverage: ResearchCoverage = Field(default_factory=ResearchCoverage)
    budget: ResearchBudget = Field(default_factory=ResearchBudget)
    decisions: list[AgentDecision] = Field(default_factory=list)

    final_analysis: FinalAnalysis | None = None
    report: ResearchReport | None = None

    def log_decision(
        self,
        stage: str,
        decision: str,
        rationale: str,
        metadata: dict[str, Any] | None = None,
    ) -> AgentDecision:
        """Append an observable decision record anchored to the current iteration."""
        entry = AgentDecision(
            iteration=self.budget.current_iteration,
            stage=stage,
            decision=decision,
            rationale=rationale,
            metadata=metadata or {},
        )
        self.decisions.append(entry)
        self.updated_at = utc_now()
        return entry

    def record_action(self, action: ExecutedAction) -> None:
        """Record an executed tool action and deduct its budget cost."""
        self.executed_actions.append(action)
        self.budget.consume(cost_units=action.cost_units, tool_calls=1)
        self.updated_at = utc_now()

    def has_executed(self, tool_name: str, query: str) -> bool:
        """Check whether an identical normalized (tool_name, query) already succeeded."""
        norm_query = " ".join(query.lower().split())
        return any(
            act.success
            and act.tool_name == tool_name
            and " ".join(act.query.lower().split()) == norm_query
            for act in self.executed_actions
        )

    def add_evidence(self, items: list[EvidenceItem]) -> int:
        """Add unique evidence items by ID and return the count newly added."""
        existing_ids = {item.id for item in self.evidence}
        added = 0
        for item in items:
            if item.id not in existing_ids:
                self.evidence.append(item)
                existing_ids.add(item.id)
                added += 1
        if added:
            self.updated_at = utc_now()
        return added

    def upsert_competitor(self, profile: CompetitorProfile) -> None:
        """Insert or incrementally enrich a competitor/alternative profile."""
        existing = self.competitors.get(profile.id)
        if existing is None:
            self.competitors[profile.id] = profile
        else:
            existing.merge_from(profile)
        self.updated_at = utc_now()
