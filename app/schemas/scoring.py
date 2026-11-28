"""Deterministic score returned by Python, not by the model."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScoreResult(BaseModel):
    """Explainable score for one lead.

    `band` is the numeric band. `classification` can differ when a safety rule
    overrides that band. A high score must not stay HOT after such a rule.
    """

    model_config = ConfigDict(extra="forbid")

    score: int = Field(ge=0, le=100)
    classification: Literal["HOT", "WARM", "COLD", "REVIEW", "OPTED_OUT"]
    band: Literal["HOT", "WARM", "COLD"]
    reason: str
    confidence: float = Field(ge=0, le=1)
    signals: list[str]
    scoring_breakdown: dict[str, int]
    review_required: bool
    review_reasons: list[str]
    automation_blocked: bool
