"""Tool registry for discovering and retrieving modular research tools."""

from marketscout.tools.base import ResearchTool


class ToolRegistry:
    """Central catalog of registered ResearchTool instances."""

    def __init__(self) -> None:
        self._tools: dict[str, ResearchTool] = {}

    def register(self, tool: ResearchTool) -> None:
        """Register a tool instance by its unique metadata.name."""
        self._tools[tool.metadata.name] = tool

    def get(self, name: str) -> ResearchTool | None:
        """Fetch a registered tool by name."""
        return self._tools.get(name)

    def all_tools(self) -> list[ResearchTool]:
        """Return all registered tools in insertion order."""
        return list(self._tools.values())

    def names(self) -> list[str]:
        """Return all registered tool names."""
        return list(self._tools.keys())
