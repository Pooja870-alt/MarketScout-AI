"""Dynamic rule-based research planner and gap-driven replanner."""

import re

from marketscout.models import (
    GapType,
    InterpretedIdea,
    ObjectiveStatus,
    Priority,
    ResearchGap,
    ResearchObjective,
    ResearchPlan,
    ResearchTask,
)

_DIMENSION_TOOL_HINTS: dict[str, list[str]] = {
    "competitors": ["competitor_discovery"],
    "alternatives": ["alternative_discovery"],
    "capabilities": ["capability_investigation", "feature_comparison"],
    "business_model_pricing": ["business_pricing"],
    "sustainability_funding": ["business_pricing"],
    "audience_pain_points": ["audience_pain_points"],
    "risks_constraints": ["risk_limitation"],
}

_STOP_QUERY_WORDS = frozenset(
    {
        "physical", "product", "hardware", "software", "digital", "tooling",
        "service", "operations", "social", "impact", "community", "access",
        "interdisciplinary", "emerging",
    }
)


class RuleBasedResearchPlanner:
    """Builds idea-specific research plans and adapts them from detected gaps."""

    def create_plan(
        self, interpreted: InterpretedIdea
    ) -> tuple[list[ResearchObjective], ResearchPlan]:
        """Translate an InterpretedIdea into prioritized objectives and concrete tasks."""
        objectives: list[ResearchObjective] = []
        tasks: list[ResearchTask] = []

        anchor_terms = self._build_anchor_terms(interpreted)
        audience_phrase = self._primary_audience_phrase(interpreted)

        for idx, dim in enumerate(interpreted.research_dimensions, start=1):
            obj_id = f"obj_{idx}_{dim.name}"
            priority = self._determine_dimension_priority(dim.name, interpreted)
            expected = self._expected_info_for_dimension(dim.name)

            objective = ResearchObjective(
                id=obj_id,
                title=f"Investigate {dim.name.replace('_', ' ')}",
                dimension=dim.name,
                questions=list(dim.key_questions),
                expected_information=expected,
                priority=priority,
                coverage_score=0.0,
                status=ObjectiveStatus.UNEXPLORED,
            )
            objectives.append(objective)

            query = self._build_query_for_dimension(
                dim.name, anchor_terms, audience_phrase, interpreted
            )
            tasks.append(
                ResearchTask(
                    id=f"task_0_{idx}_{dim.name}",
                    objective_id=obj_id,
                    dimension=dim.name,
                    query=query,
                    expected_information="; ".join(expected),
                    priority=priority,
                    preferred_tool_hints=list(_DIMENSION_TOOL_HINTS.get(dim.name, [])),
                    created_in_iteration=0,
                    rationale=dim.rationale or f"Initial investigation of {dim.name}.",
                )
            )

        plan = ResearchPlan()
        plan.add_tasks(tasks, is_replan=False)
        return objectives, plan

    def replan(
        self,
        interpreted: InterpretedIdea,
        objectives: list[ResearchObjective],
        plan: ResearchPlan,
        gaps: list[ResearchGap],
        iteration: int,
    ) -> list[ResearchTask]:
        """Create targeted follow-up tasks for unresolved gaps without duplicating work."""
        existing_signatures = {
            (task.dimension, self._normalize(task.query)) for task in plan.tasks
        }
        anchor_terms = self._build_anchor_terms(interpreted)
        new_tasks: list[ResearchTask] = []

        for idx, gap in enumerate(gaps, start=1):
            if gap.resolved:
                continue

            dimension = gap.suggested_dimension
            objective_id = gap.objective_id or self._find_objective_for_dimension(
                objectives, dimension
            )

            query, hints, target_entities = self._formulate_gap_task(
                gap, anchor_terms, interpreted
            )
            signature = (dimension, self._normalize(query))
            if signature in existing_signatures:
                continue

            existing_signatures.add(signature)
            task = ResearchTask(
                id=f"task_{iteration}_{idx}_{dimension}",
                objective_id=objective_id,
                dimension=dimension,
                query=query,
                expected_information=gap.description,
                priority=gap.priority,
                preferred_tool_hints=hints,
                target_entity_ids=target_entities,
                created_in_iteration=iteration,
                rationale=f"Replan for {gap.gap_type.value}: {gap.description}",
            )
            new_tasks.append(task)

        if new_tasks:
            plan.add_tasks(new_tasks, is_replan=True)
        return new_tasks

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join(text.lower().split())

    def _build_anchor_terms(self, interpreted: InterpretedIdea) -> list[str]:
        """Collect concise domain and capability keywords unique to the idea."""
        terms: list[str] = []
        for domain in interpreted.potential_domains:
            for word in re.findall(r"[a-zA-Z0-9\-]+", domain.lower()):
                if word not in _STOP_QUERY_WORDS and word not in terms and len(word) >= 3:
                    terms.append(word)

        for cap in interpreted.capabilities[:3]:
            for word in re.findall(r"[a-zA-Z0-9\-]+", cap.lower()):
                if word not in terms and len(word) >= 4:
                    terms.append(word)
                    if len(terms) >= 8:
                        return terms
        return terms[:8] or ["solution"]

    @staticmethod
    def _primary_audience_phrase(interpreted: InterpretedIdea) -> str:
        if interpreted.target_audience:
            first = interpreted.target_audience[0]
            if "unspecified" not in first.lower():
                return first
        return "target users"

    def _determine_dimension_priority(
        self, dimension: str, interpreted: InterpretedIdea
    ) -> Priority:
        uncertainty_blob = " ".join(interpreted.uncertainties).lower()

        if dimension in {"competitors", "audience_pain_points"}:
            return Priority.HIGH
        if dimension == "risks_constraints" and (
            "regulatory" in uncertainty_blob
            or "manufacturing" in uncertainty_blob
            or "infrastructure" in uncertainty_blob
        ):
            return Priority.HIGH
        if dimension in {"business_model_pricing", "sustainability_funding"} and (
            "monetization" in uncertainty_blob or "funding" in uncertainty_blob
        ):
            return Priority.HIGH
        if dimension in {"alternatives", "capabilities"}:
            return Priority.MEDIUM
        return Priority.MEDIUM

    @staticmethod
    def _expected_info_for_dimension(dimension: str) -> list[str]:
        mapping = {
            "competitors": [
                "Direct and indirect competitors",
                "Positioning and target segments",
            ],
            "alternatives": [
                "Manual workarounds and status-quo substitutes",
                "Adjacent non-obvious solutions",
            ],
            "audience_pain_points": [
                "Key user frustrations and unmet needs",
                "Adoption friction and switching barriers",
            ],
            "capabilities": [
                "Core features across competing solutions",
                "Capability gaps and differentiators",
            ],
            "business_model_pricing": [
                "Pricing structures and revenue models",
                "Cost barriers for target buyers",
            ],
            "sustainability_funding": [
                "Grant, institutional, or hybrid funding patterns",
                "Cost-recovery mechanisms",
            ],
            "risks_constraints": [
                "Operational, technical, or regulatory risks",
                "Known limitations of existing solutions",
            ],
        }
        return mapping.get(dimension, ["Relevant evidence and observations"])

    @staticmethod
    def _build_query_for_dimension(
        dimension: str,
        anchor_terms: list[str],
        audience_phrase: str,
        interpreted: InterpretedIdea,
    ) -> str:
        core = " ".join(anchor_terms[:4])
        caps = " ".join(interpreted.capabilities[:2])
        if dimension == "competitors":
            return f"{core} existing solutions competitors {audience_phrase}".strip()
        if dimension == "alternatives":
            return f"{core} manual workaround alternative solutions {audience_phrase}".strip()
        if dimension == "audience_pain_points":
            return f"{audience_phrase} pain points challenges {core}".strip()
        if dimension == "capabilities":
            return f"{core} capabilities features {caps}".strip()
        if dimension == "business_model_pricing":
            return f"{core} pricing business model monetization".strip()
        if dimension == "sustainability_funding":
            return f"{core} funding sustainability model grants institutional".strip()
        if dimension == "risks_constraints":
            return f"{core} risks limitations regulatory constraints".strip()
        return f"{core} {dimension}".strip()

    @staticmethod
    def _find_objective_for_dimension(
        objectives: list[ResearchObjective], dimension: str
    ) -> str:
        for obj in objectives:
            if obj.dimension == dimension:
                return obj.id
        return objectives[0].id if objectives else "obj_replan"

    def _formulate_gap_task(
        self,
        gap: ResearchGap,
        anchor_terms: list[str],
        interpreted: InterpretedIdea,
    ) -> tuple[str, list[str], list[str]]:
        core = " ".join(anchor_terms[:3])
        dim = gap.suggested_dimension
        hints = list(_DIMENSION_TOOL_HINTS.get(dim, []))
        targets: list[str] = []

        if gap.gap_type == GapType.SHALLOW_ENTITY_PROFILE and gap.entity_id:
            targets = [gap.entity_id]
            if dim in {"business_model_pricing", "sustainability_funding"}:
                query = f"{gap.entity_id} pricing business model revenue"
                hints = ["business_pricing"]
            elif dim == "capabilities":
                query = f"{gap.entity_id} capabilities features comparison"
                hints = ["capability_investigation", "feature_comparison"]
            elif dim == "risks_constraints":
                query = f"{gap.entity_id} limitations risks weaknesses"
                hints = ["risk_limitation"]
            else:
                query = f"{gap.entity_id} {dim.replace('_', ' ')} {core}"
            return query, hints, targets

        if gap.gap_type == GapType.MISSING_ALTERNATIVES:
            return (
                f"{core} indirect substitutes manual status quo workarounds",
                ["alternative_discovery"],
                targets,
            )

        if gap.gap_type == GapType.UNANSWERED_QUESTION:
            topic_words = [
                w for w in re.findall(r"[a-zA-Z0-9\-]+", gap.description.lower())
                if len(w) >= 4
            ][:5]
            return f"{core} {' '.join(topic_words)}".strip(), hints, targets

        audience = self._primary_audience_phrase(interpreted)
        return f"{core} {audience} {dim.replace('_', ' ')}".strip(), hints, targets
