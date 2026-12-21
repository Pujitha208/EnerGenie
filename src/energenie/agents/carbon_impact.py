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
            f"Baseline emissions: {result.baseline_annual_tco2e:.3f} tCO2e/year ({result.baseline_annual_kgco2e:,.0f} kgCO2e/year); "
            f"estimated avoided emissions: {result.avoided_annual_tco2e:.3f} tCO2e/year ({result.avoided_annual_kgco2e:,.0f} kgCO2e/year)."
        )
        assumptions = [
            f"Emission factor: {result.emission_factor_tco2_per_mwh} tCO2/MWh — {result.emission_factor_source}",
            "CEA reports grid emission factors in tCO2/MWh; Scope 2 estimates treat tCO2 as approximately equivalent to tCO2e (excluding minor non-CO2 gases).",
            "Historical billing consumption is annualized (365-day year) using the configured historical FY 2022–23 grid emission factor.",
            "Estimated avoided emissions are indicative Scope 2 reductions and do not constitute verified carbon credits.",
        ]
        output = SpecialistAgentOutput(
            agent_name=self.name,
            status=AgentStatus.SUCCESS,
            summary=summary,
            key_metrics=result.model_dump(),
            recommendations=[result.methodology],
            assumptions=assumptions,
        )
        return result, output
