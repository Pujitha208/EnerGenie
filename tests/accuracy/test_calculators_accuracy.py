"""Calculation accuracy tests against independently hand-calculated benchmarks."""

from energenie.calculators.carbon_calc import calculate_carbon_impact
from energenie.calculators.finance_calc import calculate_finance_roi
from energenie.calculators.solar_calc import calculate_solar_sizing
from energenie.calculators.usage_calc import analyze_usage
from energenie.models.bill import BillData, FacilityProfile
from energenie.models.calculations import (
    CarbonConfig,
    FinanceConfig,
    SolarSizingConfig,
    VerifiedPolicySubsidy,
)


def _sample_bill() -> BillData:
    return BillData(
        consumer_name="Test SME",
        billing_days=30,
        units_kwh=12000.0,
        bill_amount_inr=118500.0,
        tariff_rate_inr_per_kwh=8.50,
        max_demand_kva=68.0,
        contract_demand_kva=80.0,
        power_factor=0.86,
    )


def test_usage_calculation_accuracy() -> None:
    """12,000 kWh / 30 days = 400 kWh/day; effective rate = 118,500 / 12,000 = 9.88 INR/kWh."""
    res = analyze_usage(_sample_bill())
    assert res.avg_daily_kwh == 400.0
    assert res.estimated_monthly_kwh == 12000.0
    assert res.effective_rate_inr_per_kwh == 9.88
    assert res.demand_utilization_pct == 85.0
    assert any("Low Power Factor" in a for a in res.anomalies)


def test_solar_sizing_accuracy() -> None:
    """Target = 400 * 0.80 = 320 kWh/day; 320 / 4.0 = 80 kW; annual = 116,800 kWh; monthly = 116,800 / 12."""
    usage = analyze_usage(_sample_bill())
    solar = calculate_solar_sizing(usage, config=SolarSizingConfig())
    assert solar.recommended_capacity_kw == 80.0
    assert solar.estimated_daily_generation_kwh == 320.0
    assert solar.estimated_annual_generation_kwh == 116800.0
    assert solar.estimated_monthly_generation_kwh == 9733.33
    assert abs(solar.estimated_monthly_generation_kwh * 12 - solar.estimated_annual_generation_kwh) < 0.1
    assert solar.required_rooftop_sqm == 800.0
    assert solar.estimated_installation_cost_inr == 4000000.0
    assert solar.rooftop_constrained is False


def test_solar_sizing_rooftop_constrained() -> None:
    """Available 500 sq. m / 10 sq. m/kW = max 50 kW."""
    usage = analyze_usage(_sample_bill())
    facility = FacilityProfile(available_rooftop_sqm=500.0)
    solar = calculate_solar_sizing(usage, facility=facility)
    assert solar.recommended_capacity_kw == 50.0
    assert solar.rooftop_constrained is True


def test_finance_roi_accuracy_without_and_with_subsidy() -> None:
    """Annual = 116,800 * 8.50 = 992,800/yr; monthly = 992,800 / 12 = 82,733.33; O&M = 60,000/yr; net = 932,800/yr."""
    bill = _sample_bill()
    usage = analyze_usage(bill)
    solar = calculate_solar_sizing(usage)

    fin = calculate_finance_roi(bill, solar, config=FinanceConfig())
    assert fin.estimated_investment_inr == 4000000.0
    assert fin.verified_subsidy_inr == 0.0
    assert fin.gross_annual_savings_inr == 992800.0
    assert fin.gross_monthly_savings_inr == 82733.33
    assert abs(fin.gross_monthly_savings_inr * 12 - fin.gross_annual_savings_inr) < 0.1
    assert fin.annual_om_cost_inr == 60000.0
    assert fin.net_annual_savings_inr == 932800.0
    assert fin.simple_payback_years == 4.29
    assert fin.subsidy_eligible is None

    subsidy = VerifiedPolicySubsidy(
        scheme_name="Verified State MSME Solar Grant",
        source_url="https://mnre.gov.in/example",
        subsidy_amount_inr=400000.0,
        eligibility_summary="Registered MSMEs",
    )
    fin_sub = calculate_finance_roi(bill, solar, verified_subsidy=subsidy)
    assert fin_sub.net_investment_inr == 3600000.0
    assert fin_sub.simple_payback_years == 3.86
    assert fin_sub.subsidy_eligible is True


def test_carbon_impact_accuracy() -> None:
    """Baseline = 144 MWh * 0.716 = 103.104 tCO2e/yr; Avoided = 116.8 MWh * 0.716 = 83.629 tCO2e/yr."""
    usage = analyze_usage(_sample_bill())
    solar = calculate_solar_sizing(usage)
    carbon = calculate_carbon_impact(usage, solar, config=CarbonConfig())

    assert carbon.baseline_annual_tco2e == 103.104
    assert carbon.avoided_annual_tco2e == 83.629
    assert "Central Electricity Authority" in carbon.emission_factor_source


def test_finance_self_consumption_and_export_tariff_split() -> None:
    """Verify solar generation above consumption splits into self-consumption (retail) + export (export tariff)."""
    from energenie.models.calculations import SolarSizingResult

    bill = _sample_bill()  # 12,000 kWh / 30 days -> 146,000 kWh/yr
    oversized_solar = SolarSizingResult(
        recommended_capacity_kw=120.0,
        estimated_daily_generation_kwh=480.0,
        estimated_monthly_generation_kwh=14600.0,
        estimated_annual_generation_kwh=175200.0,  # > 146,000 kWh/yr
        required_rooftop_sqm=1200.0,
        required_rooftop_sqft=12916.68,
        estimated_installation_cost_inr=6000000.0,
    )
    fin = calculate_finance_roi(bill, oversized_solar, config=FinanceConfig(export_tariff_inr_per_kwh=3.0))
    assert fin.self_consumed_annual_kwh == 146000.0
    assert fin.exported_annual_kwh == 29200.0
    assert fin.self_consumption_annual_savings_inr == 1241000.0  # 146,000 * 8.50
    assert fin.export_annual_revenue_inr == 87600.0  # 29,200 * 3.00
    assert fin.gross_annual_savings_inr == 1328600.0
    assert abs(fin.gross_monthly_savings_inr * 12 - fin.gross_annual_savings_inr) < 0.1


def test_finance_solar_equals_consumption_boundary() -> None:
    """Verify solar generation == annual consumption yields 100% self-consumption and 0 export."""
    from energenie.models.calculations import SolarSizingResult

    bill = _sample_bill()  # 12,000 kWh / 30 days -> 146,000 kWh/yr
    matched_solar = SolarSizingResult(
        recommended_capacity_kw=100.0,
        estimated_daily_generation_kwh=400.0,
        estimated_monthly_generation_kwh=12166.67,
        estimated_annual_generation_kwh=146000.0,
        required_rooftop_sqm=1000.0,
        required_rooftop_sqft=10763.9,
        estimated_installation_cost_inr=5000000.0,
    )
    fin = calculate_finance_roi(bill, matched_solar, config=FinanceConfig())
    assert fin.self_consumed_annual_kwh == 146000.0
    assert fin.exported_annual_kwh == 0.0
    assert fin.export_annual_revenue_inr == 0.0
    assert fin.gross_annual_savings_inr == 1241000.0
    assert fin.net_annual_savings_inr == 1166000.0
    assert fin.simple_payback_years == 4.29
