"""Unit and integration tests for the four specialist agents and Central Orchestrator."""

from energenie.agents.carbon_impact import CarbonImpactAgent
from energenie.agents.finance_roi import FinanceROIAgent
from energenie.agents.orchestrator import EnergyOrchestrator
from energenie.agents.solar_sizing import SolarSizingAgent
from energenie.agents.usage_analyzer import UsageAnalyzerAgent
from energenie.models.bill import BillData
from energenie.models.recommendation import AgentStatus


def _sample_bill() -> BillData:
    return BillData(
        consumer_name="Apex Textiles",
        billing_days=30,
        units_kwh=12000.0,
        bill_amount_inr=118500.0,
        tariff_rate_inr_per_kwh=8.50,
        power_factor=0.86,
    )


def test_orchestrator_runs_all_four_agents() -> None:
    """Verify Central Orchestrator coordinates all four specialist agents."""
    orchestrator = EnergyOrchestrator()
    result = orchestrator.run(bill=_sample_bill(), missing_bill_fields=["max_demand_kva"])

    assert result.failed_agents == []
    assert set(result.agent_outputs.keys()) == {
        "Usage Analyzer",
        "Solar Sizing",
        "Finance & ROI",
        "Carbon Impact",
    }
    for out in result.agent_outputs.values():
        assert out.status == AgentStatus.SUCCESS
    assert result.missing_bill_fields == ["max_demand_kva"]


def test_orchestrator_isolates_agent_failure() -> None:
    """Verify failure in one specialist agent is isolated and recorded cleanly."""

    class FailingCarbonAgent(CarbonImpactAgent):
        def run(self, usage, solar, config=None):  # type: ignore[override]
            raise RuntimeError("Simulated carbon calculation error")

    orchestrator = EnergyOrchestrator(
        usage_agent=UsageAnalyzerAgent(),
        solar_agent=SolarSizingAgent(),
        finance_agent=FinanceROIAgent(),
        carbon_agent=FailingCarbonAgent(),
    )
    result = orchestrator.run(bill=_sample_bill())

    assert result.failed_agents == ["Carbon Impact"]
    assert result.agent_outputs["Usage Analyzer"].status == AgentStatus.SUCCESS
    assert result.agent_outputs["Solar Sizing"].status == AgentStatus.SUCCESS
    assert result.agent_outputs["Finance & ROI"].status == AgentStatus.SUCCESS
    assert result.agent_outputs["Carbon Impact"].status == AgentStatus.FAILED
    assert "Simulated carbon calculation error" in (result.agent_outputs["Carbon Impact"].error or "")


def test_orchestrator_records_field_provenance() -> None:
    """Verify orchestrator records provenance for present and missing fields."""
    from energenie.models.recommendation import FieldProvenance

    orchestrator = EnergyOrchestrator()
    bill_missing_pf = BillData(units_kwh=10000.0, bill_amount_inr=85000.0, power_factor=None)
    result = orchestrator.run(bill=bill_missing_pf, missing_bill_fields=["power_factor"])
    assert result.provenance["units_kwh"] == FieldProvenance.USER_CONFIRMED
    assert result.provenance["power_factor"] == FieldProvenance.MISSING
    assert result.provenance["available_rooftop_sqm"] == FieldProvenance.MISSING
