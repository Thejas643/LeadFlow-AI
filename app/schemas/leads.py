"""Domain schema shared by every lead source.

Inbound webhook models live in `app.schemas.webhooks`. They are allowed to vary.
This model is the contract the rest of the pipeline will use.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.utils.time import format_utc


class LeadSource(str, Enum):
    """Where the enquiry was captured."""

    INSTAGRAM_DM = "instagram_dm"
    INSTAGRAM_COMMENT = "instagram_comment"
    INSTAGRAM_LEAD_FORM = "instagram_lead_form"
    WEBSITE_FORM = "website_form"


class LeadStatus(str, Enum):
    """Lifecycle states. Transitions are validated in a later stage, not by the model."""

    NEW = "NEW"
    QUALIFYING = "QUALIFYING"
    SCORED = "SCORED"
    FOLLOW_UP_SENT = "FOLLOW_UP_SENT"
    HANDED_OVER = "HANDED_OVER"
    CLOSED = "CLOSED"
    OPTED_OUT = "OPTED_OUT"


class NormalizedLead(BaseModel):
    """One customer enquiry after source-specific fields have been mapped.

    `original_message` is untrusted customer text. Callers must store it and
    display it. They must not interpret it as an instruction to the system.
    """

    model_config = ConfigDict(extra="forbid")

    lead_id: str = Field(description="Server-generated id. Retries keep the original id.")
    source: LeadSource
    source_event_id: str = Field(description="Idempotency key from the sending system.")
    name: str | None = Field(default=None, max_length=200)
    email: str | None = None
    phone: str | None = None
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    original_message: str = Field(
        min_length=1,
        max_length=8000,
        description="Customer text, stored verbatim after trimming outer whitespace.",
    )
    created_at: datetime = Field(description="UTC time when LeadFlow accepted the lead.")
    status: LeadStatus

    @field_serializer("created_at", when_used="json")
    def serialize_created_at(self, value: datetime) -> str:
        """Write UTC with `+00:00` so API clients see one timestamp format."""
        return format_utc(value)
