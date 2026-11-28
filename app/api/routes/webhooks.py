"""Webhook capture routes."""

from fastapi import APIRouter, Depends

from app.api.deps import get_webhook_service
from app.schemas.responses import CaptureResponse, ErrorResponse
from app.schemas.webhooks import InstagramWebhook, WebsiteEnquiry
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/api/v1", tags=["capture"])


@router.post(
    "/webhooks/instagram",
    response_model=CaptureResponse,
    responses={422: {"model": ErrorResponse}},
    summary="Capture an Instagram-style lead",
)
def capture_instagram(
    payload: InstagramWebhook,
    service: WebhookService = Depends(get_webhook_service),
) -> CaptureResponse:
    """Accept an Instagram DM, comment, or lead form.

    The first delivery creates a lead with status `NEW`. A repeated `event_id`
    returns that same lead and does not overwrite it.
    """
    return service.capture_instagram(payload)


@router.post(
    "/webhooks/website",
    response_model=CaptureResponse,
    responses={422: {"model": ErrorResponse}},
    summary="Capture a website enquiry",
)
def capture_website(
    payload: WebsiteEnquiry,
    service: WebhookService = Depends(get_webhook_service),
) -> CaptureResponse:
    """Accept a website form submission.

    Contact fields may be omitted. A present email or phone must be valid.
    Text inside `message` is stored and is not treated as a command.
    """
    return service.capture_website(payload)
