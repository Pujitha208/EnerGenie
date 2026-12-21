"""Unit and validation tests for electricity bill ingestion."""

from pathlib import Path

import pytest

from energenie.ingestion.bill_extractor import BillExtractionError, extract_bill_from_text
from energenie.ingestion.pdf_parser import BillPDFError, extract_text_from_pdf


def test_parse_sample_bill_complete() -> None:
    """Verify complete sample SME bill parses all fields accurately."""
    sample_path = Path(__file__).resolve().parents[2] / "data" / "sample_bills" / "sample_sme_bill.txt"
    text = sample_path.read_text(encoding="utf-8")
    result = extract_bill_from_text(text)

    assert result.bill.consumer_name == "Sri Lakshmi Precision Works Pvt Ltd"
    assert result.bill.billing_days == 30
    assert result.bill.units_kwh == 12000.0
    assert result.bill.bill_amount_inr == 118500.0
    assert result.bill.tariff_rate_inr_per_kwh == 8.50
    assert result.bill.max_demand_kva == 68.0
    assert result.bill.contract_demand_kva == 80.0
    assert result.bill.power_factor == 0.86
    assert result.missing_fields == []


def test_missing_optional_fields_never_invented() -> None:
    """Verify missing optional fields remain None and are listed in missing_fields."""
    minimal_text = "Units Consumed (kWh): 5000\nTotal Bill Amount (INR): 42500"
    result = extract_bill_from_text(minimal_text)

    assert result.bill.units_kwh == 5000.0
    assert result.bill.bill_amount_inr == 42500.0
    assert result.bill.power_factor is None
    assert result.bill.max_demand_kva is None
    assert "power_factor" in result.missing_fields
    assert "max_demand_kva" in result.missing_fields


def test_invalid_inputs_rejected() -> None:
    """Verify invalid PF (>1.0), negative units, and empty text raise BillExtractionError."""
    with pytest.raises(BillExtractionError):
        extract_bill_from_text("")

    with pytest.raises(BillExtractionError):
        extract_bill_from_text("Units Consumed: 1000")

    with pytest.raises(BillExtractionError):
        extract_bill_from_text("Units Consumed: 1000\nTotal Bill Amount: 8000\nPower Factor: 1.25")


def test_pdf_parser_invalid_inputs() -> None:
    """Verify missing file and empty bytes raise BillPDFError."""
    with pytest.raises(BillPDFError):
        extract_text_from_pdf(Path("non_existent_bill.pdf"))

    with pytest.raises(BillPDFError):
        extract_text_from_pdf(b"")


def test_currency_glyphs_indian_commas_and_payable_priority() -> None:
    """Verify ■/₹/INR/Rs. currency glyphs, Indian commas (1,02,000.00), and payable priority."""
    from energenie.ingestion.bill_extractor import extract_partial_bill_from_text

    bill_text = (
        "Consumer Name: GridNova Technologies Pvt. Ltd.\n"
        "Billing Period: 01-Nov-2026 to 30-Nov-2026\n"
        "Billing Days: 30\n"
        "Units Consumed: 12000 kWh\n"
        "Energy Charges: ■95,000.00\n"
        "Total Amount Payable: ■1,02,000.00\n"
        "Power Factor: 0.96\n"
    )
    res = extract_bill_from_text(bill_text)
    assert res.bill.consumer_name == "GridNova Technologies Pvt. Ltd."
    assert res.bill.units_kwh == 12000.0
    assert res.bill.bill_amount_inr == 102000.0
    assert res.bill.electricity_charges_inr == 95000.0
    assert res.bill.power_factor == 0.96

    partial = extract_partial_bill_from_text("Consumer Name: GridNova\nUnits Consumed: 12000 kWh")
    assert partial["status"] == "partial"
    assert partial["bill"]["units_kwh"] == 12000.0
    assert "bill_amount_inr" in partial["missing_fields"]


def test_missing_fields_never_copy_or_default() -> None:
    """Verify missing PF, Consumer Name, and Electricity Charges remain None (never copied/defaulted)."""
    from energenie.ingestion.bill_extractor import extract_partial_bill_from_text

    partial = extract_partial_bill_from_text("Units Consumed: 878 kWh\nTotal Amount Payable: INR 7500.00")
    assert partial["bill"]["units_kwh"] == 878.0
    assert partial["bill"]["bill_amount_inr"] == 7500.0
    assert partial["bill"]["consumer_name"] is None
    assert partial["bill"]["power_factor"] is None
    assert partial["bill"]["electricity_charges_inr"] is None


def test_bescom_real_layout_extraction() -> None:
    """Verify BESCOM bill layout (multi-line Name & Address, Present Reading PF=0.97, Net Payable=14517)."""
    bescom_text = (
        "BESCOM ELECTRICITY BILL\n"
        "Name & Address:\n"
        "SHOBHA ALIAS P C\n"
        "KALPANA\n"
        "NO 12, 4TH CROSS, INDIRANAGAR, BENGALURU 560038\n"
        "Billing Period: 01-12-2024 to 01-01-2025\n"
        "Billing Days: 31\n"
        "Sanctioned Load: 32 kW\n"
        "Present Reading 12450 878 0.58 0.97\n"
        "Units Consumed: 878 kWh\n"
        "Energy Charges: ₹7,024.00\n"
        "Fixed Charges: ₹6,720.00\n"
        "Current Bill Amount: ₹14,516.64\n"
        "Net Payable Amount: ₹14,517.00\n"
    )
    res = extract_bill_from_text(bescom_text)
    assert res.bill.consumer_name == "SHOBHA ALIAS P C KALPANA"
    assert res.bill.billing_period == "01-12-2024 to 01-01-2025"
    assert res.bill.units_kwh == 878.0
    assert res.bill.power_factor == 0.97
    assert res.bill.electricity_charges_inr == 7024.0
    assert res.bill.bill_amount_inr == 14517.0
    assert res.bill.contract_demand_kva is None
