"""Inbound payloads for the two simulated lead sources.

Instagram field names vary by surface, so the lead-form model accepts a small
set of aliases. The website form is our own contract and only accepts the
documented field names. Unknown extras are ignored on both, because real
requests often carry tracking fields such as `utm_source`.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import (
    EventId,
    OptionalEmail,
    OptionalPhone,
    OptionalText,
    RequiredText,
)
from app.utils.time import ensure_utc


class InstagramSender(BaseModel):
    """Person who sent a DM or wrote a comment. The username is not a customer name."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=128)
    name: OptionalText = Field(default=None, max_length=200)
    username: OptionalText = Field(default=None, max_length=200)


class InstagramContact(BaseModel):
    """Optional contact details explicitly supplied on a DM payload."""

    model_config = ConfigDict(extra="ignore")

    email: OptionalEmail = None
    phone: OptionalPhone = None


class InstagramMessage(BaseModel):
    """DM body."""

    model_config = ConfigDict(extra="ignore")

    mid: str | None = Field(default=None, max_length=128)
    text: RequiredText = Field(min_length=1, max_length=8000)


class InstagramCommentBody(BaseModel):
    """Comment body."""

    model_config = ConfigDict(extra="ignore")

    id: str | None = Field(default=None, max_length=128)
    text: RequiredText = Field(min_length=1, max_length=8000)
    media_id: str | None = Field(default=None, max_length=128)


class InstagramDMWebhook(BaseModel):
    """Instagram direct-message simulation."""

    model_config = ConfigDict(extra="ignore")

    event_id: EventId
    event_type: Literal["instagram_dm"]
    timestamp: datetime | None = None
    sender: InstagramSender
    message: InstagramMessage
    contact: InstagramContact | None = None

    @field_validator("timestamp")
    @classmethod
    def _utc_timestamp(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class InstagramCommentWebhook(BaseModel):
    """Instagram comment simulation."""

    model_config = ConfigDict(extra="ignore")

    event_id: EventId
    event_type: Literal["instagram_comment"]
    timestamp: datetime | None = None
    sender: InstagramSender
    comment: InstagramCommentBody

    @field_validator("timestamp")
    @classmethod
    def _utc_timestamp(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class LeadFormFields(BaseModel):
    """Lead-form answers. Aliases cover the labels a form builder usually emits."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    full_name: OptionalText = Field(
        default=None,
        validation_alias=AliasChoices("full_name", "name"),
        max_length=200,
    )
    email: OptionalEmail = None
    phone_number: OptionalPhone = Field(
        default=None,
        validation_alias=AliasChoices("phone_number", "phone"),
    )
    company_name: OptionalText = Field(
        default=None,
        validation_alias=AliasChoices("company_name", "company"),
        max_length=200,
    )
    city: OptionalText = Field(
        default=None,
        validation_alias=AliasChoices("city", "location", "city_name"),
        max_length=200,
    )
    message: RequiredText = Field(
        validation_alias=AliasChoices("message", "requirement", "comments"),
        min_length=1,
        max_length=8000,
    )


class InstagramLeadFormWebhook(BaseModel):
    """Instagram lead-form simulation."""

    model_config = ConfigDict(extra="ignore")

    event_id: EventId
    event_type: Literal["instagram_lead_form"]
    timestamp: datetime | None = None
    form_id: str | None = Field(default=None, max_length=128)
    form_name: str | None = Field(default=None, max_length=200)
    fields: LeadFormFields

    @field_validator("timestamp")
    @classmethod
    def _utc_timestamp(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


class WebsiteEnquiry(BaseModel):
    """Website enquiry form. Field names are exact; this is our own contract."""

    model_config = ConfigDict(extra="ignore")

    event_id: EventId
    name: OptionalText = Field(default=None, max_length=200)
    email: OptionalEmail = None
    phone: OptionalPhone = None
    company: OptionalText = Field(default=None, max_length=200)
    location: OptionalText = Field(default=None, max_length=200)
    message: RequiredText = Field(min_length=1, max_length=8000)
    submitted_at: datetime | None = None

    @field_validator("submitted_at")
    @classmethod
    def _utc_timestamp(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value)


InstagramWebhook = Annotated[
    InstagramDMWebhook | InstagramCommentWebhook | InstagramLeadFormWebhook,
    Field(discriminator="event_type"),
]
