"""Post-research competitive analysis, opportunity/risk synthesis, and report models."""

from enum import Enum

from pydantic import BaseModel, Field


class ClaimBasis(str, Enum):
    """Distinguishes directly observed evidence from reasoning deductions and assumptions."""

    OBSERVED_EVIDENCE = "observed_evidence"
    INFERENCE = "inference"
    ASSUMPTION = "assumption"


class GroundedInsight(BaseModel):
    """A finding, inference, or assumption with explicit epistemic basis."""

    statement: str = Field(..., min_length=1)
    basis: ClaimBasis
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class FeatureComparisonRow(BaseModel):
    """Normalized row for side-by-side competitive comparison."""

    entity_id: str
    entity_name: str
    solution_type: str
    capabilities: list[str] = Field(default_factory=list)
    target_audience: list[str] = Field(default_factory=list)
    business_model: str = "Unknown"
    pricing: str = "Unknown"


class CompetitiveAnalysis(BaseModel):
    """Structured competitive landscape breakdown."""

    direct_competitors: list[str] = Field(default_factory=list)
    indirect_competitors: list[str] = Field(default_factory=list)
    alternative_solutions: list[str] = Field(default_factory=list)
    shared_capabilities: list[str] = Field(default_factory=list)
    differentiating_capabilities: list[str] = Field(default_factory=list)
    comparison_matrix: list[FeatureComparisonRow] = Field(default_factory=list)
    audience_overlap_notes: list[GroundedInsight] = Field(default_factory=list)
    business_model_notes: list[GroundedInsight] = Field(default_factory=list)


class OpportunityRiskAnalysis(BaseModel):
    """Structured synthesis of opportunities, gaps, constraints, and risks."""

    differentiation_opportunities: list[GroundedInsight] = Field(default_factory=list)
    underserved_requirements: list[GroundedInsight] = Field(default_factory=list)
    feature_gaps: list[GroundedInsight] = Field(default_factory=list)
    user_pain_points: list[GroundedInsight] = Field(default_factory=list)
    constraints: list[GroundedInsight] = Field(default_factory=list)
    risks: list[GroundedInsight] = Field(default_factory=list)
    unanswered_questions: list[str] = Field(default_factory=list)


class FinalAnalysis(BaseModel):
    """Combined analytical output produced after research completes."""

    competitive: CompetitiveAnalysis
    opportunity_risk: OpportunityRiskAnalysis
    observed_patterns: list[GroundedInsight] = Field(default_factory=list)


class ReportSection(BaseModel):
    """A single adaptive section inside the final intelligence report."""

    key: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    content_markdown: str = ""


class ResearchReport(BaseModel):
    """Final structured research report with mandatory data provenance notice."""

    run_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    uses_mock_data: bool = True
    data_disclaimer: str = (
        "DEMONSTRATION NOTICE: Findings in this report are derived from a local "
        "mock research dataset and heuristic analysis, not real-world market data."
    )
    sections: list[ReportSection] = Field(default_factory=list)
    markdown: str = ""
