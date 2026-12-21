"""Deterministic electricity bill field extraction and validation."""

import re
from typing import Optional

from pydantic import ValidationError

from energenie.models.bill import BillData, BillParseResult


class BillExtractionError(ValueError):
    """Raised when required bill fields are missing or invalid."""


_CURRENCY_PREFIX = r"(?:INR|Rs\.?|₹|■|\ufffd|\?)?"

_BILL_AMOUNT_PATTERNS: list[re.Pattern[str]] = [
    re.compile(rf"Total\s*Bill\s*Amount\s*Payable\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    re.compile(rf"Total\s*Amount\s*Payable\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    re.compile(rf"Total\s*Bill\s*Amount\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    re.compile(rf"(?:Net\s*Payable\s*Amount|Net\s*Payable|Amount\s*Payable|Amount\s*Due)\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    re.compile(rf"(?:Bill\s*Amount|Total\s*Amount)\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
]

_PATTERNS: dict[str, re.Pattern[str]] = {
    "consumer_name": re.compile(r"(?:Consumer\s*Name|Business\s*Name|Customer\s*Name|Name)\s*[:\-]\s*(.+)", re.IGNORECASE),
    "billing_period": re.compile(r"(?:Billing\s*Period|Bill\s*Period|Period)\s*[:\-]\s*(.+)", re.IGNORECASE),
    "billing_days": re.compile(r"(?:Billing\s*Days|No\.?\s*of\s*Days|Days)\s*[:\-]\s*(\d+)", re.IGNORECASE),
    "units_kwh": re.compile(
        r"(?:Total\s*Units\s*Consumed|Units\s*Consumed|Total\s*Units|Billed\s*Units|Energy\s*Consumed|Consumption)"
        r"\s*(?:\(kWh\)|kWh)?\s*[:\-]?\s*([\d,]+(?:\.\d+)?)",
        re.IGNORECASE,
    ),
    "tariff_category": re.compile(r"(?:Tariff\s*Category|Tariff)\s*[:\-]\s*(.+)", re.IGNORECASE),
    "tariff_rate_inr_per_kwh": re.compile(rf"(?:Tariff\s*Rate|Energy\s*Rate|Energy\s*Tariff)\s*(?:\(INR/kWh\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "max_demand_kva": re.compile(r"(?:Max(?:imum)?\s*Demand|Recorded\s*Demand)\s*(?:\(kVA\))?\s*[:\-]\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "contract_demand_kva": re.compile(r"(?:Contract\s*Demand|Sanctioned\s*Demand)\s*(?:\(kVA\)|\(kW\))?\s*[:\-]\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
    "power_factor": re.compile(r"(?:Power\s*Factor|PF)\s*[:\-]\s*([\d.]+)", re.IGNORECASE),
    "electricity_charges_inr": re.compile(rf"(?:Electricity\s*Charges|Energy\s*Charges)\s*(?:\((?:INR|Rs\.?)\))?\s*[:\-]?\s*{_CURRENCY_PREFIX}\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE),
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


def _extract_bescom_name_and_address(text: str) -> Optional[str]:
    """Extract multi-line consumer name from BESCOM 'Name & Address:' block without postal address."""
    match = re.search(r"Name\s*&\s*Address\s*[:\-]\s*\n?(.+)", text, re.IGNORECASE)
    if not match:
        return None
    lines = text[match.start():].splitlines()[1:5]
    name_parts: list[str] = []
    for ln in lines:
        s = ln.strip()
        if not s or any(ch.isdigit() for ch in s) or any(tok in s.upper() for tok in ("ROAD", "STREET", "CROSS", "MAIN", "NAGAR", "LAYOUT", "BENGALURU", "BANGALORE", "PIN")):
            break
        name_parts.append(s)
    return " ".join(name_parts) if name_parts else None


def _extract_present_reading_pf(text: str) -> Optional[str]:
    """Extract Power Factor (last PF-range column) from BESCOM 'Present Reading' row if present."""
    row_match = re.search(r"Present\s+Reading\b[^\n]*", text, re.IGNORECASE)
    if not row_match:
        return None
    pf_candidates = re.findall(r"\b(0\.\d{2}|1\.00)\b", row_match.group(0))
    return pf_candidates[-1] if pf_candidates else None


def _match_str(text: str, key: str) -> Optional[str]:
    if key == "consumer_name":
        bescom_name = _extract_bescom_name_and_address(text)
        if bescom_name:
            return bescom_name
    if key == "power_factor":
        pf_row = _extract_present_reading_pf(text)
        if pf_row:
            return pf_row
    match = _PATTERNS[key].search(text)
    return match.group(1).strip() if match else None


def _match_bill_amount(text: str) -> Optional[str]:
    for pat in _BILL_AMOUNT_PATTERNS:
        match = pat.search(text)
        if match:
            return match.group(1).strip()
    return None


def extract_partial_bill_from_text(text: str) -> dict:
    """Extract all available bill fields without discarding partial results."""
    if not text or not text.strip():
        raise BillExtractionError("Bill text is empty.")

    days_raw = _match_str(text, "billing_days")
    units_raw = _match_str(text, "units_kwh")
    amount_raw = _match_bill_amount(text)

    bill_dict = {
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
    missing = [k for k in ("units_kwh", "bill_amount_inr", *_TRACKED_FIELDS) if bill_dict.get(k) is None]
    warnings = ["billing_days not found in bill; defaulted to 30 days."] if days_raw is None else []
    status = "complete" if (bill_dict["units_kwh"] is not None and bill_dict["bill_amount_inr"] is not None) else "partial"
    return {"bill": bill_dict, "missing_fields": missing, "warnings": warnings, "status": status}


def extract_bill_from_text(text: str) -> BillParseResult:
    """Parse electricity bill text into a validated BillParseResult without inventing missing fields."""
    if not text or not text.strip():
        raise BillExtractionError("Bill text is empty.")

    units_raw = _match_str(text, "units_kwh")
    amount_raw = _match_bill_amount(text)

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
