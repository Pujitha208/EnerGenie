"""Deterministic solar PV sizing, generation, rooftop area, and cost estimation."""

from typing import Optional

from energenie.models.bill import FacilityProfile
from energenie.models.calculations import SolarSizingConfig, SolarSizingResult, UsageAnalysisResult

SQM_TO_SQFT = 10.7639


def calculate_solar_sizing(
    usage: UsageAnalysisResult,
    facility: Optional[FacilityProfile] = None,
    config: Optional[SolarSizingConfig] = None,
) -> SolarSizingResult:
    """Compute deterministic solar PV sizing from monthly consumption and configurable assumptions."""
    cfg = config or SolarSizingConfig()
    target_daily_kwh = (usage.estimated_monthly_kwh / 30.0) * cfg.target_offset_ratio
    raw_capacity_kw = target_daily_kwh / cfg.specific_yield_kwh_per_kw_per_day

    rooftop_constrained = False
    recommended_kw = round(raw_capacity_kw, 2)

    if facility and facility.available_rooftop_sqm is not None:
        max_kw_by_area = facility.available_rooftop_sqm / cfg.area_sqm_per_kw
        if recommended_kw > max_kw_by_area:
            recommended_kw = round(max_kw_by_area, 2)
            rooftop_constrained = True

    est_daily_kwh = round(recommended_kw * cfg.specific_yield_kwh_per_kw_per_day, 2)
    est_annual_kwh = round(est_daily_kwh * 365.0, 2)
    est_monthly_kwh = round(est_annual_kwh / 12.0, 2)
    req_sqm = round(recommended_kw * cfg.area_sqm_per_kw, 2)
    req_sqft = round(req_sqm * SQM_TO_SQFT, 2)
    est_cost_inr = round(recommended_kw * cfg.cost_inr_per_kw, 2)

    assumptions = [
        cfg.system_derate_note,
        "Annualization convention: 365 days/year; monthly generation = annual generation / 12.",
        f"Target consumption offset: {cfg.target_offset_ratio * 100:.0f}% of estimated monthly load.",
        f"Rooftop area requirement: {cfg.area_sqm_per_kw:.1f} sq. m per kWp.",
        f"Benchmark turnkey installation cost: INR {cfg.cost_inr_per_kw:,.0f} per kWp (pre-subsidy).",
        "Estimates are indicative and not guaranteed; actual generation depends on irradiance, shading, and grid availability.",
    ]

    grid_notes = [
        "Verify state DISCOM net-metering / gross-metering capacity limits for industrial connections.",
    ]
    if rooftop_constrained:
        grid_notes.append(
            f"System size capped at {recommended_kw} kW due to available rooftop area ({facility.available_rooftop_sqm} sq. m)."
        )
    if facility and facility.sanctioned_load_kw is not None and recommended_kw > facility.sanctioned_load_kw:
        grid_notes.append(
            f"Recommended solar ({recommended_kw} kW) exceeds sanctioned load ({facility.sanctioned_load_kw} kW); "
            "DISCOM approval or load enhancement may be required."
        )

    return SolarSizingResult(
        recommended_capacity_kw=recommended_kw,
        estimated_daily_generation_kwh=est_daily_kwh,
        estimated_monthly_generation_kwh=est_monthly_kwh,
        estimated_annual_generation_kwh=est_annual_kwh,
        required_rooftop_sqm=req_sqm,
        required_rooftop_sqft=req_sqft,
        estimated_installation_cost_inr=est_cost_inr,
        rooftop_constrained=rooftop_constrained,
        assumptions=assumptions,
        grid_and_consumption_notes=grid_notes,
    )
