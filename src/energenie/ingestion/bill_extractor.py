"""Deterministic electricity bill field extraction and validation."""

import re
from typing import Optional

from pydantic import ValidationError

from energenie.models.bill import BillData, BillParseResult


class BillExtractionError(ValueError):
    """Raised when required bill fields are missing or invalid."""


_PATTERNS: dict[str, re.Pattern[str]] = {
    "consumer_name": re.compile(r"(?:Consumer\s*Name|Business\s*Name|Name)\s*[:\-]\s*(.+)", re.IGNORECASE),
    "billing_period": re.compile(r"(?:Billing\s*Period|Bill\s*Period|Period)\s*[:\-]\s*(.+)", re.IGNORECASE),
    "billing_days": re.compile(r"(?:Billing\s*Days|Days)\s*[:\-]\s*(\d+)", re.IGNORECASE),
    "units_kwh": re.compile(r"(?:Units\s*Consumed|Total\s*Units|Consumption)\s*(?:\(kWh\))?\s*[:\-]\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "bill_amount_inr": re.compile(r"(?:Total\s*Bill\s*Amount|Bill\s*Amount|Total\s*Amount|Net\s*Payable)\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "tariff_category": re.compile(r"(?:Tariff\s*Category|Tariff)\s*[:\-]\s*(.+)", re.IGNORECASE),
    "tariff_rate_inr_per_kwh": re.compile(r"(?:Tariff\s*Rate|Energy\s*Rate)\s*(?:\(INR/kWh\))?\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "max_demand_kva": re.compile(r"(?:Max(?:imum)?\s*Demand|Recorded\s*Demand)\s*(?:\(kVA\))?\s*[:\-]\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "contract_demand_kva": re.compile(r"(?:Contract\s*Demand|Sanctioned\s*Demand)\s*(?:\(kVA\))?\s*[:\-]\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "power_factor": re.compile(r"(?:Power\s*Factor|PF)\s*[:\-]\s*([\d.]+)", re.IGNORECASE),
    "electricity_charges_inr": re.compile(r"(?:Electricity\s*Charges|Energy\s*Charges)\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
}

_TRACKED_FIELDS = [
    "consumer_name",
    "billing_period",
    "tariff_category",
    "tariff_rate_inr_per_kwh",
    "max_demand_kva",
    "contract_demand_kva",
    "power_factor",
    "electricity_charges_inr",
]


def _to_float(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    return float(raw.replace(",", "").strip())


def _match_str(text: str, key: str) -> Optional[str]:
    match = _PATTERNS[key].search(text)
    return match.group(1).strip() if match else None


def extract_bill_from_text(text: str) -> BillParseResult:
    """Parse electricity bill text into a validated BillParseResult without inventing missing fields."""
    if not text or not text.strip():
        raise BillExtractionError("Bill text is empty.")

    units_raw = _match_str(text, "units_kwh")
    amount_raw = _match_str(text, "bill_amount_inr")

    if units_raw is None or amount_raw is None:
        missing_req = []
        if units_raw is None:
            missing_req.append("units_kwh")
        if amount_raw is None:
            missing_req.append("bill_amount_inr")
        raise BillExtractionError(f"Missing required bill fields: {', '.join(missing_req)}")

    days_raw = _match_str(text, "billing_days")
    payload = {
        "consumer_name": _match_str(text, "consumer_name"),
        "billing_period": _match_str(text, "billing_period"),
        "billing_days": int(days_raw) if days_raw is not None else 30,
        "units_kwh": _to_float(units_raw),
        "bill_amount_inr": _to_float(amount_raw),
        "tariff_category": _match_str(text, "tariff_category"),
        "tariff_rate_inr_per_kwh": _to_float(_match_str(text, "tariff_rate_inr_per_kwh")),
        "max_demand_kva": _to_float(_match_str(text, "max_demand_kva")),
        "contract_demand_kva": _to_float(_match_str(text, "contract_demand_kva")),
        "power_factor": _to_float(_match_str(text, "power_factor")),
        "electricity_charges_inr": _to_float(_match_str(text, "electricity_charges_inr")),
    }

    try:
        bill = BillData(**payload)
    except ValidationError as exc:
        raise BillExtractionError(f"Invalid bill data: {exc}") from exc

    missing_fields = [field for field in _TRACKED_FIELDS if getattr(bill, field) is None]
    warnings: list[str] = []
    if days_raw is None:
        warnings.append("billing_days not found in bill; defaulted to 30 days.")

    return BillParseResult(bill=bill, missing_fields=missing_fields, warnings=warnings)
