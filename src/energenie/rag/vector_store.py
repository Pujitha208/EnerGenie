"""ChromaDB vector store for government policy documents."""

import hashlib
import math
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from energenie.config import get_logger
from energenie.rag.loader import PolicyCitation, PolicyDocument

logger = get_logger("rag.vector_store")


class OfflineHashEmbeddingFunction(EmbeddingFunction[Documents]):
    """Deterministic offline embedding function for ChromaDB (no network download required)."""

    def __init__(self, dim: int = 128) -> None:
        self.dim = dim

    @staticmethod
    def name() -> str:
        return "offline-hash-v1"

    def get_config(self) -> dict[str, int]:
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: dict[str, int]) -> "OfflineHashEmbeddingFunction":
        return OfflineHashEmbeddingFunction(dim=int(config.get("dim", 128)))

    def __call__(self, input: Documents) -> Embeddings:
        embeddings: Embeddings = []
        for text in input:
            vec = [0.0] * self.dim
            for token in text.lower().split():
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:2], "little") % self.dim
                sign = 1.0 if (digest[2] % 2 == 0) else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            embeddings.append([v / norm for v in vec])
        return embeddings


class PolicyVectorStore:
    """Persistent or ephemeral ChromaDB store for verified government policies."""

    def __init__(
        self,
        persist_dir: Optional[Path] = None,
        collection_name: str = "energenie_govt_policies",
        ephemeral: bool = False,
    ) -> None:
        if ephemeral:
            self._client = chromadb.EphemeralClient()
        else:
            path = persist_dir or (Path(__file__).resolve().parents[3] / "data" / "vector_store")
            path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=OfflineHashEmbeddingFunction(),
        )

    def index_policies(self, policies: list[PolicyDocument]) -> int:
        """Index verified government policy documents into ChromaDB."""
        if not policies:
            return 0
        ids = [p.id for p in policies]
        documents = [
            f"{p.document_name}. Category: {p.category}. "
            f"Eligibility: {p.eligibility_conditions}. "
            f"Details: {p.relevant_extracted_information}"
            for p in policies
        ]
        metadatas = [
            {
                "document_name": p.document_name,
                "official_source_url": p.official_source_url,
                "publication_or_update_date": p.publication_or_update_date,
                "eligibility_conditions": p.eligibility_conditions,
                "relevant_extracted_information": p.relevant_extracted_information,
                "category": p.category,
                "verified": str(p.verified),
            }
            for p in policies
        ]
        self._collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return len(policies)

    def query(self, query_text: str, top_k: int = 3) -> list[PolicyCitation]:
        """Retrieve top-k matching policies with full mandatory metadata."""
        if self._collection.count() == 0:
            return []
        results = self._collection.query(query_texts=[query_text], n_results=min(top_k, self._collection.count()))
        metadatas = (results.get("metadatas") or [[]])[0]
        distances = (results.get("distances") or [[]])[0]

        citations: list[PolicyCitation] = []
        for idx, meta in enumerate(metadatas):
            dist = float(distances[idx]) if idx < len(distances) else 1.0
            score = round(max(0.0, 1.0 / (1.0 + dist)), 4)
            citations.append(
                PolicyCitation(
                    document_name=str(meta.get("document_name", "")),
                    official_source_url=str(meta.get("official_source_url", "")),
                    publication_or_update_date=str(meta.get("publication_or_update_date", "")),
                    eligibility_conditions=str(meta.get("eligibility_conditions", "")),
                    relevant_extracted_information=str(meta.get("relevant_extracted_information", "")),
                    relevance_score=score,
                    verified=str(meta.get("verified", "True")) == "True",
                )
            )
        return citations
