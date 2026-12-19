"""Downloadable PDF report generator for EnerGenie audits."""

from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _safe_text(text: str) -> str:
    """Sanitize text for standard PDF latin-1 fonts."""
    return text.replace("₹", "INR ").encode("latin-1", errors="replace").decode("latin-1")


def generate_audit_pdf(audit_record: dict[str, Any]) -> bytes:
    """Generate a structured PDF energy advisory report from a saved audit record."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(pdf.epw, 10, _safe_text("EnerGenie - SME Energy Advisory Report"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(pdf.epw, 6, _safe_text(f"Audit ID: {audit_record.get('id', 'N/A')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(pdf.epw, 6, _safe_text(f"Consumer: {audit_record.get('consumer_name', 'N/A')}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)

    advisory = audit_record.get("advisory", {})
    orchestrator_out = advisory.get("orchestrator", {})
    agent_outputs = orchestrator_out.get("agent_outputs", {})

    for agent_name, out in agent_outputs.items():
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(pdf.epw, 8, _safe_text(f"{agent_name} ({out.get('status', 'unknown').upper()})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 5, _safe_text(out.get("summary", "")))
        for rec in out.get("recommendations", [])[:4]:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5, _safe_text(f"  - {rec}"))
        pdf.ln(2)

    ai_explanation = advisory.get("ai_explanation", "")
    if ai_explanation:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(pdf.epw, 8, _safe_text("AI Advisor Executive Summary"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 5, _safe_text(ai_explanation))
        pdf.ln(2)

    citations = advisory.get("policy_citations", [])
    if citations:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(pdf.epw, 8, _safe_text("Verified Government Policy Citations"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9)
        for cit in citations:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(
                pdf.epw,
                5,
                _safe_text(
                    f"- {cit.get('document_name')} ({cit.get('publication_or_update_date')}) | "
                    f"URL: {cit.get('official_source_url')}"
                ),
            )

    return bytes(pdf.output())
