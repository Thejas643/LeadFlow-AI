"""LeadFlow AI HTTP application.

This milestone captures a lead, then qualifies and scores it when `/qualify` is called.
Routing and the durable default store are separate. The API still boots on the
in-memory store unless `LEADFLOW_STORAGE=sqlite`.
"""

import logging

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app import __version__
from app.api.exception_handlers import register_exception_handlers
from app.api.routes import health, leads, qualify, webhooks
from app.config import get_settings

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """Configure process logs once. Personal data is masked by the service layer."""
    root = logging.getLogger()
    if root.handlers:
        return
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    configure_logging()
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        summary="Capture and normalize inbound sales enquiries.",
        description=(
            "LeadFlow AI accepts simulated Instagram webhooks and website enquiries, "
            "validates them, and stores one common lead per event id. "
            "Customer messages are stored as untrusted data. "
            "POST /api/v1/leads/{lead_id}/qualify extracts facts and scores them in Python."
        ),
    )
    register_exception_handlers(application)
    application.include_router(health.router)
    application.include_router(webhooks.router)
    application.include_router(leads.router)
    application.include_router(qualify.router)

    @application.get("/", include_in_schema=False)
    def documentation() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    logger.info(
        "application.ready name=%s version=%s mock_llm=%s openai_configured=%s storage=%s",
        settings.app_name,
        __version__,
        settings.mock_llm,
        settings.openai_configured,
        settings.storage_backend,
    )
    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
