"""Focused unit and edge-case tests for Carbon Impact calculations and agent."""

from energenie.agents.carbon_impact import CarbonImpactAgent
from energenie.calculators.carbon_calc import calculate_carbon_impact
from energenie.calculators.solar_calc import calculate_solar_sizing
from energenie.calculators.usage_calc import analyze_usage
from energenie.models.bill import BillData
from energenie.models.calculations import SolarSizingResult, UsageAnalysisResult


def test_carbon_impact_deterministic_accuracy():
    """Verify baseline and avoided CO2e in tonnes and kg against CEA v19.0 (0.716 tCO2e/MWh)."""
    bill = BillData(units_kwh=18450.0, billing_days=30, bill_amount_inr=167000.0)
    usage = analyze_usage(bill)
    solar = calculate_solar_sizing(usage=usage, facility=None)
    res = calculate_carbon_impact(usage=usage, solar=solar)

    assert res.emission_factor_tco2_per_mwh == 0.716
    assert "Version 19.0" in res.emission_factor_source
    assert "FY 2022–23" in res.emission_factor_source
    assert "tCO2/MWh" in res.emission_factor_source
    assert "tCO2/MWh" in res.methodology
    # Baseline: 18450 * 12 / 1000 * 0.716 = 158.5224 -> 158.522 tCO2e, 158522.4 kgCO2e
    assert res.baseline_annual_tco2e == 158.522
    assert res.baseline_annual_kgco2e == 158522.4
    # Avoided: 179580 / 1000 * 0.716 = 128.57928 -> 128.579 tCO2e, 128579.28 kgCO2e
    assert res.avoided_annual_tco2e == 128.579
    assert res.avoided_annual_kgco2e == 128579.28


def test_carbon_impact_agent_disclaimers():
    """Verify CarbonImpactAgent includes kgCO2e in summary and non-credit disclaimer."""
    bill = BillData(units_kwh=18450.0, billing_days=30, bill_amount_inr=167000.0)
    usage = analyze_usage(bill)
    solar = calculate_solar_sizing(usage=usage, facility=None)
    _, output = CarbonImpactAgent().run(usage=usage, solar=solar)

    assert "kgCO2e/year" in output.summary
    assert any("do not constitute verified carbon credits" in a.lower() for a in output.assumptions)
    assert any("tco2 as approximately equivalent to tco2e" in a.lower() for a in output.assumptions)


def test_carbon_impact_zero_or_missing_values():
    """Verify zero consumption or zero solar generation does not fail or invent values."""
    usage = UsageAnalysisResult(
        total_kwh=0.0,
        billing_days=30,
        avg_daily_kwh=0.0,
        estimated_monthly_kwh=0.0,
        effective_rate_inr_per_kwh=0.0,
    )
    solar = SolarSizingResult(
        recommended_capacity_kw=0.0,
        estimated_daily_generation_kwh=0.0,
        estimated_monthly_generation_kwh=0.0,
        estimated_annual_generation_kwh=0.0,
        required_rooftop_sqm=0.0,
        required_rooftop_sqft=0.0,
        estimated_installation_cost_inr=0.0,
    )
    res = calculate_carbon_impact(usage=usage, solar=solar)
    assert res.baseline_annual_tco2e == 0.0
    assert res.baseline_annual_kgco2e == 0.0
    assert res.avoided_annual_tco2e == 0.0
    assert res.avoided_annual_kgco2e == 0.0
