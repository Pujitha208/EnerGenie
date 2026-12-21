"""Deterministic Scope 2 carbon emissions and avoided emissions calculator."""

from typing import Optional

from energenie.models.calculations import (
    CarbonConfig,
    CarbonImpactResult,
    SolarSizingResult,
    UsageAnalysisResult,
)


def calculate_carbon_impact(
    usage: UsageAnalysisResult,
    solar: SolarSizingResult,
    config: Optional[CarbonConfig] = None,
) -> CarbonImpactResult:
    """Compute baseline and avoided CO2e emissions using a transparent emission factor."""
    cfg = config or CarbonConfig()
    ef = cfg.grid_emission_factor_tco2_per_mwh

    baseline_monthly_mwh = max(0.0, usage.estimated_monthly_kwh) / 1000.0
    baseline_annual_mwh = baseline_monthly_mwh * 12.0

    avoided_monthly_mwh = max(0.0, solar.estimated_monthly_generation_kwh) / 1000.0
    avoided_annual_mwh = max(0.0, solar.estimated_annual_generation_kwh) / 1000.0

    baseline_monthly_tco2e = round(baseline_monthly_mwh * ef, 3)
    baseline_annual_tco2e = round(baseline_annual_mwh * ef, 3)
    baseline_annual_kgco2e = round(baseline_annual_mwh * ef * 1000.0, 2)
    avoided_monthly_tco2e = round(avoided_monthly_mwh * ef, 3)
    avoided_annual_tco2e = round(avoided_annual_mwh * ef, 3)
    avoided_annual_kgco2e = round(avoided_annual_mwh * ef * 1000.0, 2)

    methodology = (
        f"Scope 2 Emissions (tCO2e, approx. from tCO2) = (Electricity kWh / 1,000) * Grid Emission Factor ({ef} tCO2/MWh; "
        f"CEA v19.0, FY 2022-23 historical factor). "
        f"Baseline annual = ({max(0.0, usage.estimated_monthly_kwh) * 12:,.0f} / 1,000) * {ef} = {baseline_annual_tco2e} tCO2e/yr "
        f"({baseline_annual_kgco2e:,.0f} kgCO2e/yr); "
        f"Avoided annual = ({max(0.0, solar.estimated_annual_generation_kwh):,.0f} / 1,000) * {ef} = {avoided_annual_tco2e} tCO2e/yr "
        f"({avoided_annual_kgco2e:,.0f} kgCO2e/yr)."
    )

    return CarbonImpactResult(
        baseline_monthly_tco2e=baseline_monthly_tco2e,
        baseline_annual_tco2e=baseline_annual_tco2e,
        baseline_annual_kgco2e=baseline_annual_kgco2e,
        avoided_monthly_tco2e=avoided_monthly_tco2e,
        avoided_annual_tco2e=avoided_annual_tco2e,
        avoided_annual_kgco2e=avoided_annual_kgco2e,
        emission_factor_tco2_per_mwh=ef,
        emission_factor_source=cfg.emission_factor_source,
        methodology=methodology,
    )
