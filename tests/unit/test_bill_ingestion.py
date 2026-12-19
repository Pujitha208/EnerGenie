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
