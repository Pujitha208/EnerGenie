"""Focused integration and calculation tests for Solar Intelligence."""

from fastapi import HTTPException
from pydantic import ValidationError
import pytest

from energenie.api.routes import SolarWhatIfRequest, solar_what_if_endpoint
from energenie.calculators.solar_calc import calculate_solar_sizing
from energenie.calculators.usage_calc import analyze_usage
from energenie.models.bill import BillData, FacilityProfile


def test_solar_sizing_deterministic_accuracy():
    """Verify deterministic solar sizing outputs against independent math."""
    bill = BillData(units_kwh=18450.0, billing_days=30, bill_amount_inr=167000.0)
    usage = analyze_usage(bill)

    res = calculate_solar_sizing(usage=usage, facility=None)
    assert res.recommended_capacity_kw == 123.0
    assert res.estimated_daily_generation_kwh == 492.0
    assert res.estimated_annual_generation_kwh == 179580.0
    assert res.estimated_monthly_generation_kwh == 14965.0
    assert res.required_rooftop_sqm == 1230.0
    assert res.estimated_installation_cost_inr == 6150000.0
    assert res.rooftop_constrained is False

    fac = FacilityProfile(
        facility_name="Test Rooftop",
        industry_category="IT",
        state="Andhra Pradesh",
        available_rooftop_sqm=600.0,
    )
    res_constrained = calculate_solar_sizing(usage=usage, facility=fac)
    assert res_constrained.recommended_capacity_kw == 60.0
    assert res_constrained.rooftop_constrained is True
    assert res_constrained.required_rooftop_sqm == 600.0


def test_solar_what_if_validation():
    """Verify request validation for invalid rooftop and capacity inputs."""
    with pytest.raises(ValidationError):
        SolarWhatIfRequest(audit_id="any", capacities_kw=[10.0], available_rooftop_sqm=0.0)

    with pytest.raises(ValidationError):
        SolarWhatIfRequest(audit_id="any", capacities_kw=[10.0], available_rooftop_sqm=-10.0)


def test_solar_what_if_facility_fallback_and_override(monkeypatch):
    """Verify solar/what-if uses linked facility rooftop when override is omitted."""
    class FakeRepo:
        def get_audit(self, audit_id):
            if audit_id == "audit-with-fac":
                return {
                    "id": audit_id,
                    "facility_id": "fac-1",
                    "bill": {"units_kwh": 18450.0, "billing_days": 30, "bill_amount_inr": 167000.0},
                }
            if audit_id == "audit-no-fac":
                return {
                    "id": audit_id,
                    "facility_id": None,
                    "bill": {"units_kwh": 18450.0, "billing_days": 30, "bill_amount_inr": 167000.0},
                }
            return None

        def get_facility(self, facility_id):
            if facility_id == "fac-1":
                return {"id": "fac-1", "available_rooftop_sqm": 150.0}
            return None

    monkeypatch.setattr("energenie.api.routes.get_repository", lambda: FakeRepo())

    # 1. Linked facility rooftop (150 sqm) used when override is None
    res_fac = solar_what_if_endpoint(SolarWhatIfRequest(audit_id="audit-with-fac", capacities_kw=[10.0, 20.0]))
    assert res_fac["scenarios"][0]["rooftop_constrained"] is False
    assert res_fac["scenarios"][1]["rooftop_constrained"] is True
    assert res_fac["scenarios"][1]["available_rooftop_sqm"] == 150.0

    # 2. Optional override (300 sqm) overrides facility rooftop
    res_override = solar_what_if_endpoint(
        SolarWhatIfRequest(audit_id="audit-with-fac", capacities_kw=[20.0], available_rooftop_sqm=300.0)
    )
    assert res_override["scenarios"][0]["rooftop_constrained"] is False
    assert res_override["scenarios"][0]["available_rooftop_sqm"] == 300.0

    # 3. Audit without facility and without override
    res_no_fac = solar_what_if_endpoint(SolarWhatIfRequest(audit_id="audit-no-fac", capacities_kw=[10.0]))
    assert res_no_fac["scenarios"][0]["available_rooftop_sqm"] is None
    assert res_no_fac["scenarios"][0]["rooftop_note"] == "Rooftop area not specified."

    # 4. Invalid capacity <= 0
    with pytest.raises(HTTPException) as exc_info:
        solar_what_if_endpoint(SolarWhatIfRequest(audit_id="audit-no-fac", capacities_kw=[0.0]))
    assert exc_info.value.status_code == 400
