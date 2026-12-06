"""Abstract protocol interfaces for swappable reasoning, selection, and evaluation."""

from typing import Protocol, runtime_checkable

from marketscout.models import (
    AgentState,
    InterpretedIdea,
    ResearchCoverage,
    ResearchGap,
    ResearchObjective,
    ResearchPlan,
    ResearchTask,
    UnansweredQuestion,
)
from marketscout.tools import ResearchTool, ToolRegistry


@runtime_checkable
class IdeaInterpreter(Protocol):
    """Transforms a raw natural-language idea into a structured representation."""

    def interpret(self, raw_idea: str) -> InterpretedIdea:
        """Analyze raw_idea and return a structured InterpretedIdea."""
        ...


@runtime_checkable
class ResearchPlanner(Protocol):
    """Creates initial research plans and adapts them when gaps are detected."""

    def create_plan(
        self, interpreted: InterpretedIdea
    ) -> tuple[list[ResearchObjective], ResearchPlan]:
        """Generate initial research objectives and an ordered ResearchPlan."""
        ...

    def replan(
        self,
        interpreted: InterpretedIdea,
        objectives: list[ResearchObjective],
        plan: ResearchPlan,
        gaps: list[ResearchGap],
        iteration: int,
    ) -> list[ResearchTask]:
        """Produce targeted follow-up tasks to resolve detected research gaps."""
        ...


@runtime_checkable
class ToolSelector(Protocol):
    """Selects the most appropriate research tool for a pending task given current state."""

    def select_tool(
        self, task: ResearchTask, state: AgentState, registry: ToolRegistry
    ) -> tuple[ResearchTool, float, str] | None:
        """Return (tool, score, rationale) or None if no eligible tool can run now."""
        ...


@runtime_checkable
class CoverageEvaluator(Protocol):
    """Evaluates how well collected evidence satisfies objectives and identifies gaps."""

    def evaluate(
        self, state: AgentState
    ) -> tuple[ResearchCoverage, list[UnansweredQuestion]]:
        """Return updated ResearchCoverage and UnansweredQuestion list."""
        ...
