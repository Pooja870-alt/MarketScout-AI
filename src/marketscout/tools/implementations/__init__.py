"""Concrete research tool implementations and default registry builder."""

from marketscout.tools.implementations.alternative_discovery import AlternativeSolutionTool
from marketscout.tools.implementations.audience_pain_points import AudiencePainPointTool
from marketscout.tools.implementations.business_pricing import BusinessPricingTool
from marketscout.tools.implementations.capability_investigation import CapabilityInvestigationTool
from marketscout.tools.implementations.competitor_discovery import CompetitorDiscoveryTool
from marketscout.tools.implementations.feature_comparison import FeatureComparisonTool
from marketscout.tools.implementations.risk_limitation import RiskLimitationTool
from marketscout.tools.registry import ToolRegistry

__all__ = [
    "AlternativeSolutionTool",
    "AudiencePainPointTool",
    "BusinessPricingTool",
    "CapabilityInvestigationTool",
    "CompetitorDiscoveryTool",
    "FeatureComparisonTool",
    "RiskLimitationTool",
    "build_default_registry",
]


def build_default_registry() -> ToolRegistry:
    """Create a ToolRegistry populated with all built-in modular tools."""
    registry = ToolRegistry()
    for tool in (
        CompetitorDiscoveryTool(),
        AlternativeSolutionTool(),
        CapabilityInvestigationTool(),
        FeatureComparisonTool(),
        BusinessPricingTool(),
        AudiencePainPointTool(),
        RiskLimitationTool(),
    ):
        registry.register(tool)
    return registry
