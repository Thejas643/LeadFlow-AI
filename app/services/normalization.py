"""Map validated source payloads onto the common lead schema.

This module does not read intent, score the lead, or pull entities out of free
text. A phone number written only inside the message stays in `original_message`.
That split is deliberate: customer text is untrusted data, and capture must not
follow instructions embedded in it.
"""

from app.schemas.leads import LeadSource, LeadStatus, NormalizedLead
from app.schemas.webhooks import (
    InstagramCommentWebhook,
    InstagramDMWebhook,
    InstagramLeadFormWebhook,
    WebsiteEnquiry,
)
from app.utils.ids import new_lead_id
from app.utils.time import utcnow


def normalize_instagram_dm(payload: InstagramDMWebhook) -> NormalizedLead:
    """Map a direct message. The sender username is never copied into the name."""
    contact = payload.contact
    return _build(
        source=LeadSource.INSTAGRAM_DM,
        event_id=payload.event_id,
        name=payload.sender.name,
        email=str(contact.email) if contact and contact.email else None,
        phone=contact.phone if contact else None,
        company=None,
        location=None,
        message=payload.message.text,
    )


def normalize_instagram_comment(payload: InstagramCommentWebhook) -> NormalizedLead:
    """Map a comment. Comments rarely carry structured contact fields."""
    return _build(
        source=LeadSource.INSTAGRAM_COMMENT,
        event_id=payload.event_id,
        name=payload.sender.name,
        email=None,
        phone=None,
        company=None,
        location=None,
        message=payload.comment.text,
    )


def normalize_instagram_lead_form(payload: InstagramLeadFormWebhook) -> NormalizedLead:
    """Map explicit form answers. Missing answers stay null."""
    fields = payload.fields
    return _build(
        source=LeadSource.INSTAGRAM_LEAD_FORM,
        event_id=payload.event_id,
        name=fields.full_name,
        email=str(fields.email) if fields.email else None,
        phone=fields.phone_number,
        company=fields.company_name,
        location=fields.city,
        message=fields.message,
    )


def normalize_website(payload: WebsiteEnquiry) -> NormalizedLead:
    """Map a website enquiry form."""
    return _build(
        source=LeadSource.WEBSITE_FORM,
        event_id=payload.event_id,
        name=payload.name,
        email=str(payload.email) if payload.email else None,
        phone=payload.phone,
        company=payload.company,
        location=payload.location,
        message=payload.message,
    )


def _build(
    *,
    source: LeadSource,
    event_id: str,
    name: str | None,
    email: str | None,
    phone: str | None,
    company: str | None,
    location: str | None,
    message: str,
) -> NormalizedLead:
    return NormalizedLead(
        lead_id=new_lead_id(),
        source=source,
        source_event_id=event_id,
        name=name,
        email=email,
        phone=phone,
        company=company,
        location=location,
        original_message=message,
        created_at=utcnow(),
        status=LeadStatus.NEW,
    )
