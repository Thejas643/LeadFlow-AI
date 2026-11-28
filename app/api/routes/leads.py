"""Read routes for captured leads and webhook audit records."""

from fastapi import APIRouter, Depends

from app.api.deps import get_webhook_service
from app.schemas.leads import NormalizedLead
from app.schemas.responses import ErrorResponse, LeadListResponse, WebhookEventListResponse
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/api/v1", tags=["leads"])


@router.get("/leads", response_model=LeadListResponse, summary="List captured leads")
def list_leads(service: WebhookService = Depends(get_webhook_service)) -> LeadListResponse:
    """Return leads newest first. Statistics are counted from this store, not hard-coded."""
    leads = service.list_leads()
    return LeadListResponse(count=len(leads), leads=leads)


@router.get(
    "/leads/{lead_id}",
    response_model=NormalizedLead,
    responses={404: {"model": ErrorResponse}},
    summary="Get one captured lead",
)
def get_lead(lead_id: str, service: WebhookService = Depends(get_webhook_service)) -> NormalizedLead:
    """Return the normalized lead created by a webhook."""
    return service.get_lead(lead_id)


@router.get(
    "/webhook-events",
    response_model=WebhookEventListResponse,
    summary="List accepted webhook events",
)
def list_webhook_events(
    service: WebhookService = Depends(get_webhook_service),
) -> WebhookEventListResponse:
    """Return the capture audit. Operator-only data, including the original payload."""
    events = service.list_events()
    return WebhookEventListResponse(count=len(events), events=events)
