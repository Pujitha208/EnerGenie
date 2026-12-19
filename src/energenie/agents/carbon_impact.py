"""Carbon Impact specialist agent."""

from typing import Optional

from energenie.calculators.carbon_calc import calculate_carbon_impact
from energenie.models.calculations import (
    CarbonConfig,
    CarbonImpactResult,
    SolarSizingResult,
    UsageAnalysisResult,
)
from energenie.models.recommendation import AgentStatus, SpecialistAgentOutput


class CarbonImpactAgent:
    """Specialist agent for Scope 2 baseline and avoided CO2e emissions."""

    name = "Carbon Impact"

    def run(
        self,
        usage: UsageAnalysisResult,
        solar: SolarSizingResult,
        config: Optional[CarbonConfig] = None,
    ) -> tuple[CarbonImpactResult, SpecialistAgentOutput]:
        """Run deterministic carbon impact analysis and return structured agent output."""
        result = calculate_carbon_impact(usage=usage, solar=solar, config=config)
        summary = (
            f"Baseline emissions: {result.baseline_annual_tco2e:.3f} tCO2e/year; "
            f"estimated avoided emissions: {result.avoided_annual_tco2e:.3f} tCO2e/year."
        )
        output = SpecialistAgentOutput(
            agent_name=self.name,
            status=AgentStatus.SUCCESS,
            summary=summary,
            key_metrics=result.model_dump(),
            recommendations=[result.methodology],
            assumptions=[f"Emission factor source: {result.emission_factor_source}"],
        )
        return result, output
