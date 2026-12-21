"""AI Advisory service combining deterministic orchestrator, RAG, and IBM Granite."""

from typing import Optional

from pydantic import BaseModel, Field

from energenie.agents.orchestrator import EnergyOrchestrator
from energenie.config import get_logger
from energenie.llm.base import LLMClient, LLMError
from energenie.llm.granite_client import MockGraniteClient, get_llm_client
from energenie.models.bill import BillData, FacilityProfile
from energenie.models.recommendation import ConsolidatedAdvisoryResult
from energenie.rag.loader import PolicyCitation
from energenie.rag.retriever import PolicyRetriever

logger = get_logger("agents.advisor")


class FullAdvisoryResponse(BaseModel):
    """Complete advisory response combining deterministic outputs, RAG citations, and AI explanation."""

    orchestrator: ConsolidatedAdvisoryResult
    policy_citations: list[PolicyCitation] = Field(default_factory=list)
    ai_explanation: str
    model_id: str
    is_mock_llm: bool


class EnergyAdvisorService:
    """Coordinates deterministic specialists, genuine policy RAG, and IBM Granite explanations."""

    def __init__(
        self,
        orchestrator: Optional[EnergyOrchestrator] = None,
        retriever: Optional[PolicyRetriever] = None,
        llm_client: Optional[LLMClient] = None,
    ) -> None:
        self.orchestrator = orchestrator or EnergyOrchestrator()
        self.retriever = retriever or PolicyRetriever()
        self.llm_client = llm_client or get_llm_client()

    def generate_advisory(
        self,
        bill: BillData,
        facility: Optional[FacilityProfile] = None,
        missing_bill_fields: Optional[list[str]] = None,
    ) -> FullAdvisoryResponse:
        """Run deterministic specialists, retrieve policies, and generate grounded AI explanation."""
        consolidated = self.orchestrator.run(
            bill=bill,
            facility=facility,
            missing_bill_fields=missing_bill_fields,
        )

        query = (
            f"SME industrial rooftop solar net metering energy efficiency "
            f"{bill.tariff_category or ''} power factor carbon emission"
        )
        citations = self.retriever.retrieve(query=query, top_k=3)

        specialist_summaries = "\n".join(
            f"- {name}: {out.summary}" for name, out in consolidated.agent_outputs.items()
        )
        policy_summaries = "\n".join(
            f"- {c.document_name} ({c.publication_or_update_date}): {c.relevant_extracted_information}"
            for c in citations
        )

        prompt = (
            "You are EnerGenie, an AI Energy Advisor for Small and Medium Industries.\n"
            "Explain the following deterministic findings clearly without altering any numbers:\n"
            f"{specialist_summaries}\n\n"
            "Verified Government Policies:\n"
            f"{policy_summaries}\n\n"
            "Provide a concise, actionable executive summary for the factory owner."
        )

        try:
            llm_resp = self.llm_client.generate(prompt=prompt)
        except LLMError as exc:
            logger.warning("Primary LLM failed (%s); falling back to MockGraniteClient.", exc)
            llm_resp = MockGraniteClient().generate(prompt=prompt)

        explanation = (
            self._build_offline_advisory(bill=bill, consolidated=consolidated, citations=citations)
            if llm_resp.is_mock
            else llm_resp.text
        )

        return FullAdvisoryResponse(
            orchestrator=consolidated,
            policy_citations=citations,
            ai_explanation=explanation,
            model_id=llm_resp.model_id,
            is_mock_llm=llm_resp.is_mock,
        )

    @staticmethod
    def _build_offline_advisory(
        bill: BillData,
        consolidated: ConsolidatedAdvisoryResult,
        citations: list[PolicyCitation],
    ) -> str:
        """Build a deterministic, audit-grounded executive summary when IBM Granite is offline."""
        outputs = consolidated.agent_outputs
        usage_out = outputs.get("Usage Analyzer")
        solar_out = outputs.get("Solar Sizing")
        fin_out = outputs.get("Finance & ROI")
        carbon_out = outputs.get("Carbon Impact")

        lines = [
            "[OFFLINE RESPONSE — IBM Granite API not connected; deterministic audit-grounded summary]",
            f"1. Bill & Consumption: {bill.units_kwh:,.0f} kWh over {bill.billing_days} days "
            f"(Bill: INR {bill.bill_amount_inr:,.0f}, Period: {bill.billing_period or 'N/A'}).",
        ]
        if usage_out:
            lines.append(f"2. Usage Analysis: {usage_out.summary}")
        if solar_out:
            lines.append(f"3. Solar Sizing: {solar_out.summary}")
        if fin_out:
            roi = fin_out.key_metrics.get("annual_roi_pct")
            roi_str = f" (Annual ROI: {roi}%)" if roi is not None else ""
            lines.append(f"4. Finance & ROI: {fin_out.summary}{roi_str}")
        if carbon_out:
            lines.append(f"5. Carbon Impact: {carbon_out.summary}")
        if citations:
            cit_names = ", ".join(c.document_name for c in citations)
            lines.append(f"6. Relevant Policies: {cit_names}.")
        return "\n".join(lines)

    def answer_question(self, question: str, advisory_context: dict) -> tuple[str, list[PolicyCitation], str, bool]:
        """Answer a follow-up user question grounded in the audit context and RAG policies."""
        citations = self.retriever.retrieve(query=question, top_k=3)
        policy_text = "\n".join(
            f"- {c.document_name}: {c.relevant_extracted_information} (Eligibility: {c.eligibility_conditions})"
            for c in citations
        )
        prompt = (
            f"User Question: {question}\n\n"
            f"Audit Summary: {advisory_context}\n\n"
            f"Retrieved Policies:\n{policy_text}\n\n"
            "Answer concisely using only the provided numbers and verified policies."
        )
        try:
            llm_resp = self.llm_client.generate(prompt=prompt)
        except LLMError as exc:
            logger.warning("Primary LLM failed (%s); falling back to MockGraniteClient.", exc)
            llm_resp = MockGraniteClient().generate(prompt=prompt)

        answer = (
            self._build_offline_answer(question=question, advisory_context=advisory_context, citations=citations)
            if llm_resp.is_mock
            else llm_resp.text
        )
        return answer, citations, llm_resp.model_id, llm_resp.is_mock

    @staticmethod
    def _build_offline_answer(
        question: str,
        advisory_context: dict,
        citations: list[PolicyCitation],
    ) -> str:
        """Answer a follow-up question deterministically from saved audit outputs."""
        q = question.lower()
        agent_outputs = advisory_context.get("agent_outputs", {}) if isinstance(advisory_context, dict) else {}
        matched: list[str] = []

        topic_map = [
            (("usage", "bill", "kwh", "tariff", "demand", "power factor"), "Usage Analyzer"),
            (("solar", "rooftop", "capacity", "kw", "generation"), "Solar Sizing"),
            (("roi", "payback", "cost", "saving", "finance", "investment", "subsidy"), "Finance & ROI"),
            (("carbon", "co2", "emission", "cea", "green"), "Carbon Impact"),
        ]
        for keywords, agent_name in topic_map:
            if any(kw in q for kw in keywords) and agent_name in agent_outputs:
                summary = agent_outputs[agent_name].get("summary", "")
                if summary:
                    matched.append(f"- {agent_name}: {summary}")

        if not matched:
            for agent_name, out in agent_outputs.items():
                summary = out.get("summary", "")
                if summary:
                    matched.append(f"- {agent_name}: {summary}")

        lines = ["[OFFLINE RESPONSE — IBM Granite API not connected; grounded in saved audit]"]
        lines.extend(matched or ["- No saved audit metrics available for this question."])
        if citations:
            lines.append("Retrieved Policies: " + "; ".join(f"{c.document_name} ({c.official_source_url})" for c in citations))
        return "\n".join(lines)
