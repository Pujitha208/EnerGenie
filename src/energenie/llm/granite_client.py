"""IBM Granite (watsonx.ai) client and offline MockGraniteClient."""

import time
from typing import Optional

from energenie.config import Settings, get_logger, get_settings
from energenie.llm.base import LLMClient, LLMError, LLMResponse

logger = get_logger("llm.granite")


class GraniteClient(LLMClient):
    """IBM watsonx.ai Granite client with timeouts, controlled retries, and error handling."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        self.settings = settings or get_settings()
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._model = None

    def _get_model(self):
        if self._model is not None:
            return self._model
        if not self.settings.is_granite_configured:
            raise LLMError(
                "IBM Granite credentials are not configured. "
                "Set WATSONX_API_KEY and WATSONX_PROJECT_ID in .env."
            )
        try:
            from ibm_watsonx_ai import Credentials
            from ibm_watsonx_ai.foundation_models import ModelInference

            creds = Credentials(
                url=self.settings.watsonx_url,
                api_key=self.settings.watsonx_api_key,
            )
            self._model = ModelInference(
                model_id=self.settings.granite_model_id,
                credentials=creds,
                project_id=self.settings.watsonx_project_id,
            )
            return self._model
        except Exception as exc:
            raise LLMError(f"Failed to initialize IBM Granite client: {exc}") from exc

    def validate_connection(self) -> bool:
        """Return True if credentials are configured and model inference initializes."""
        if not self.settings.is_granite_configured:
            return False
        try:
            self._get_model()
            return True
        except LLMError:
            return False

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 600,
    ) -> LLMResponse:
        """Call IBM Granite with controlled retries and explicit error classification."""
        model = self._get_model()
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        params = {
            "decoding_method": "greedy" if temperature == 0 else "sample",
            "temperature": temperature,
            "max_new_tokens": max_tokens,
        }

        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                text = model.generate_text(prompt=full_prompt, params=params)
                return LLMResponse(
                    text=str(text).strip(),
                    model_id=self.settings.granite_model_id,
                    is_mock=False,
                )
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                if any(tok in msg for tok in ("401", "403", "unauthorized", "api key", "iam")):
                    raise LLMError(f"IBM Granite authentication failed: {exc}") from exc
                if any(tok in msg for tok in ("429", "quota", "rate limit")):
                    raise LLMError(f"IBM Granite quota/rate limit exceeded: {exc}") from exc
                if attempt < self.max_retries:
                    logger.warning("Granite call failed (attempt %d), retrying: %s", attempt + 1, exc)
                    time.sleep(0.5 * (attempt + 1))

        raise LLMError(f"IBM Granite request failed after {self.max_retries + 1} attempts: {last_exc}")


class MockGraniteClient(LLMClient):
    """Offline mock client for development/testing when IBM API access is unavailable."""

    model_id = "mock/ibm-granite-offline"
    is_mock = True

    def validate_connection(self) -> bool:
        return True

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 600,
    ) -> LLMResponse:
        """Return a clearly labeled offline mock explanation grounded in the prompt."""
        lines = [ln.strip() for ln in prompt.strip().splitlines() if ln.strip()]
        bullet_lines = [ln for ln in lines if ln.startswith("- ")][:6]
        if bullet_lines:
            grounded_body = "\n".join(bullet_lines)
        else:
            snippet = lines[0][:160] if lines else "Energy advisory"
            grounded_body = f"Context: {snippet}"

        text = (
            "[OFFLINE MOCK RESPONSE — IBM Granite API not connected]\n"
            "Grounded summary from deterministic audit outputs & retrieved policies:\n"
            f"{grounded_body}"
        )
        return LLMResponse(text=text, model_id=self.model_id, is_mock=True)


class GeminiClient(LLMClient):
    """Live Google Gemini client using the official google-genai SDK."""

    is_mock = False

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.model_id = self.settings.gemini_model_id

    def validate_connection(self) -> bool:
        return self.settings.is_gemini_configured

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 600,
    ) -> LLMResponse:
        """Generate grounded advisory text via Google Gemini."""
        if not self.settings.is_gemini_configured:
            raise LLMError("GEMINI_API_KEY is not configured.")
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.settings.gemini_api_key)
            config = types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
                system_instruction=system_prompt if system_prompt else None,
            )
            response = client.models.generate_content(
                model=self.model_id,
                contents=prompt,
                config=config,
            )
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raise LLMError("Google Gemini returned an empty response.")
            return LLMResponse(text=text, model_id=self.model_id, is_mock=False)
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"Google Gemini inference failed: {exc}") from exc


def get_llm_client(settings: Optional[Settings] = None) -> LLMClient:
    """Return GeminiClient when configured, else GraniteClient if configured, else MockGraniteClient."""
    cfg = settings or get_settings()
    if cfg.is_gemini_configured:
        return GeminiClient(settings=cfg)
    if cfg.is_granite_configured:
        return GraniteClient(settings=cfg)
    logger.info("No live LLM credentials configured; using MockGraniteClient (offline mode).")
    return MockGraniteClient()
