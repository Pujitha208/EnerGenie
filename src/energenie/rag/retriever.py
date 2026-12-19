"""High-level policy retriever combining loader and ChromaDB vector store."""

from pathlib import Path
from typing import Optional

from energenie.rag.loader import PolicyCitation, load_policy_documents
from energenie.rag.vector_store import PolicyVectorStore


class PolicyRetriever:
    """Retrieves verified government policy citations for EnerGenie queries."""

    def __init__(
        self,
        policies_path: Optional[Path] = None,
        persist_dir: Optional[Path] = None,
        ephemeral: bool = False,
    ) -> None:
        self.store = PolicyVectorStore(persist_dir=persist_dir, ephemeral=ephemeral)
        policies = load_policy_documents(policies_path)
        self.store.index_policies(policies)

    def retrieve(self, query: str, top_k: int = 3) -> list[PolicyCitation]:
        """Retrieve relevant government policies with full source metadata."""
        return self.store.query(query_text=query, top_k=top_k)
