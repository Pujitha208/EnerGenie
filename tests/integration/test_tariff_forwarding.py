"""Targeted regression tests for tariff_rate_inr_per_kwh forwarding in /bills/analyze."""

from energenie.api.routes import analyze_bill_sync


def test_tariff_rate_forwarding_and_backward_compatibility(monkeypatch):
    """Verify custom tariff_rate_inr_per_kwh is forwarded and missing tariff remains None."""
    saved_records = []

    class FakeRepo:
        def save_audit(self, **kwargs):
            saved_records.append(kwargs["bill_data"])
            return "audit-tariff-test"

        def get_facility(self, facility_id):
            return None

    class FakeAdvisor:
        def generate_advisory(self, bill, facility=None, missing_bill_fields=None):
            from energenie.agents.advisor import EnergyAdvisorService
            from energenie.llm.granite_client import MockGraniteClient

            return EnergyAdvisorService(llm_client=MockGraniteClient()).generate_advisory(
                bill=bill, facility=facility, missing_bill_fields=missing_bill_fields
            )

    monkeypatch.setattr("energenie.api.routes.get_repository", lambda: FakeRepo())
    monkeypatch.setattr("energenie.api.routes.get_advisor_service", lambda: FakeAdvisor())

    # 1. Custom tariff forwarded
    res_custom = analyze_bill_sync(
        units_kwh=12000.0,
        bill_amount_inr=102000.0,
        tariff_rate_inr_per_kwh=9.25,
    )
    assert saved_records[-1]["tariff_rate_inr_per_kwh"] == 9.25
    assert res_custom["orchestrator"]["agent_outputs"]["Finance & ROI"]["key_metrics"]["tariff_used_inr_per_kwh"] == 9.25

    # 2. Missing tariff backward compatibility (None -> effective rate 8.50)
    res_missing = analyze_bill_sync(
        units_kwh=12000.0,
        bill_amount_inr=102000.0,
    )
    assert saved_records[-1]["tariff_rate_inr_per_kwh"] is None
    assert res_missing["orchestrator"]["agent_outputs"]["Finance & ROI"]["key_metrics"]["tariff_used_inr_per_kwh"] == 8.5
