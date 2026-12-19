"""Deterministic electricity usage and anomaly analysis."""

from energenie.models.bill import BillData
from energenie.models.calculations import UsageAnalysisResult


def analyze_usage(bill: BillData) -> UsageAnalysisResult:
    """Compute deterministic usage metrics, peak demand utilization, and explainable anomalies."""
    avg_daily_kwh = round(bill.units_kwh / bill.billing_days, 2)
    estimated_monthly_kwh = round(avg_daily_kwh * 30.0, 2)
    effective_rate = round(bill.bill_amount_inr / bill.units_kwh, 2)

    demand_utilization_pct: float | None = None
    anomalies: list[str] = []
    opportunities: list[str] = []

    if bill.power_factor is not None and bill.power_factor < 0.90:
        anomalies.append(
            f"Low Power Factor ({bill.power_factor:.2f} < 0.90): likely incurring reactive power / PF penalties."
        )
        opportunities.append("Install or service an Automatic Power Factor Correction (APFC) capacitor bank to target PF >= 0.98.")

    if bill.max_demand_kva is not None and bill.contract_demand_kva is not None and bill.contract_demand_kva > 0:
        demand_utilization_pct = round((bill.max_demand_kva / bill.contract_demand_kva) * 100.0, 2)
        if demand_utilization_pct > 100.0:
            anomalies.append(
                f"Excess Maximum Demand ({bill.max_demand_kva} kVA > {bill.contract_demand_kva} kVA contract demand): "
                "excess demand penalty likely."
            )
            opportunities.append("Stagger heavy motor/compressor startups or implement peak-load shedding.")
        elif demand_utilization_pct < 50.0:
            anomalies.append(
                f"Under-utilized Contract Demand ({demand_utilization_pct:.1f}% of {bill.contract_demand_kva} kVA): "
                "paying fixed charges for unused capacity."
            )
            opportunities.append("Review and downward-revise sanctioned contract demand with DISCOM if load profile is stable.")

    if effective_rate > 9.5:
        anomalies.append(
            f"High effective tariff ({effective_rate:.2f} INR/kWh): fixed charges, duties, or penalties are inflating unit cost."
        )

    if not opportunities:
        opportunities.append("Conduct an equipment-level load audit (motors, HVAC, compressed air, lighting) to identify base-load savings.")

    return UsageAnalysisResult(
        total_kwh=round(bill.units_kwh, 2),
        billing_days=bill.billing_days,
        avg_daily_kwh=avg_daily_kwh,
        estimated_monthly_kwh=estimated_monthly_kwh,
        effective_rate_inr_per_kwh=effective_rate,
        demand_utilization_pct=demand_utilization_pct,
        anomalies=anomalies,
        saving_opportunities=opportunities,
    )
