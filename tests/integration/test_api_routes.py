"""Integration tests for FastAPI route handlers (upload, validation, chat, PDF, What-If)."""

from pathlib import Path

import pytest
from fastapi import HTTPException

from energenie.agents.advisor import EnergyAdvisorService
from energenie.api import routes
from energenie.db.repository import AuditRepository
from energenie.llm.granite_client import MockGraniteClient
from energenie.rag.retriever import PolicyRetriever


def _setup_test_services(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    advisor = EnergyAdvisorService(
        retriever=PolicyRetriever(ephemeral=True),
        llm_client=MockGraniteClient(),
    )
    repo = AuditRepository(db_path=tmp_path / "api_test.db")
    monkeypatch.setattr(routes, "_advisor_service", advisor)
    monkeypatch.setattr(routes, "_repository", repo)


def test_analyze_manual_chat_and_pdf_routes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify full API handler flow: analyze -> chat -> PDF download -> Solar What-If."""
    _setup_test_services(tmp_path, monkeypatch)

    result = routes.analyze_bill_sync(
        units_kwh=12000.0,
        bill_amount_inr=118500.0,
        consumer_name="QA Industries",
        power_factor=0.86,
        available_rooftop_sqm=500.0,
    )
    audit_id = result["audit_id"]
    assert audit_id
    assert result["is_mock_llm"] is True

    chat_res = routes.chat_endpoint(routes.ChatRequest(audit_id=audit_id, question="What is my payback period?"))
    assert chat_res.is_mock_llm is True
    assert len(chat_res.policy_citations) > 0

    pdf_res = routes.download_pdf_report(audit_id)
    assert pdf_res.media_type == "application/pdf"
    assert pdf_res.body.startswith(b"%PDF")

    what_if = routes.solar_what_if_endpoint(
        routes.SolarWhatIfRequest(
            audit_id=audit_id,
            capacities_kw=[10.0, 15.0, 60.0],
            available_rooftop_sqm=200.0,
            export_tariff_inr_per_kwh=3.0,
        )
    )
    assert len(what_if["scenarios"]) == 3
    assert what_if["scenarios"][0]["rooftop_constrained"] is False
    assert what_if["scenarios"][1]["rooftop_constrained"] is False
    assert what_if["scenarios"][2]["rooftop_constrained"] is True
    assert "Infeasible" in what_if["scenarios"][2]["rooftop_note"]


def test_analyze_invalid_and_oversized_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify 400 on missing inputs, 413 on oversized upload, and 404 on unknown audit_id."""
    _setup_test_services(tmp_path, monkeypatch)

    with pytest.raises(HTTPException) as exc_missing:
        routes.analyze_bill_sync(file_bytes=None, units_kwh=None, bill_amount_inr=None)
    assert exc_missing.value.status_code == 400

    with pytest.raises(HTTPException) as exc_size:
        routes.analyze_bill_sync(file_bytes=b"x" * (routes.MAX_UPLOAD_BYTES + 1), filename="big.txt")
    assert exc_size.value.status_code == 413

    with pytest.raises(HTTPException) as exc_chat:
        routes.chat_endpoint(routes.ChatRequest(audit_id="non-existent", question="Hello?"))
    assert exc_chat.value.status_code == 404

    with pytest.raises(HTTPException) as exc_pdf:
        routes.download_pdf_report("non-existent")
    assert exc_pdf.value.status_code == 404


def test_manual_bill_analysis_with_facility_and_optional_pf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression test: manual bill analysis with facility_id, PF=0.96, and omitted PF."""
    from energenie.models.bill import FacilityProfile

    _setup_test_services(tmp_path, monkeypatch)
    fac = routes.create_facility_endpoint(
        FacilityProfile(facility_name="GridNova Technologies Pvt. Ltd.", available_rooftop_sqm=500.0)
    )
    res = routes.analyze_bill_sync(
        units_kwh=12000.0,
        bill_amount_inr=108000.0,
        consumer_name="GridNova Technologies Pvt. Ltd.",
        power_factor=0.96,
        facility_id=fac["id"],
    )
    assert res["facility_id"] == fac["id"]
    assert res["orchestrator"]["bill"]["consumer_name"] == "GridNova Technologies Pvt. Ltd."
    assert res["orchestrator"]["bill"]["power_factor"] == 0.96

    res_no_pf = routes.analyze_bill_sync(
        units_kwh=12000.0,
        bill_amount_inr=108000.0,
        consumer_name="GridNova Technologies Pvt. Ltd.",
        power_factor=None,
        facility_id=fac["id"],
    )
    assert res_no_pf["orchestrator"]["bill"]["power_factor"] is None


def test_pdf_extraction_and_full_4_agent_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """End-to-end test: real PDF -> extract_bill_bytes_sync -> analyze_bill_sync -> 4 agents -> SQLite -> PDF."""
    from fpdf import FPDF
    from energenie.models.bill import FacilityProfile

    _setup_test_services(tmp_path, monkeypatch)
    fac = routes.create_facility_endpoint(
        FacilityProfile(facility_name="GridNova Technologies Pvt. Ltd.", available_rooftop_sqm=600.0)
    )

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in [
        "Consumer Name: GridNova Technologies Pvt. Ltd.",
        "Billing Period: 01-Nov-2026 to 30-Nov-2026",
        "Total Units Consumed: 14500",
        "Total Amount Payable: INR 123250",
        "Power Factor: 0.94",
    ]:
        pdf.cell(0, 8, line, ln=True)
    pdf_bytes = bytes(pdf.output())

    extracted = routes.extract_bill_bytes_sync(file_bytes=pdf_bytes, filename="sample_bill.pdf")
    assert extracted["bill"]["units_kwh"] == 14500.0
    assert extracted["bill"]["bill_amount_inr"] == 123250.0
    assert extracted["bill"]["power_factor"] == 0.94
    assert "max_demand_kva" in extracted["missing_fields"]

    analysis = routes.analyze_bill_sync(
        file_bytes=pdf_bytes,
        filename="sample_bill.pdf",
        facility_id=fac["id"],
    )
    assert analysis["audit_id"]
    assert analysis["facility_id"] == fac["id"]
    assert set(analysis["orchestrator"]["agent_outputs"].keys()) == {
        "Usage Analyzer",
        "Solar Sizing",
        "Finance & ROI",
        "Carbon Impact",
    }

    report = routes.download_pdf_report(analysis["audit_id"])
    assert report.body.startswith(b"%PDF")

    with pytest.raises(HTTPException) as exc_bad_pdf:
        routes.extract_bill_bytes_sync(file_bytes=b"not a pdf", filename="broken.pdf")
    assert exc_bad_pdf.value.status_code == 400


def test_two_different_pdfs_independent_extraction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify two different PDFs extract independently without retaining previous values."""
    from fpdf import FPDF

    _setup_test_services(tmp_path, monkeypatch)

    def _make_pdf(lines: list[str]) -> bytes:
        p = FPDF()
        p.add_page()
        p.set_font("Helvetica", size=11)
        for ln in lines:
            p.cell(0, 8, ln, ln=True)
        return bytes(p.output())

    pdf_a = _make_pdf(["Consumer Name: Alpha Forge", "Units Consumed: 8000", "Total Amount Payable: INR 68000"])
    pdf_b = _make_pdf(["Consumer Name: Beta Foods", "Units Consumed: 22000", "Total Amount Payable: INR 187000"])

    ext_a = routes.extract_bill_bytes_sync(pdf_a, "a.pdf")
    ext_b = routes.extract_bill_bytes_sync(pdf_b, "b.pdf")

    assert ext_a["bill"]["consumer_name"] == "Alpha Forge"
    assert ext_a["bill"]["units_kwh"] == 8000.0
    assert ext_b["bill"]["consumer_name"] == "Beta Foods"
    assert ext_b["bill"]["units_kwh"] == 22000.0


def test_billing_period_and_days_persistence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify billing_period and billing_days persist when provided and remain None when missing."""
    _setup_test_services(tmp_path, monkeypatch)

    res_with = routes.analyze_bill_sync(
        units_kwh=9300.0,
        bill_amount_inr=83700.0,
        consumer_name="Period Test Co",
        billing_period="01-Nov-2026 to 30-Nov-2026",
        billing_days=31,
    )
    loaded_with = routes.get_audit_endpoint(res_with["audit_id"])
    assert loaded_with["bill"]["billing_period"] == "01-Nov-2026 to 30-Nov-2026"
    assert loaded_with["bill"]["billing_days"] == 31

    res_without = routes.analyze_bill_sync(
        units_kwh=5000.0,
        bill_amount_inr=45000.0,
        consumer_name="No Period Co",
    )
    loaded_without = routes.get_audit_endpoint(res_without["audit_id"])
    assert loaded_without["bill"]["billing_period"] is None
