"""Integration tests for Phase 3 AI Advisor, SQLite persistence, PDF report, and API handlers."""

from pathlib import Path

from energenie.agents.advisor import EnergyAdvisorService
from energenie.api.pdf_report import generate_audit_pdf
from energenie.api.routes import ChatRequest, chat_endpoint, download_pdf_report
from energenie.db.repository import AuditRepository
from energenie.llm.granite_client import MockGraniteClient
from energenie.models.bill import BillData
from energenie.rag.retriever import PolicyRetriever


def test_end_to_end_advisory_persistence_and_pdf(tmp_path: Path) -> None:
    """Verify full workflow: BillData -> 4 Agents + RAG + MockGranite -> SQLite -> PDF."""
    advisor = EnergyAdvisorService(
        retriever=PolicyRetriever(ephemeral=True),
        llm_client=MockGraniteClient(),
    )
    bill = BillData(
        consumer_name="Kaveri Engineering",
        billing_days=30,
        units_kwh=12000.0,
        bill_amount_inr=118500.0,
        tariff_rate_inr_per_kwh=8.50,
        power_factor=0.86,
    )
    advisory = advisor.generate_advisory(bill=bill)
    assert advisory.is_mock_llm is True
    assert len(advisory.policy_citations) > 0
    assert set(advisory.orchestrator.agent_outputs.keys()) == {
        "Usage Analyzer",
        "Solar Sizing",
        "Finance & ROI",
        "Carbon Impact",
    }

    repo = AuditRepository(db_path=tmp_path / "test.db")
    audit_id = repo.save_audit(bill.consumer_name, bill.model_dump(), advisory.model_dump())
    loaded = repo.get_audit(audit_id)
    assert loaded is not None
    assert loaded["consumer_name"] == "Kaveri Engineering"

    pdf_bytes = generate_audit_pdf(loaded)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500
