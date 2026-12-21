"""Unit tests for IBM Granite client, MockGraniteClient, and Government Policy RAG."""

import pytest

from energenie.config import Settings
from energenie.llm.base import LLMError
from energenie.llm.granite_client import GraniteClient, MockGraniteClient, get_llm_client
from energenie.rag.loader import load_policy_documents
from energenie.rag.retriever import PolicyRetriever


def test_mock_granite_client_marked_as_mock() -> None:
    """Verify MockGraniteClient clearly identifies responses as offline mock."""
    client = MockGraniteClient()
    assert client.validate_connection() is True
    resp = client.generate("Summarize solar sizing for SME.")
    assert resp.is_mock is True
    assert "OFFLINE MOCK" in resp.text


def test_granite_client_requires_credentials() -> None:
    """Verify GraniteClient raises LLMError when credentials are missing."""
    settings = Settings(_env_file=None, watsonx_api_key="", watsonx_project_id="")
    client = GraniteClient(settings=settings)
    assert client.validate_connection() is False
    with pytest.raises(LLMError):
        client.generate("Hello")
    assert isinstance(get_llm_client(settings), MockGraniteClient)


def test_rag_policy_retrieval_with_mandatory_metadata() -> None:
    """Verify genuine government policies are retrieved with all 5 mandatory metadata fields."""
    policies = load_policy_documents()
    assert len(policies) >= 4

    retriever = PolicyRetriever(ephemeral=True)
    citations = retriever.retrieve("rooftop solar net metering MSME", top_k=2)
    assert len(citations) == 2
    for cit in citations:
        assert cit.document_name
        assert cit.official_source_url.startswith("https://")
        assert cit.publication_or_update_date
        assert cit.eligibility_conditions
        assert cit.relevant_extracted_information
        assert cit.verified is True


def test_offline_hash_embedding_config_roundtrip() -> None:
    """Verify OfflineHashEmbeddingFunction get_config/build_from_config preserves dim."""
    from energenie.rag.vector_store import OfflineHashEmbeddingFunction

    ef = OfflineHashEmbeddingFunction(dim=64)
    cfg = ef.get_config()
    assert cfg == {"dim": 64}
    rebuilt = OfflineHashEmbeddingFunction.build_from_config(cfg)
    assert rebuilt.dim == 64
    assert len(rebuilt(["solar policy"])[0]) == 64


def test_gemini_client_success_and_missing_credentials(monkeypatch) -> None:
    """Verify GeminiClient returns live response when configured and raises LLMError when missing."""
    from types import SimpleNamespace
    import pytest
    from energenie.config.settings import Settings
    from energenie.llm.base import LLMError
    from energenie.llm.granite_client import GeminiClient, MockGraniteClient, get_llm_client

    # Missing credentials -> get_llm_client returns MockGraniteClient
    empty_settings = Settings(gemini_api_key="", watsonx_api_key="", watsonx_project_id="")
    assert isinstance(get_llm_client(empty_settings), MockGraniteClient)

    unconfigured = GeminiClient(settings=empty_settings)
    with pytest.raises(LLMError):
        unconfigured.generate("Hello")

    # Configured -> mocked google.genai.Client
    class FakeModels:
        def generate_content(self, model, contents, config):
            return SimpleNamespace(text="Gemini live advisory response.")

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeGenAIClient)
    live_settings = Settings(gemini_api_key="test-key-not-real", gemini_model_id="gemini-2.5-flash")
    client = get_llm_client(live_settings)
    assert isinstance(client, GeminiClient)
    resp = client.generate("Summarize solar audit")
    assert resp.is_mock is False
    assert resp.model_id == "gemini-2.5-flash"
    assert resp.text == "Gemini live advisory response."


def test_advisor_falls_back_to_mock_on_gemini_failure() -> None:
    """Verify EnergyAdvisorService falls back to offline mode if GeminiClient raises LLMError."""
    from energenie.agents.advisor import EnergyAdvisorService
    from energenie.llm.base import LLMError
    from energenie.llm.granite_client import GeminiClient
    from energenie.models.bill import BillData

    class FailingGeminiClient(GeminiClient):
        def generate(self, prompt, system_prompt=None, temperature=0.2, max_tokens=600):
            raise LLMError("Simulated API failure")

    service = EnergyAdvisorService(llm_client=FailingGeminiClient())
    bill = BillData(units_kwh=12000.0, billing_days=30, bill_amount_inr=102000.0)
    res = service.generate_advisory(bill=bill)
    assert res.is_mock_llm is True
    assert "OFFLINE RESPONSE" in res.ai_explanation
