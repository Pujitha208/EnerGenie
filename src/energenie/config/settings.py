"""Centralized application settings using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "EnerGenie"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = True
    log_level: str = "INFO"

    # API & Frontend
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    backend_url: str = "http://127.0.0.1:8000"

    # Paths & Storage
    database_url: str = "sqlite:///./data/energenie.db"
    knowledge_base_dir: Path = PROJECT_ROOT / "data" / "knowledge_base"
    vector_store_dir: Path = PROJECT_ROOT / "data" / "vector_store"
    sample_bills_dir: Path = PROJECT_ROOT / "data" / "sample_bills"

    # Google Gemini
    gemini_api_key: str = ""
    gemini_model_id: str = "gemini-3.5-flash-lite"

    # IBM watsonx.ai (Granite)
    watsonx_api_key: str = ""
    watsonx_project_id: str = ""
    watsonx_url: str = "https://us-south.ml.cloud.ibm.com"
    granite_model_id: str = "ibm/granite-3-8b-instruct"

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def is_granite_configured(self) -> bool:
        """Return True only when both API key and project ID are provided."""
        return bool(self.watsonx_api_key.strip() and self.watsonx_project_id.strip())


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
