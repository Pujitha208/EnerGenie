"""Solar Sizing specialist agent."""

from typing import Optional

from energenie.calculators.solar_calc import calculate_solar_sizing
from energenie.models.bill import FacilityProfile
from energenie.models.calculations import SolarSizingConfig, SolarSizingResult, UsageAnalysisResult
from energenie.models.recommendation import AgentStatus, SpecialistAgentOutput


class SolarSizingAgent:
    """Specialist agent for rooftop solar PV capacity, generation, area, and cost sizing."""

    name = "Solar Sizing"

    def run(
        self,
        usage: UsageAnalysisResult,
        facility: Optional[FacilityProfile] = None,
        config: Optional[SolarSizingConfig] = None,
    ) -> tuple[SolarSizingResult, SpecialistAgentOutput]:
        """Run deterministic solar sizing and return structured agent output."""
        result = calculate_solar_sizing(usage=usage, facility=facility, config=config)
        summary = (
            f"Recommended {result.recommended_capacity_kw} kW rooftop solar PV "
            f"(est. {result.estimated_monthly_generation_kwh:,.0f} kWh/month, "
            f"area {result.required_rooftop_sqm:,.0f} sq. m, "
            f"est. cost INR {result.estimated_installation_cost_inr:,.0f})."
        )
        output = SpecialistAgentOutput(
            agent_name=self.name,
            status=AgentStatus.SUCCESS,
            summary=summary,
            key_metrics=result.model_dump(),
            recommendations=result.grid_and_consumption_notes,
            assumptions=result.assumptions,
        )
        return result, output
