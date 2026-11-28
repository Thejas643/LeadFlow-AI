"""Webhook capture application service."""

import logging
from datetime import datetime
from typing import Literal

from app.schemas.responses import CaptureResponse
from app.schemas.events import WebhookEventRecord
from app.schemas.leads import NormalizedLead
from app.schemas.webhooks import (
    InstagramCommentWebhook,
    InstagramDMWebhook,
    InstagramLeadFormWebhook,
    InstagramWebhook,
    WebsiteEnquiry,
)
from app.services.exceptions import LeadNotFoundError
from app.services.lead_repository import LeadRepository
from app.services.normalization import (
    normalize_instagram_comment,
    normalize_instagram_dm,
    normalize_instagram_lead_form,
    normalize_website,
)
from app.utils.masking import mask_email, mask_name, mask_phone, redact_free_text

logger = logging.getLogger(__name__)

InstagramPayload = InstagramWebhook


class WebhookService:
    """Validate-then-store orchestration for one inbound event.

    The route has already parsed the body into a Pydantic model. This service
    decides whether the event is new, builds the common lead, and writes the
    audit record. It does not qualify or score the lead.
    """

    def __init__(self, repository: LeadRepository) -> None:
        self._repository = repository

    def capture_instagram(self, payload: InstagramPayload) -> CaptureResponse:
        """Capture one Instagram-style event."""
        return self._capture("instagram", payload)

    def capture_website(self, payload: WebsiteEnquiry) -> CaptureResponse:
        """Capture one website enquiry."""
        return self._capture("website", payload)

    def list_leads(self) -> list[NormalizedLead]:
        """Return captured leads, newest first."""
        return self._repository.list_leads()

    def get_lead(self, lead_id: str) -> NormalizedLead:
        """Return one lead or raise `LeadNotFoundError`."""
        lead = self._repository.get_lead(lead_id)
        if lead is None:
            raise LeadNotFoundError(lead_id)
        return lead

    def list_events(self) -> list[WebhookEventRecord]:
        """Return the webhook audit, newest first."""
        return self._repository.list_events()

    def _capture(
        self,
        channel: Literal["instagram", "website"],
        payload: InstagramPayload | WebsiteEnquiry,
    ) -> CaptureResponse:
        lead, duplicate = self._repository.upsert_new(
            channel=channel,
            event_id=payload.event_id,
            payload=payload.model_dump(mode="json"),
            source_timestamp=_source_timestamp(payload),
            lead_factory=lambda: _normalize(payload),
        )
        logger.info(
            "lead.captured channel=%s event_id=%s lead_id=%s duplicate=%s name=%s email=%s phone=%s message_chars=%s",
            channel,
            payload.event_id,
            lead.lead_id,
            duplicate,
            mask_name(lead.name),
            mask_email(lead.email),
            mask_phone(lead.phone),
            len(lead.original_message),
        )
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("lead.message_preview %s", redact_free_text(lead.original_message))
        return CaptureResponse(accepted=True, duplicate=duplicate, lead=lead)


def _normalize(payload: InstagramPayload | WebsiteEnquiry) -> NormalizedLead:
    if isinstance(payload, WebsiteEnquiry):
        return normalize_website(payload)
    if isinstance(payload, InstagramDMWebhook):
        return normalize_instagram_dm(payload)
    if isinstance(payload, InstagramCommentWebhook):
        return normalize_instagram_comment(payload)
    if isinstance(payload, InstagramLeadFormWebhook):
        return normalize_instagram_lead_form(payload)
    raise TypeError(f"Unsupported webhook payload: {type(payload)!r}")


def _source_timestamp(payload: InstagramPayload | WebsiteEnquiry) -> datetime | None:
    if isinstance(payload, WebsiteEnquiry):
        return payload.submitted_at
    return payload.timestamp
