"""Structured representation of a natural-language user idea."""

from pydantic import BaseModel, Field


class ResearchDimension(BaseModel):
    """A facet of the idea landscape that requires investigation."""

    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    rationale: str = ""
    key_questions: list[str] = Field(default_factory=list)


class InterpretedIdea(BaseModel):
    """Domain-agnostic structured breakdown of the user's raw idea."""

    raw_idea: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    problem_statement: str = ""
    proposed_solution: str = ""
    target_audience: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    potential_domains: list[str] = Field(
        default_factory=list,
        description="Free-form domain tags inferred from the idea (not a fixed taxonomy).",
    )
    research_dimensions: list[ResearchDimension] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
