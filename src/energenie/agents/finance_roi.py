"""Finance & ROI specialist agent."""

from typing import Optional

from energenie.calculators.finance_calc import calculate_finance_roi
from energenie.models.bill import BillData
from energenie.models.calculations import (
    FinanceConfig,
    FinanceROIResult,
    SolarSizingResult,
    VerifiedPolicySubsidy,
)
from energenie.models.recommendation import AgentStatus, SpecialistAgentOutput


class FinanceROIAgent:
    """Specialist agent for CapEx, savings, payback period, and verified subsidy checks."""

    name = "Finance & ROI"

    def run(
        self,
        bill: BillData,
        solar: SolarSizingResult,
        config: Optional[FinanceConfig] = None,
        verified_subsidy: Optional[VerifiedPolicySubsidy] = None,
    ) -> tuple[FinanceROIResult, SpecialistAgentOutput]:
        """Run deterministic financial analysis and return structured agent output."""
        result = calculate_finance_roi(
            bill=bill,
            solar=solar,
            config=config,
            verified_subsidy=verified_subsidy,
        )
        payback_str = (
            f"{result.simple_payback_years} years ({result.simple_payback_months} months)"
            if result.simple_payback_years is not None
            else "N/A"
        )
        summary = (
            f"Net investment INR {result.net_investment_inr:,.0f} with est. monthly savings "
            f"INR {result.gross_monthly_savings_inr:,.0f} and simple payback of {payback_str}. "
            f"Annual solar generation {solar.estimated_annual_generation_kwh:,.0f} kWh: "
            f"{result.self_consumed_annual_kwh:,.0f} kWh self-consumed at retail tariff "
            f"INR {result.tariff_used_inr_per_kwh:.2f}/kWh (INR {result.self_consumption_annual_savings_inr:,.0f}/yr) "
            f"and {result.exported_annual_kwh:,.0f} kWh exported at export tariff "
            f"INR {result.export_tariff_used_inr_per_kwh:.2f}/kWh (INR {result.export_annual_revenue_inr:,.0f}/yr)."
        )
        output = SpecialistAgentOutput(
            agent_name=self.name,
            status=AgentStatus.SUCCESS,
            summary=summary,
            key_metrics=result.model_dump(),
            recommendations=[result.subsidy_notes],
            assumptions=result.assumptions_and_limitations,
        )
        return result, output
