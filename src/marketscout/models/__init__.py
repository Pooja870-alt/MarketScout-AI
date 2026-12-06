"""Domain data contracts for MarketScout AI."""

from marketscout.models.analysis import (
    ClaimBasis,
    CompetitiveAnalysis,
    FeatureComparisonRow,
    FinalAnalysis,
    GroundedInsight,
    OpportunityRiskAnalysis,
    ReportSection,
    ResearchReport,
)
from marketscout.models.evidence import (
    CompetitorProfile,
    EvidenceItem,
    SolutionType,
    SourceProvenance,
)
from marketscout.models.idea import InterpretedIdea, ResearchDimension
from marketscout.models.planning import (
    ObjectiveStatus,
    Priority,
    ResearchObjective,
    ResearchPlan,
    ResearchTask,
    TaskStatus,
)
from marketscout.models.state import (
    AgentDecision,
    AgentState,
    ExecutedAction,
    GapType,
    ResearchBudget,
    ResearchCoverage,
    ResearchGap,
    RunStatus,
    ToolSelectionRecord,
    UnansweredQuestion,
)

__all__ = [
    "AgentDecision",
    "AgentState",
    "ClaimBasis",
    "CompetitiveAnalysis",
    "CompetitorProfile",
    "EvidenceItem",
    "ExecutedAction",
    "FeatureComparisonRow",
    "FinalAnalysis",
    "GapType",
    "GroundedInsight",
    "InterpretedIdea",
    "ObjectiveStatus",
    "OpportunityRiskAnalysis",
    "Priority",
    "ReportSection",
    "ResearchBudget",
    "ResearchCoverage",
    "ResearchDimension",
    "ResearchGap",
    "ResearchObjective",
    "ResearchPlan",
    "ResearchReport",
    "ResearchTask",
    "RunStatus",
    "SolutionType",
    "SourceProvenance",
    "TaskStatus",
    "ToolSelectionRecord",
    "UnansweredQuestion",
]
