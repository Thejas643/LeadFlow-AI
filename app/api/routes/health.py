"""Liveness route."""

from fastapi import APIRouter

from app import __version__
from app.config import get_settings
from app.schemas.responses import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that the capture API is running.

    `openai_configured` is true or false only. The key is never included.
    """
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=__version__,
        mock_llm=settings.mock_llm,
        openai_configured=settings.openai_configured,
        storage=settings.storage_backend,
    )
