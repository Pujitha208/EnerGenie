"""Pydantic models for electricity bill ingestion and facility profiles."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class BillData(BaseModel):
    """Validated electricity bill data. Missing fields remain None (never invented)."""

    consumer_name: Optional[str] = Field(default=None, description="Consumer or business name")
    billing_period: Optional[str] = Field(default=None, description="Billing period text")
    billing_days: int = Field(default=30, ge=1, le=366, description="Number of days in billing cycle")
    units_kwh: float = Field(..., gt=0, description="Total electricity consumed in kWh")
    bill_amount_inr: float = Field(..., ge=0, description="Total bill amount in INR")
    tariff_category: Optional[str] = Field(default=None, description="Tariff category (e.g., LT/HT Industrial)")
    tariff_rate_inr_per_kwh: Optional[float] = Field(default=None, gt=0, description="Energy tariff rate (INR/kWh)")
    max_demand_kva: Optional[float] = Field(default=None, ge=0, description="Recorded maximum demand (kVA)")
    contract_demand_kva: Optional[float] = Field(default=None, ge=0, description="Sanctioned contract demand (kVA)")
    power_factor: Optional[float] = Field(default=None, gt=0, le=1.0, description="Power factor (0 < PF <= 1.0)")
    electricity_charges_inr: Optional[float] = Field(default=None, ge=0, description="Base energy charges (INR)")

    @field_validator("consumer_name", "billing_period", "tariff_category", mode="before")
    @classmethod
    def _strip_empty_strings(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value


class BillParseResult(BaseModel):
    """Result of parsing a raw electricity bill."""

    bill: BillData
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class FacilityProfile(BaseModel):
    """Facility metadata for solar sizing, financial analysis, and persistent onboarding."""

    facility_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    industry_category: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    is_msme_registered: bool = False
    sanctioned_load_kw: Optional[float] = Field(default=None, gt=0)
    available_rooftop_sqm: Optional[float] = Field(default=None, gt=0)
    tariff_category: Optional[str] = Field(default=None, max_length=100)
    tariff_rate_inr_per_kwh: Optional[float] = Field(default=None, gt=0)
