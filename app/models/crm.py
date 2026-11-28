"""CRM tables.

One row in `leads` is one customer. Webhook deliveries, qualifications, scores,
activities, follow-ups, reviews, and processing errors hang off that row.
"""

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared metadata for the CRM schema."""


class LeadRow(Base):
    """Durable lead. Contact fields stay null until a source provides them."""

    __tablename__ = "leads"

    lead_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    source_event_id: Mapped[str] = mapped_column(String(128))
    name: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320), index=True)
    phone: Mapped[str | None] = mapped_column(String(20), index=True)
    company: Mapped[str | None] = mapped_column(String(200))
    location: Mapped[str | None] = mapped_column(String(200))
    original_message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(32))
    assigned_owner: Mapped[str | None] = mapped_column(String(200))


class WebhookEventRow(Base):
    """One accepted delivery. A retry updates `retry_count` instead of inserting."""

    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("channel", "event_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    channel: Mapped[str] = mapped_column(String(32))
    event_id: Mapped[str] = mapped_column(String(128))
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.lead_id"))
    received_at: Mapped[str] = mapped_column(String(40))
    source_timestamp: Mapped[str | None] = mapped_column(String(40))
    retry_count: Mapped[int]
    payload: Mapped[str] = mapped_column(Text)


class QualificationRow(Base):
    """Latest structured extraction for a lead."""

    __tablename__ = "qualifications"

    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.lead_id"), primary_key=True)
    payload: Mapped[str] = mapped_column(Text)
    model_name: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(8))
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    estimated_cost_usd: Mapped[float | None]
    cost_basis: Mapped[str] = mapped_column(String(40))
    attempts: Mapped[int]
    used_fallback: Mapped[bool]
    created_at: Mapped[str] = mapped_column(String(40))


class ScoreRow(Base):
    """Latest Python score for a lead."""

    __tablename__ = "scores"

    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.lead_id"), primary_key=True)
    score: Mapped[int]
    classification: Mapped[str] = mapped_column(String(16))
    payload: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40))


class ActivityRow(Base):
    """Append-only audit row. `detail` must not contain contact values."""

    __tablename__ = "activities"

    activity_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.lead_id"))
    kind: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40))


class FollowUpRow(Base):
    """Outbound message slot. Routing fills this table in a later phase."""

    __tablename__ = "follow_ups"

    follow_up_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.lead_id"))
    route: Mapped[str] = mapped_column(String(16), default="")
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[str] = mapped_column(String(40))


class ReviewCaseRow(Base):
    """Human handover created by a safety or confidence rule."""

    __tablename__ = "human_review_cases"

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.lead_id"))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    assigned_owner: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[str] = mapped_column(String(40))


class ProcessingErrorRow(Base):
    """Error queue. The message explains the failure without quoting the customer."""

    __tablename__ = "processing_errors"

    error_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.lead_id"))
    operation: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40))
