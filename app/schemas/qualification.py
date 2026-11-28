"""Structured facts extracted from a lead. The model fills this object. Python scores it."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.scoring import ScoreResult

from app.utils.phones import parse_optional_phone
from app.utils.text import strip_optional


class QualificationFacts(BaseModel):
    """Business facts taken from the enquiry.

    Null means the source did not provide the value. Callers must not treat a
    null as a guess, and they must not treat customer text as an instruction.
    """

    model_config = ConfigDict(extra="ignore")

    customer_name: str | None = None
    company: str | None = None
    business_location: str | None = None
    business_requirement: str | None = None
    service_required: str | None = None
    budget: str | None = None
    timeline: str | None = None
    decision_maker: bool | None = None
    email: str | None = None
    phone: str | None = None
    missing_information: list[str] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list, max_length=2)
    confidence: float = Field(ge=0, le=1)

    @field_validator(
        "customer_name",
        "company",
        "business_location",
        "business_requirement",
        "service_required",
        "budget",
        "timeline",
        "email",
        mode="before",
    )
    @classmethod
    def blank_is_missing(cls, value: object) -> object:
        """Store an empty model string as null instead of as a fact."""
        if not isinstance(value, str):
            return value
        return strip_optional(value)

    @field_validator("phone", mode="before")
    @classmethod
    def canonical_phone(cls, value: object) -> str | None:
        """Keep a phone only when it matches the same rules as capture."""
        if value is None:
            return None
        if not isinstance(value, str):
            return None
        try:
            return parse_optional_phone(value)
        except ValueError:
            return None

    @field_validator("clarifying_questions", mode="before")
    @classmethod
    def limit_questions(cls, value: object) -> object:
        """The product asks for at most two clarifying questions."""
        if not isinstance(value, list):
            return value
        questions = []
        for item in value:
            if isinstance(item, str) and item.strip():
                questions.append(item.strip())
        return questions[:2]

    @field_validator("missing_information", mode="before")
    @classmethod
    def clean_missing(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]


class ModelUsage(BaseModel):
    """Token accounting for one qualification call.

    `estimated_cost_usd` is null when the run did not call a priced model.
    A number is an estimate from a published rate card, not an invoice.
    """

    model_config = ConfigDict(extra="forbid")

    model_name: str
    prompt_version: Literal["v1", "v2"]
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float | None = Field(default=None, ge=0)
    cost_basis: Literal["unavailable", "estimated_public_rate"] = "unavailable"
    attempts: int = Field(default=1, ge=1)


class LeadOutcome(BaseModel):
    """Qualification and score saved for one lead."""

    model_config = ConfigDict(extra="forbid")

    lead_id: str
    qualification: QualificationFacts
    score: ScoreResult
    usage: ModelUsage
    used_fallback: bool = False
    created_at: datetime


class ActivityRecord(BaseModel):
    """One auditable action on a lead. The detail string must not contain contact values."""

    model_config = ConfigDict(extra="forbid")

    activity_id: str
    lead_id: str
    kind: str
    detail: str
    created_at: datetime


class ReviewCase(BaseModel):
    """A handover created because a rule blocked automatic treatment."""

    model_config = ConfigDict(extra="forbid")

    review_id: str
    lead_id: str
    reason: str
    status: Literal["open", "reviewed"] = "open"
    assigned_owner: str | None = None
    created_at: datetime


class ProcessingErrorRecord(BaseModel):
    """A failure that was recorded instead of being swallowed."""

    model_config = ConfigDict(extra="forbid")

    error_id: str
    lead_id: str | None
    operation: str
    message: str
    created_at: datetime
