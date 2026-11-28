"""Stored webhook record. This is the capture audit, separate from the lead."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.utils.time import format_utc


class WebhookEventRecord(BaseModel):
    """First accepted delivery of a webhook event.

    A retry increments `retry_count` and does not create another lead or another row.
    """

    model_config = ConfigDict(extra="forbid")

    channel: Literal["instagram", "website"]
    event_id: str
    lead_id: str
    received_at: datetime
    source_timestamp: datetime | None = None
    retry_count: int = Field(default=0, ge=0)
    payload: dict[str, Any]

    @field_serializer("received_at", "source_timestamp", when_used="json")
    def serialize_timestamps(self, value: datetime | None) -> str | None:
        """Write UTC with `+00:00`. A missing source clock stays null."""
        if value is None:
            return None
        return format_utc(value)
