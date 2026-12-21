"""Pydantic models for specialist agent outputs and central orchestrator."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from energenie.models.bill import BillData


class AgentStatus(str, Enum):
    """Execution status of an individual specialist agent."""

    SUCCESS = "success"
    INSUFFICIENT_DATA = "insufficient_data"
    INVALID_INPUT = "invalid_input"
    FAILED = "failed"


class FieldProvenance(str, Enum):
    """Origin of a bill or facility field used in calculations."""

    PDF_EXTRACTED = "PDF_EXTRACTED"
    USER_CONFIRMED = "USER_CONFIRMED"
    FACILITY_VERIFIED = "FACILITY_VERIFIED"
    ASSUMED = "ASSUMED"
    MISSING = "MISSING"


class SpecialistAgentOutput(BaseModel):
    """Structured output returned by each specialist agent."""

    agent_name: str
    status: AgentStatus
    summary: str
    key_metrics: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class ConsolidatedAdvisoryResult(BaseModel):
    """Unified output produced by the Central Orchestrator."""

    bill: BillData
    missing_bill_fields: list[str] = Field(default_factory=list)
    provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
    agent_outputs: dict[str, SpecialistAgentOutput] = Field(default_factory=dict)
    failed_agents: list[str] = Field(default_factory=list)
    all_assumptions: list[str] = Field(default_factory=list)
