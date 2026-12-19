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
