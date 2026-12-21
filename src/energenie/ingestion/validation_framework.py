"""Real-world DISCOM bill extraction validation framework."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from energenie.ingestion.bill_extractor import extract_partial_bill_from_text

ProviderName = Literal["APSPDCL", "BESCOM", "MSEDCL", "TANGEDCO", "OTHER"]


class BillValidationCase(BaseModel):
    """Ground-truth benchmark case for a genuine or synthetic electricity bill."""

    case_name: str
    provider: ProviderName = "OTHER"
    is_synthetic: bool = True
    expected: dict[str, Any] = Field(default_factory=dict)


class ValidationReport(BaseModel):
    """Field-wise extraction accuracy report."""

    case_name: str
    provider: ProviderName
    is_synthetic: bool
    total_expected_fields: int
    matched_fields: list[str] = Field(default_factory=list)
    mismatched_fields: dict[str, dict[str, Any]] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    unsupported_fields: list[str] = Field(default_factory=list)
    accuracy_pct: float


def evaluate_bill_extraction(text: str, case: BillValidationCase) -> ValidationReport:
    """Compare extracted bill fields against manually verified ground-truth values."""
    parsed = extract_partial_bill_from_text(text)
    extracted = parsed["bill"]
    supported_keys = set(extracted.keys())

    matched: list[str] = []
    mismatched: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    unsupported: list[str] = []

    for field, exp_val in case.expected.items():
        if field not in supported_keys:
            unsupported.append(field)
            continue
        act_val = extracted.get(field)
        if act_val is None:
            if exp_val is None:
                matched.append(field)
            else:
                missing.append(field)
        elif exp_val is None:
            mismatched[field] = {"expected": None, "actual": act_val}
        elif isinstance(exp_val, (int, float)) and isinstance(act_val, (int, float)):
            if abs(float(exp_val) - float(act_val)) <= 0.01:
                matched.append(field)
            else:
                mismatched[field] = {"expected": exp_val, "actual": act_val}
        elif str(exp_val).strip().lower() == str(act_val).strip().lower():
            matched.append(field)
        else:
            mismatched[field] = {"expected": exp_val, "actual": act_val}

    total = len(case.expected) - len(unsupported)
    accuracy = round((len(matched) / total) * 100.0, 2) if total > 0 else 0.0
    return ValidationReport(
        case_name=case.case_name,
        provider=case.provider,
        is_synthetic=case.is_synthetic,
        total_expected_fields=total,
        matched_fields=matched,
        mismatched_fields=mismatched,
        missing_fields=missing,
        unsupported_fields=unsupported,
        accuracy_pct=accuracy,
    )
