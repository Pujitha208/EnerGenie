"""Pydantic models for deterministic energy, solar, financial, and carbon calculations."""

from typing import Optional

from pydantic import BaseModel, Field


class UsageAnalysisResult(BaseModel):
    """Deterministic electricity usage and anomaly analysis."""

    total_kwh: float
    billing_days: int
    avg_daily_kwh: float
    estimated_monthly_kwh: float
    effective_rate_inr_per_kwh: float
    demand_utilization_pct: Optional[float] = None
    anomalies: list[str] = Field(default_factory=list)
    saving_opportunities: list[str] = Field(default_factory=list)


class SolarSizingConfig(BaseModel):
    """Configurable assumptions for deterministic solar sizing."""

    specific_yield_kwh_per_kw_per_day: float = Field(default=4.0, gt=0, le=8.0)
    area_sqm_per_kw: float = Field(default=10.0, gt=0)
    cost_inr_per_kw: float = Field(default=50000.0, gt=0)
    target_offset_ratio: float = Field(default=0.80, gt=0, le=1.0)
    system_derate_note: str = "Assumes standard tilt, minimal shading, and 4.0 kWh/kWp/day average yield."


class SolarSizingResult(BaseModel):
    """Deterministic solar PV sizing and generation estimate."""

    recommended_capacity_kw: float
    estimated_daily_generation_kwh: float
    estimated_monthly_generation_kwh: float
    estimated_annual_generation_kwh: float
    required_rooftop_sqm: float
    required_rooftop_sqft: float
    estimated_installation_cost_inr: float
    rooftop_constrained: bool = False
    assumptions: list[str] = Field(default_factory=list)
    grid_and_consumption_notes: list[str] = Field(default_factory=list)


class FinanceConfig(BaseModel):
    """Configurable assumptions for financial & ROI analysis."""

    annual_om_pct_of_capex: float = Field(default=0.015, ge=0, le=0.10)
    grid_tariff_fallback_inr_per_kwh: float = Field(default=8.0, gt=0)
    export_tariff_inr_per_kwh: float = Field(default=3.5, ge=0)


class VerifiedPolicySubsidy(BaseModel):
    """Verified government subsidy data (must come from genuine policy documents)."""

    scheme_name: str
    source_url: str
    subsidy_amount_inr: float = Field(ge=0)
    eligibility_summary: str


class FinanceROIResult(BaseModel):
    """Deterministic financial and payback analysis."""

    estimated_investment_inr: float
    verified_subsidy_inr: float = 0.0
    net_investment_inr: float
    tariff_used_inr_per_kwh: float
    export_tariff_used_inr_per_kwh: float = 3.5
    self_consumed_annual_kwh: float = 0.0
    exported_annual_kwh: float = 0.0
    self_consumption_annual_savings_inr: float = 0.0
    export_annual_revenue_inr: float = 0.0
    gross_monthly_savings_inr: float
    gross_annual_savings_inr: float
    annual_om_cost_inr: float
    net_annual_savings_inr: float
    simple_payback_years: Optional[float] = None
    simple_payback_months: Optional[float] = None
    annual_roi_pct: Optional[float] = None
    subsidy_eligible: Optional[bool] = None
    subsidy_notes: str
    assumptions_and_limitations: list[str] = Field(default_factory=list)


class CarbonConfig(BaseModel):
    """Configurable emission factor with mandatory source metadata."""

    grid_emission_factor_tco2_per_mwh: float = Field(default=0.716, gt=0)
    emission_factor_source: str = (
        "Central Electricity Authority (CEA), India — CO2 Baseline Database for the Indian Power Sector, "
        "Version 19.0 (FY 2022–23 historical weighted average, tCO2/MWh)"
    )


class CarbonImpactResult(BaseModel):
    """Deterministic Scope 2 carbon emissions and avoided emissions."""

    baseline_monthly_tco2e: float
    baseline_annual_tco2e: float
    baseline_annual_kgco2e: float = 0.0
    avoided_monthly_tco2e: float
    avoided_annual_tco2e: float
    avoided_annual_kgco2e: float = 0.0
    emission_factor_tco2_per_mwh: float
    emission_factor_source: str
    methodology: str
