"""State-aware modular tool selector."""

from marketscout.models import AgentState, ResearchTask
from marketscout.tools import ResearchTool, ToolRegistry


class ScoringToolSelector:
    """Scores candidate tools by dimension match, preconditions, facets, and budget."""

    def select_tool(
        self, task: ResearchTask, state: AgentState, registry: ToolRegistry
    ) -> tuple[ResearchTool, float, str] | None:
        """Choose the highest-scoring eligible tool for `task`, or None to defer/skip."""
        candidates: list[tuple[float, ResearchTool, list[str]]] = []
        known_count = len(state.competitors)
        remaining_cost = state.budget.remaining_cost_units()

        for tool in registry.all_tools():
            meta = tool.metadata
            if meta.cost_units > remaining_cost:
                continue
            if known_count < meta.requires_entities:
                continue
            if state.has_executed(meta.name, task.query):
                continue

            dim_match = task.dimension in meta.supported_dimensions
            hint_match = meta.name in task.preferred_tool_hints
            if not dim_match and not hint_match:
                continue

            score = 0.0
            reasons: list[str] = []

            if dim_match:
                score += 4.0
                reasons.append(f"supports dimension '{task.dimension}'")
            if hint_match:
                score += 3.0
                reasons.append("matches planner tool hint")

            # Reward tools that fill missing facets on targeted entities
            if task.target_entity_ids and meta.target_facets:
                facet_hits = 0
                for eid in task.target_entity_ids:
                    profile = state.competitors.get(eid)
                    if profile is not None:
                        missing = set(profile.missing_facets())
                        facet_hits += len(missing & set(meta.target_facets))
                if facet_hits > 0:
                    score += 2.0 * facet_hits
                    reasons.append(f"fills {facet_hits} missing entity facet(s)")

            # Prefer entity-specific comparison once multiple competitors exist
            if meta.requires_entities > 0 and known_count >= meta.requires_entities:
                score += 1.0
                reasons.append(f"entity precondition met ({known_count} known)")

            # When budget is tight, favor lower-cost tools
            if remaining_cost <= 6:
                score -= 0.5 * meta.cost_units
                reasons.append("adjusted for tight remaining budget")

            candidates.append((score, tool, reasons))

        if not candidates:
            return None

        candidates.sort(key=lambda item: item[0], reverse=True)
        best_score, best_tool, best_reasons = candidates[0]
        rationale = f"Selected '{best_tool.metadata.name}' ({'; '.join(best_reasons)})."
        return best_tool, round(best_score, 2), rationale
