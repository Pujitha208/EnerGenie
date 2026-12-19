"""Usage Analyzer specialist agent."""

from energenie.calculators.usage_calc import analyze_usage
from energenie.models.bill import BillData
from energenie.models.calculations import UsageAnalysisResult
from energenie.models.recommendation import AgentStatus, SpecialistAgentOutput


class UsageAnalyzerAgent:
    """Specialist agent for electricity consumption, demand, and anomaly analysis."""

    name = "Usage Analyzer"

    def run(self, bill: BillData) -> tuple[UsageAnalysisResult, SpecialistAgentOutput]:
        """Run deterministic usage analysis and return structured agent output."""
        result = analyze_usage(bill)
        summary = (
            f"Consumed {result.total_kwh:,.0f} kWh over {result.billing_days} days "
            f"(avg {result.avg_daily_kwh:,.1f} kWh/day; effective rate INR {result.effective_rate_inr_per_kwh:.2f}/kWh)."
        )
        output = SpecialistAgentOutput(
            agent_name=self.name,
            status=AgentStatus.SUCCESS,
            summary=summary,
            key_metrics=result.model_dump(),
            recommendations=result.anomalies + result.saving_opportunities,
            assumptions=[f"Monthly projection normalized to 30 days from {bill.billing_days}-day billing cycle."],
        )
        return result, output
