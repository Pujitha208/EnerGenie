"""Abstract LLM client interface and response/error types."""

from abc import ABC, abstractmethod
from typing import Optional

from pydantic import BaseModel


class LLMError(RuntimeError):
    """Raised when an LLM call fails (auth, quota, timeout, or network)."""


class LLMResponse(BaseModel):
    """Structured response from an LLM client."""

    text: str
    model_id: str
    is_mock: bool = False


class LLMClient(ABC):
    """Abstract interface for LLM providers."""

    is_mock: bool = False

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 600,
    ) -> LLMResponse:
        """Generate a text completion for the given prompt."""

    @abstractmethod
    def validate_connection(self) -> bool:
        """Verify whether the LLM client is configured and reachable."""
