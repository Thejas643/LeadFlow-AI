"""HTTP error bodies.

Validation failures return field names and messages, not the raw payload and not
an internal stack trace.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.services.exceptions import InvalidStatusTransition, LeadNotFoundError, QualificationNotFoundError

logger = logging.getLogger(__name__)


def validation_error_body(exc: RequestValidationError) -> dict[str, Any]:
    """Convert a Pydantic/FastAPI validation error into the public error contract."""
    field_errors: list[dict[str, str]] = []
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", ()) if part != "body"]
        field_errors.append(
            {
                "field": ".".join(location) if location else "body",
                "message": str(error.get("msg", "Invalid value")),
            }
        )
    return {
        "error": "invalid_payload",
        "detail": "The webhook payload failed validation and was not stored.",
        "field_errors": field_errors,
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the API error contract to the application."""

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        logger.info(
            "payload.rejected method=%s path=%s error_count=%s",
            request.method,
            request.url.path,
            len(exc.errors()),
        )
        return JSONResponse(status_code=422, content=validation_error_body(exc))

    @app.exception_handler(LeadNotFoundError)
    async def handle_missing(request: Request, exc: LeadNotFoundError) -> JSONResponse:
        logger.info("lead.missing path=%s lead_id=%s", request.url.path, exc.lead_id)
        return JSONResponse(
            status_code=404,
            content={
                "error": "lead_not_found",
                "detail": f"No lead exists with id {exc.lead_id}.",
            },
        )

    @app.exception_handler(QualificationNotFoundError)
    async def handle_unqualified(request: Request, exc: QualificationNotFoundError) -> JSONResponse:
        logger.info("qualification.missing path=%s lead_id=%s", request.url.path, exc.lead_id)
        return JSONResponse(
            status_code=404,
            content={
                "error": "qualification_not_found",
                "detail": f"Lead {exc.lead_id} has not been qualified.",
            },
        )

    @app.exception_handler(InvalidStatusTransition)
    async def handle_transition(request: Request, exc: InvalidStatusTransition) -> JSONResponse:
        logger.info(
            "status.rejected path=%s current=%s target=%s",
            request.url.path,
            exc.current,
            exc.target,
        )
        return JSONResponse(
            status_code=409,
            content={
                "error": "invalid_status_transition",
                "detail": f"Cannot change lead status from {exc.current} to {exc.target}.",
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "detail": "LeadFlow could not complete this request.",
            },
        )
