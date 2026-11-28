"""API response bodies."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.events import WebhookEventRecord
from app.schemas.leads import NormalizedLead
from app.schemas.qualification import ModelUsage, QualificationFacts
from app.schemas.scoring import ScoreResult


class FieldError(BaseModel):
    """One invalid field, safe to return to the caller that sent the payload."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Consistent error body for rejected requests."""

    error: str
    detail: str
    field_errors: list[FieldError] | None = None


class CaptureResponse(BaseModel):
    """Result of accepting a webhook.

    `duplicate` is true when this event id was already stored. The HTTP status
    stays successful either way so a provider retry is not treated as a failure.
    """

    model_config = ConfigDict(extra="forbid")

    accepted: bool
    duplicate: bool
    pipeline_stage: Literal["captured"] = "captured"
    lead: NormalizedLead


class LeadListResponse(BaseModel):
    """Leads currently held by the capture store, newest first."""

    count: int = Field(ge=0)
    leads: list[NormalizedLead]


class WebhookEventListResponse(BaseModel):
    """Accepted webhook deliveries, newest first."""

    count: int = Field(ge=0)
    events: list[WebhookEventRecord]


class HealthResponse(BaseModel):
    """Liveness payload. It reports whether a key is configured, never the key."""

    status: Literal["ok"]
    app: str
    version: str
    mock_llm: bool
    openai_configured: bool
    storage: Literal["memory", "sqlite"]


class QualificationRunResponse(BaseModel):
    """Result of qualifying one captured lead.

    `cached` is true when this call did not run the model again.
    `used_fallback` is true when a live model failed and the mock extractor was used.
    """

    model_config = ConfigDict(extra="forbid")

    lead: NormalizedLead
    qualification: QualificationFacts
    score: ScoreResult
    usage: ModelUsage
    used_fallback: bool
    cached: bool
