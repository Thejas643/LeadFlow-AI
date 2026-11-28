"""Scoring weights. Change this object to retune the rubric without editing the engine."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScoreWeights:
    """Point budget for the five rubric rows. The rows must sum to 100."""

    requirement_clarity: int = 30
    budget_suitability: int = 25
    timeline_urgency: int = 20
    decision_authority: int = 15
    business_fit: int = 10
    hot_minimum: int = 70
    warm_minimum: int = 40

    def __post_init__(self) -> None:
        total = (
            self.requirement_clarity
            + self.budget_suitability
            + self.timeline_urgency
            + self.decision_authority
            + self.business_fit
        )
        if total != 100:
            raise ValueError(f"Scoring weights must sum to 100, got {total}.")
        if not 0 < self.warm_minimum < self.hot_minimum <= 100:
            raise ValueError("Score bands must satisfy 0 < warm minimum < hot minimum <= 100.")
