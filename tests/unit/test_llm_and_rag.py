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
