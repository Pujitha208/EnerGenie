"""Loader for genuine government policy documents with mandatory traceability metadata."""

import json
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class PolicyDocument(BaseModel):
    """Genuine government policy record with mandatory source metadata."""

    id: str
    document_name: str
    official_source_url: str
    publication_or_update_date: str
    category: str
    eligibility_conditions: str
    relevant_extracted_information: str
    verified: bool = True


class PolicyCitation(BaseModel):
    """Retrieved policy citation returned by RAG."""

    document_name: str
    official_source_url: str
    publication_or_update_date: str
    eligibility_conditions: str
    relevant_extracted_information: str
    relevance_score: float = Field(default=0.0, ge=0.0)
    verified: bool = True


def load_policy_documents(path: Optional[Path] = None) -> list[PolicyDocument]:
    """Load verified government policy documents from JSON."""
    target = path or (Path(__file__).resolve().parents[3] / "data" / "knowledge_base" / "govt_policies.json")
    if not target.exists():
        raise FileNotFoundError(f"Government policy knowledge base not found: {target}")
    raw = json.loads(target.read_text(encoding="utf-8"))
    return [PolicyDocument(**item) for item in raw]
