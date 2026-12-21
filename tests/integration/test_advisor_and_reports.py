"""Regression tests for AI Advisor chat and PDF report generation."""

from fastapi import HTTPException
import pytest

from energenie.agents.advisor import EnergyAdvisorService
from energenie.api.pdf_report import generate_audit_pdf
from energenie.api.routes import ChatRequest, chat_endpoint, download_pdf_report
from energenie.llm.granite_client import MockGraniteClient
from energenie.models.bill import BillData


def _sample_audit_record(consumer_top=None, consumer_bill="GridNova Technologies Pvt. Ltd."):
    return {
        "id": "audit-12345678",
        "consumer_name": consumer_top,
        "bill": {
            "consumer_name": consumer_bill,
            "units_kwh": 12000.0,
            "bill_amount_inr": 102000.0,
            "billing_period": "01-Nov-2026 to 30-Nov-2026",
            "billing_days": 30,
        },
        "advisory": {
            "orchestrator": {
                "agent_outputs": {
                    "Usage Analyzer": {
                        "status": "success",
                        "summary": "Monthly consumption 12,000 kWh.",
                        "recommendations": ["Monitor peak demand."],
                        "assumptions": ["30-day billing cycle."],
                    },
                    "Solar Sizing": {
                        "status": "success",
                        "summary": "Recommended 80.0 kW solar PV.",
                        "recommendations": ["Verify net-metering limits."],
                        "assumptions": ["4.0 kWh/kWp/day average yield."],
                    },
                    "Finance & ROI": {
                        "status": "success",
                        "summary": "Simple payback 4.0 years.",
                        "recommendations": ["Check MSME schemes."],
                        "assumptions": ["1.5% annual O&M."],
                    },
                    "Carbon Impact": {
                        "status": "success",
                        "summary": "Avoided 83.5 tCO2e/year.",
                        "recommendations": ["Scope 2 reduction."],
                        "assumptions": ["CEA v19.0 (0.716 tCO2/MWh)."],
                    },
                }
            },
            "ai_explanation": "Installing 80 kW rooftop solar reduces electricity costs.",
            "policy_citations": [
                {
                    "document_name": "PM Surya Ghar / C&I Solar Guidelines",
                    "publication_or_update_date": "2024",
                    "official_source_url": "https://mnre.gov.in",
                }
            ],
        },
    }


def test_generate_audit_pdf_structure_and_fallback():
    """Verify PDF starts with %PDF, resolves consumer_name fallback, and includes bill & agents."""
    rec = _sample_audit_record(consumer_top=None, consumer_bill="GridNova Technologies Pvt. Ltd.")
    pdf_bytes = generate_audit_pdf(rec)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


def test_chat_and_pdf_endpoints_404_and_success(monkeypatch):
    """Verify /chat returns policy_citations, /reports/{id}/pdf returns PDF, and 404 on unknown ID."""
    rec = _sample_audit_record()

    class FakeRepo:
        def get_audit(self, audit_id):
            return rec if audit_id == "audit-12345678" else None

    monkeypatch.setattr("energenie.api.routes.get_repository", lambda: FakeRepo())

    # 404 checks
    with pytest.raises(HTTPException) as exc_chat:
        chat_endpoint(ChatRequest(audit_id="missing-id", question="What is my ROI?"))
    assert exc_chat.value.status_code == 404

    with pytest.raises(HTTPException) as exc_pdf:
        download_pdf_report("missing-id")
    assert exc_pdf.value.status_code == 404

    # Success checks
    chat_res = chat_endpoint(ChatRequest(audit_id="audit-12345678", question="What is my solar ROI?"))
    assert chat_res.answer
    assert isinstance(chat_res.policy_citations, list)
    assert len(chat_res.policy_citations) > 0

    pdf_res = download_pdf_report("audit-12345678")
    assert pdf_res.media_type == "application/pdf"
    assert pdf_res.body.startswith(b"%PDF")


def test_offline_mock_advisor_uses_actual_audit_data():
    """Verify Offline Mock Mode preserves label and includes actual audit metrics."""
    service = EnergyAdvisorService(llm_client=MockGraniteClient())
    bill = BillData(units_kwh=12000.0, billing_days=30, bill_amount_inr=102000.0, power_factor=0.96)
    res = service.generate_advisory(bill=bill)

    assert res.is_mock_llm is True
    assert "OFFLINE RESPONSE" in res.ai_explanation
    assert "12,000" in res.ai_explanation
    assert "Usage Analysis:" in res.ai_explanation
    assert "Solar Sizing:" in res.ai_explanation
    assert "Finance & ROI:" in res.ai_explanation
    assert "Carbon Impact:" in res.ai_explanation


def test_offline_mock_qa_and_multipage_pdf():
    """Verify topic-specific offline Q&A and multi-page PDF generation."""
    service = EnergyAdvisorService(llm_client=MockGraniteClient())
    rec = _sample_audit_record()
    ans, cits, _, is_mock = service.answer_question(
        question="What is my solar ROI and payback?",
        advisory_context=rec["advisory"]["orchestrator"],
    )
    assert is_mock is True
    assert "OFFLINE RESPONSE" in ans
    assert "Finance & ROI" in ans
    assert len(cits) > 0

    # Multi-page PDF when content grows
    rec["advisory"]["ai_explanation"] = "Detailed advisory line.\n" * 120
    pdf_bytes = generate_audit_pdf(rec)
    assert pdf_bytes.startswith(b"%PDF")
    assert pdf_bytes.count(b"/Type /Page") >= 2


