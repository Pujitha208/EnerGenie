"""Tests for the real-world DISCOM bill validation framework and OCR capability check."""

from energenie.ingestion.pdf_parser import is_ocr_available
from energenie.ingestion.validation_framework import BillValidationCase, evaluate_bill_extraction


def test_validation_framework_synthetic_discom_layout() -> None:
    """Verify field-wise accuracy scoring on a synthetic (DEMO DATA) APSPDCL-style layout."""
    synthetic_text = (
        "APSPDCL HT BILL (DEMO DATA)\n"
        "Consumer Name: Sri Sai Rice Mill\n"
        "Billing Period: 01-Nov-2026 to 30-Nov-2026\n"
        "Billing Days: 30\n"
        "Total Units Consumed: 18500 kWh\n"
        "Total Amount Payable: INR 1,57,250.00\n"
        "Power Factor: 0.92\n"
    )
    case = BillValidationCase(
        case_name="Synthetic APSPDCL HT",
        provider="APSPDCL",
        is_synthetic=True,
        expected={
            "consumer_name": "Sri Sai Rice Mill",
            "billing_days": 30,
            "units_kwh": 18500.0,
            "bill_amount_inr": 157250.0,
            "power_factor": 0.92,
        },
    )
    report = evaluate_bill_extraction(synthetic_text, case)
    assert report.is_synthetic is True
    assert report.accuracy_pct == 100.0
    assert report.mismatched_fields == {}
    assert report.missing_fields == []


def test_ocr_availability_flag_returns_bool() -> None:
    """Verify is_ocr_available() returns a clean boolean without crashing."""
    assert isinstance(is_ocr_available(), bool)


def test_validation_framework_edge_cases() -> None:
    """Verify missing, mismatched, unsupported fields, and 0.0 vs None handling."""
    text = "Units Consumed: 1000 kWh\nTotal Amount Payable: INR 0.00"
    case = BillValidationCase(
        case_name="Edge Case",
        provider="BESCOM",
        is_synthetic=True,
        expected={
            "units_kwh": 2000.0,       # mismatch
            "bill_amount_inr": 0.0,    # 0.0 matches 0.0
            "power_factor": 0.95,      # missing
            "unknown_tax_code": "XYZ", # unsupported
        },
    )
    report = evaluate_bill_extraction(text, case)
    assert report.total_expected_fields == 3
    assert report.matched_fields == ["bill_amount_inr"]
    assert "units_kwh" in report.mismatched_fields
    assert report.missing_fields == ["power_factor"]
    assert report.unsupported_fields == ["unknown_tax_code"]
    assert report.accuracy_pct == 33.33
