"""Unit tests for configuration, logging, and FastAPI startup."""

from energenie import __version__
from energenie.api.main import app, health_check
from energenie.config import Settings, get_logger, setup_logging


def test_settings_defaults() -> None:
    """Verify default Settings values load cleanly without .env."""
    settings = Settings(_env_file=None)
    assert settings.app_name == "EnerGenie"
    assert settings.api_port == 8000
    assert settings.is_granite_configured is False


def test_settings_granite_configured() -> None:
    """Verify is_granite_configured requires both key and project ID."""
    settings = Settings(
        _env_file=None,
        watsonx_api_key="dummy-key",
        watsonx_project_id="dummy-project",
    )
    assert settings.is_granite_configured is True


def test_logging_setup() -> None:
    """Verify centralized logger initializes with expected namespace."""
    root = setup_logging("DEBUG")
    child = get_logger("test")
    assert root.name == "energenie"
    assert child.name == "energenie.test"


def test_health_endpoint() -> None:
    """Verify FastAPI health_check() route handler returns expected metadata."""
    assert app.title == "EnerGenie"
    data = health_check()
    assert data["status"] == "ok"
    assert data["app"] == "EnerGenie"
    assert data["version"] == __version__
    assert data["environment"] in {"development", "staging", "production", "test"}
