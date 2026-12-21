"""Focused regression tests for Finance & ROI calculations and API integration."""

from energenie.agents.finance_roi import FinanceROIAgent
from energenie.api.routes import SolarWhatIfRequest, solar_what_if_endpoint
from energenie.calculators.finance_calc import calculate_finance_roi
from energenie.calculators.solar_calc import calculate_solar_sizing
from energenie.calculators.usage_calc import analyze_usage
from energenie.models.bill import BillData
from energenie.models.calculations import FinanceConfig, SolarSizingResult


def test_finance_roi_deterministic_accuracy():
    """Verify investment, savings, payback, and annual ROI% against independent math."""
    bill = BillData(units_kwh=18450.0, billing_days=30, bill_amount_inr=167000.0)
    usage = analyze_usage(bill)
    solar = calculate_solar_sizing(usage=usage, facility=None)
    fin = calculate_finance_roi(bill=bill, solar=solar)

    assert fin.estimated_investment_inr == 6150000.0
    assert fin.net_investment_inr == 6150000.0
    assert fin.tariff_used_inr_per_kwh == 9.05
    assert fin.gross_annual_savings_inr == 1625199.0
    assert fin.gross_monthly_savings_inr == 135433.25
    assert fin.annual_om_cost_inr == 92250.0
    assert fin.net_annual_savings_inr == 1532949.0
    assert fin.simple_payback_years == 4.01
    assert fin.simple_payback_months == 48.1
    assert fin.annual_roi_pct == 24.93


def test_finance_roi_missing_data_and_non_positive_savings():
    """Verify fallback tariff and non-positive savings warning."""
    bill = BillData(units_kwh=10.0, billing_days=30, bill_amount_inr=0.0)
    solar = SolarSizingResult(
        recommended_capacity_kw=10.0,
        estimated_daily_generation_kwh=40.0,
        estimated_monthly_generation_kwh=1216.67,
        estimated_annual_generation_kwh=14600.0,
        required_rooftop_sqm=100.0,
        required_rooftop_sqft=1076.39,
        estimated_installation_cost_inr=500000.0,
    )
    cfg = FinanceConfig(export_tariff_inr_per_kwh=0.0, annual_om_pct_of_capex=0.05)
    fin = calculate_finance_roi(bill=bill, solar=solar, config=cfg)

    assert fin.tariff_used_inr_per_kwh == cfg.grid_tariff_fallback_inr_per_kwh
    assert fin.net_annual_savings_inr < 0
    assert fin.simple_payback_years is None
    assert fin.annual_roi_pct < 0
    assert any("fallback grid tariff" in note.lower() for note in fin.assumptions_and_limitations)
    assert any("non-positive" in note.lower() for note in fin.assumptions_and_limitations)


def test_solar_what_if_includes_annual_roi_pct(monkeypatch):
    """Verify /solar/what-if response includes annual_roi_pct."""
    class FakeRepo:
        def get_audit(self, audit_id):
            return {
                "id": audit_id,
                "facility_id": None,
                "bill": {"units_kwh": 18450.0, "billing_days": 30, "bill_amount_inr": 167000.0},
            }

    monkeypatch.setattr("energenie.api.routes.get_repository", lambda: FakeRepo())
    res = solar_what_if_endpoint(SolarWhatIfRequest(audit_id="audit-1", capacities_kw=[20.0]))
    scenario = res["scenarios"][0]
    assert "annual_roi_pct" in scenario
    assert scenario["annual_roi_pct"] > 0


def test_finance_roi_agent_self_consumption_and_export_split():
    """Verify FinanceROIAgent.summary reports self-consumption vs export split and custom export tariff."""
    # Annual consumption: (1000 / 30) * 365 = 12,166.67 kWh
    bill = BillData(units_kwh=1000.0, billing_days=30, bill_amount_inr=8000.0, tariff_rate_inr_per_kwh=8.0)
    # Solar generation: 20,000 kWh (> 12,166.67 kWh)
    solar = SolarSizingResult(
        recommended_capacity_kw=13.7,
        estimated_daily_generation_kwh=54.79,
        estimated_monthly_generation_kwh=1666.67,
        estimated_annual_generation_kwh=20000.0,
        required_rooftop_sqm=137.0,
        required_rooftop_sqft=1474.65,
        estimated_installation_cost_inr=685000.0,
    )
    cfg = FinanceConfig(export_tariff_inr_per_kwh=4.0)
    result, output = FinanceROIAgent().run(bill=bill, solar=solar, config=cfg)

    assert result.self_consumed_annual_kwh == 12166.67
    assert result.exported_annual_kwh == 7833.33
    assert result.self_consumption_annual_savings_inr == round(12166.67 * 8.0, 2)
    assert result.export_annual_revenue_inr == round(7833.33 * 4.0, 2)
    assert "20,000 kWh" in output.summary
    assert "12,167 kWh self-consumed" in output.summary
    assert "7,833 kWh exported" in output.summary
    assert "INR 4.00/kWh" in output.summary


def test_finance_roi_agent_zero_export():
    """Verify FinanceROIAgent.summary when all solar generation is self-consumed (0 kWh exported)."""
    bill = BillData(units_kwh=18450.0, billing_days=30, bill_amount_inr=167000.0)
    usage = analyze_usage(bill)
    solar = calculate_solar_sizing(usage=usage, facility=None)
    result, output = FinanceROIAgent().run(bill=bill, solar=solar)

    assert result.exported_annual_kwh == 0.0
    assert result.export_annual_revenue_inr == 0.0
    assert "0 kWh exported" in output.summary

