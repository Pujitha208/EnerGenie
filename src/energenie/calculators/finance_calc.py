"""Deterministic financial and ROI analysis for solar/energy investments."""

from typing import Optional

from energenie.models.bill import BillData
from energenie.models.calculations import (
    FinanceConfig,
    FinanceROIResult,
    SolarSizingResult,
    VerifiedPolicySubsidy,
)


def calculate_finance_roi(
    bill: BillData,
    solar: SolarSizingResult,
    config: Optional[FinanceConfig] = None,
    verified_subsidy: Optional[VerifiedPolicySubsidy] = None,
) -> FinanceROIResult:
    """Compute deterministic investment, savings, and simple payback without fabricating subsidies."""
    cfg = config or FinanceConfig()
    used_fallback_tariff = False
    if bill.tariff_rate_inr_per_kwh and bill.tariff_rate_inr_per_kwh > 0:
        tariff_used = bill.tariff_rate_inr_per_kwh
    elif bill.units_kwh > 0 and bill.bill_amount_inr > 0:
        tariff_used = round(bill.bill_amount_inr / bill.units_kwh, 2)
    else:
        tariff_used = cfg.grid_tariff_fallback_inr_per_kwh
        used_fallback_tariff = True

    gross_investment = solar.estimated_installation_cost_inr
    subsidy_inr = verified_subsidy.subsidy_amount_inr if verified_subsidy else 0.0
    net_investment = round(max(0.0, gross_investment - subsidy_inr), 2)

    annual_consumption_kwh = round((bill.units_kwh / bill.billing_days) * 365.0, 2) if bill.billing_days > 0 else 0.0
    self_consumed_annual_kwh = round(min(solar.estimated_annual_generation_kwh, annual_consumption_kwh), 2)
    exported_annual_kwh = round(max(0.0, solar.estimated_annual_generation_kwh - self_consumed_annual_kwh), 2)

    self_consumption_annual_savings = round(self_consumed_annual_kwh * tariff_used, 2)
    export_annual_revenue = round(exported_annual_kwh * cfg.export_tariff_inr_per_kwh, 2)
    gross_annual_savings = round(self_consumption_annual_savings + export_annual_revenue, 2)
    gross_monthly_savings = round(gross_annual_savings / 12.0, 2)
    annual_om_cost = round(gross_investment * cfg.annual_om_pct_of_capex, 2)
    net_annual_savings = round(gross_annual_savings - annual_om_cost, 2)

    payback_years: Optional[float] = None
    payback_months: Optional[float] = None
    if net_annual_savings > 0 and net_investment > 0:
        payback_years = round(net_investment / net_annual_savings, 2)
        payback_months = round(payback_years * 12.0, 1)

    annual_roi_pct: Optional[float] = (
        round((net_annual_savings / net_investment) * 100.0, 2) if net_investment > 0 else None
    )

    if verified_subsidy:
        subsidy_eligible: Optional[bool] = True
        subsidy_notes = (
            f"Verified scheme: {verified_subsidy.scheme_name} "
            f"(INR {verified_subsidy.subsidy_amount_inr:,.0f}). "
            f"Eligibility: {verified_subsidy.eligibility_summary} "
            f"Source: {verified_subsidy.source_url}"
        )
    else:
        subsidy_eligible = None
        subsidy_notes = (
            "No verified government subsidy applied. Commercial/Industrial (C&I) rooftop solar typically "
            "does not receive residential CFA subsidies; check state/MSME schemes via verified RAG policies."
        )

    assumptions_and_limitations = [
        f"Retail tariff applied to self-consumed solar: INR {tariff_used:.2f}/kWh (constant; excludes future escalation).",
        f"Export tariff applied to surplus grid export: INR {cfg.export_tariff_inr_per_kwh:.2f}/kWh (configurable).",
        "Self-consumption is capped at annualized facility consumption (365-day year).",
        "Monthly gross savings = annual gross savings / 12 (consistent with 365-day annualization).",
        f"Annual O&M assumed at {cfg.annual_om_pct_of_capex * 100:.1f}% of gross CapEx (INR {annual_om_cost:,.0f}/year).",
        "Simple payback excludes debt interest, tax depreciation (accelerated depreciation), and panel degradation.",
    ]
    if used_fallback_tariff:
        assumptions_and_limitations.append(
            f"Warning: Bill tariff rate was missing or non-positive; used fallback grid tariff INR {tariff_used:.2f}/kWh."
        )
    if net_annual_savings <= 0:
        assumptions_and_limitations.append(
            "Warning: Net annual savings are non-positive; simple payback is not achievable under current tariff and O&M assumptions."
        )

    return FinanceROIResult(
        estimated_investment_inr=gross_investment,
        verified_subsidy_inr=subsidy_inr,
        net_investment_inr=net_investment,
        tariff_used_inr_per_kwh=tariff_used,
        export_tariff_used_inr_per_kwh=cfg.export_tariff_inr_per_kwh,
        self_consumed_annual_kwh=self_consumed_annual_kwh,
        exported_annual_kwh=exported_annual_kwh,
        self_consumption_annual_savings_inr=self_consumption_annual_savings,
        export_annual_revenue_inr=export_annual_revenue,
        gross_monthly_savings_inr=gross_monthly_savings,
        gross_annual_savings_inr=gross_annual_savings,
        annual_om_cost_inr=annual_om_cost,
        net_annual_savings_inr=net_annual_savings,
        simple_payback_years=payback_years,
        simple_payback_months=payback_months,
        annual_roi_pct=annual_roi_pct,
        subsidy_eligible=subsidy_eligible,
        subsidy_notes=subsidy_notes,
        assumptions_and_limitations=assumptions_and_limitations,
    )
