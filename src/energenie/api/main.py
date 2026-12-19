"""FastAPI application entry point for EnerGenie."""

from fastapi import FastAPI

from energenie import __version__
from energenie.api.routes import router as advisory_router
from energenie.config import get_logger, get_settings, setup_logging

settings = get_settings()
setup_logging(settings.log_level)
logger = get_logger("api")

app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description="Agentic AI Energy Advisor for Small and Medium Industries",
)
app.include_router(advisory_router)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Return service health status."""
    logger.debug("Health check requested")
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": __version__,
        "environment": settings.app_env,
    }
