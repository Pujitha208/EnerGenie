"""Adversarial 5-scenario audit tests (DEMO DATA synthetic PDF fixtures)."""

from fpdf import FPDF
import pytest

from energenie.agents.orchestrator import EnergyOrchestrator
from energenie.ingestion.bill_extractor import BillExtractionError, extract_bill_from_text, extract_partial_bill_from_text
from energenie.ingestion.pdf_parser import BillPDFError, extract_text_from_pdf
from energenie.models.recommendation import AgentStatus


def _make_demo_pdf(lines: list[str]) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 8, "DEMO DATA - SYNTHETIC TEST FIXTURE", ln=True)
    for line in lines:
        pdf.cell(0, 8, line, ln=True)
    return bytes(pdf.output())


def test_scenario_1_complete_commercial_bill() -> None:
    """Scenario 1: Complete commercial bill -> exact extraction & 4-agent calculation match."""
    pdf_bytes = _make_demo_pdf([
        "Consumer Name: Metro Mart Commercial (DEMO DATA)",
        "Billing Period: 01-Oct-2026 to 31-Oct-2026",
        "Billing Days: 31",
        "Tariff Category: LT Commercial",
        "Tariff Rate (INR/kWh): 9.00",
        "Units Consumed: 6200 kWh",
        "Electricity Charges: INR 55,800.00",
        "Total Amount Payable: INR 62,000.00",
        "Power Factor: 0.95",
    ])
    text = extract_text_from_pdf(pdf_bytes)
    parsed = extract_bill_from_text(text)
    assert parsed.bill.units_kwh == 6200.0
    assert parsed.bill.bill_amount_inr == 62000.0
    assert parsed.bill.billing_days == 31
    assert parsed.bill.power_factor == 0.95

    res = EnergyOrchestrator().run(parsed.bill)
    assert res.failed_agents == []
    usage_m = res.agent_outputs["Usage Analyzer"].key_metrics
    assert usage_m["avg_daily_kwh"] == 200.0  # 6200 / 31
    assert usage_m["effective_rate_inr_per_kwh"] == 10.0  # 62000 / 6200


def test_scenario_2_industrial_bill() -> None:
    """Scenario 2: Industrial bill with PF < 0.90 -> anomaly detected & 4 agents succeed."""
    pdf_bytes = _make_demo_pdf([
        "Consumer Name: Apex Steel Works (DEMO DATA)",
        "Billing Period: 01-Nov-2026 to 30-Nov-2026",
        "Billing Days: 30",
        "Units Consumed: 12000 kWh",
        "Total Amount Payable: INR 1,02,000.00",
        "Max Demand (kVA): 68",
        "Contract Demand (kVA): 80",
        "Power Factor: 0.86",
    ])
    parsed = extract_bill_from_text(extract_text_from_pdf(pdf_bytes))
    res = EnergyOrchestrator().run(parsed.bill)
    assert all(o.status == AgentStatus.SUCCESS for o in res.agent_outputs.values())
    assert any("Low Power Factor" in a for a in res.agent_outputs["Usage Analyzer"].key_metrics["anomalies"])


def test_scenario_3_incomplete_bill_partial_only() -> None:
    """Scenario 3: Incomplete bill missing bill_amount_inr -> partial extraction, blocked from full parse."""
    pdf_bytes = _make_demo_pdf([
        "Consumer Name: Incomplete Works (DEMO DATA)",
        "Units Consumed: 5000 kWh",
    ])
    text = extract_text_from_pdf(pdf_bytes)
    partial = extract_partial_bill_from_text(text)
    assert partial["status"] == "partial"
    assert partial["bill"]["units_kwh"] == 5000.0
    assert "bill_amount_inr" in partial["missing_fields"]
    with pytest.raises(BillExtractionError):
        extract_bill_from_text(text)


def test_scenario_4_scanned_image_only_pdf_rejected() -> None:
    """Scenario 4: Scanned/image-only PDF (no text layer) -> BillPDFError."""
    pdf = FPDF()
    pdf.add_page()  # blank page with no text
    blank_pdf = bytes(pdf.output())
    with pytest.raises(BillPDFError):
        extract_text_from_pdf(blank_pdf)


def test_scenario_5_complex_bill_with_taxes_and_adjustments() -> None:
    """Scenario 5: Complex bill with energy charges, tax, and final payable -> selects final payable."""
    pdf_bytes = _make_demo_pdf([
        "Consumer Name: Complex Chem (DEMO DATA)",
        "Billing Days: 30",
        "Units Consumed: 15000 kWh",
        "Energy Charges: INR 1,20,000.00",
        "Electricity Duty & Tax: INR 12,000.00",
        "Total Bill Amount Payable: INR 1,35,000.00",
        "Power Factor: 0.98",
    ])
    parsed = extract_bill_from_text(extract_text_from_pdf(pdf_bytes))
    assert parsed.bill.electricity_charges_inr == 120000.0
    assert parsed.bill.bill_amount_inr == 135000.0
