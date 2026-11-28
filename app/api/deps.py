"""FastAPI dependencies."""

from fastapi import Depends

from app.config import Settings, get_settings
from app.database.session import resolve_sqlite_url, sqlite_repository
from app.services.lead_repository import InMemoryLeadRepository
from app.services.webhook_service import WebhookService
from app.workflows.qualify import LeadWorkflow

_memory = InMemoryLeadRepository()


def get_repository() -> InMemoryLeadRepository:
    """Return the capture store selected by `LEADFLOW_STORAGE`.

    The default is the in-memory store, which is what the capture tests bind to.
    `LEADFLOW_STORAGE=sqlite` uses the CRM file from `DATABASE_URL`.
    Tests replace this function with `app.dependency_overrides`.
    """
    settings = get_settings()
    if settings.storage_backend == "sqlite":
        return sqlite_repository(resolve_sqlite_url(settings.database_url))  # type: ignore[return-value]
    return _memory


def get_webhook_service(
    repository: InMemoryLeadRepository = Depends(get_repository),
) -> WebhookService:
    """Build a webhook service around the current repository."""
    return WebhookService(repository)


def get_workflow(
    repository: InMemoryLeadRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
) -> LeadWorkflow:
    """Build the qualification workflow. Mock mode never calls OpenAI."""
    return LeadWorkflow(repository, settings)
