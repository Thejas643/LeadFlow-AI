"""Turn extracted facts into a score.

The model is not asked for the score. Each row below is a capped share of the
rubric, and a safety finding can replace the band after the points are added.
"""

from app.guardrails.inspection import GuardrailFinding
from app.schemas.qualification import QualificationFacts
from app.schemas.scoring import ScoreResult
from app.scoring.rubric import ScoreWeights

_URGENT = ("asap", "urgent", "immediately", "right away", "this week")
_LATER = ("this month", "next month", "next quarter", "few months", "this quarter")
_FIT = (
    "website",
    "web app",
    "web application",
    "mobile app",
    "crm",
    "automation",
    "software",
    "branding",
    "digital marketing",
    "ecommerce",
    "e-commerce",
)


def score_lead(
    facts: QualificationFacts,
    finding: GuardrailFinding,
    *,
    weights: ScoreWeights | None = None,
    review_confidence_below: float = 0.6,
) -> ScoreResult:
    """Score `facts` and apply opt-out, safety, and low-confidence overrides."""
    rubric = weights or ScoreWeights()
    clarity = _requirement_points(facts, rubric.requirement_clarity)
    budget = _budget_points(facts, rubric.budget_suitability)
    timeline = _timeline_points(facts, rubric.timeline_urgency)
    authority = _authority_points(facts, rubric.decision_authority)
    fit = _fit_points(facts, rubric.business_fit)
    breakdown = {
        "requirement_clarity": clarity,
        "budget_suitability": budget,
        "timeline_urgency": timeline,
        "decision_authority": authority,
        "business_fit": fit,
    }
    total = sum(breakdown.values())
    band = _band(total, rubric)
    signals = _signals(facts, breakdown, rubric)
    reasons = list(finding.reasons)
    if facts.confidence < review_confidence_below and not finding.opted_out:
        reasons.append(
            f"Extraction confidence {facts.confidence:.2f} is below {review_confidence_below:.2f}."
        )

    if finding.opted_out:
        classification = "OPTED_OUT"
        review_required = False
        blocked = True
    elif finding.sensitive or finding.injection or facts.confidence < review_confidence_below:
        classification = "REVIEW"
        review_required = True
        blocked = True
    else:
        classification = band
        review_required = False
        blocked = False

    return ScoreResult(
        score=total,
        classification=classification,
        band=band,
        reason=_reason(total, band, classification, signals, reasons),
        confidence=facts.confidence,
        signals=signals,
        scoring_breakdown=breakdown,
        review_required=review_required,
        review_reasons=reasons,
        automation_blocked=blocked,
    )


def _requirement_points(facts: QualificationFacts, maximum: int) -> int:
    text = facts.business_requirement or ""
    if len(text) >= 40 and facts.service_required:
        return maximum
    if text:
        return round(maximum * 0.6)
    return 0


def _budget_points(facts: QualificationFacts, maximum: int) -> int:
    text = (facts.budget or "").lower()
    if not text:
        return 0
    if any(token in text for token in ("lakh", "lac", "₹", "rs", "inr", "budget")) and any(
        character.isdigit() for character in text
    ):
        return maximum
    return round(maximum * 0.4)


def _timeline_points(facts: QualificationFacts, maximum: int) -> int:
    text = (facts.timeline or "").lower()
    if not text:
        return 0
    if any(token in text for token in _URGENT):
        return maximum
    if any(token in text for token in _LATER):
        return round(maximum * 0.5)
    return round(maximum * 0.5)


def _authority_points(facts: QualificationFacts, maximum: int) -> int:
    if facts.decision_maker is True:
        return maximum
    if facts.decision_maker is False:
        return round(maximum * 0.25)
    return 0


def _fit_points(facts: QualificationFacts, maximum: int) -> int:
    text = f"{facts.service_required or ''} {facts.business_requirement or ''}".lower()
    if any(token in text for token in _FIT):
        return maximum
    if facts.business_requirement:
        return round(maximum * 0.4)
    return 0


def _band(score: int, weights: ScoreWeights) -> str:
    if score >= weights.hot_minimum:
        return "HOT"
    if score >= weights.warm_minimum:
        return "WARM"
    return "COLD"


def _signals(facts: QualificationFacts, breakdown: dict[str, int], weights: ScoreWeights) -> list[str]:
    labels = {
        "requirement_clarity": ("Requirement", weights.requirement_clarity),
        "budget_suitability": ("Budget", weights.budget_suitability),
        "timeline_urgency": ("Timeline", weights.timeline_urgency),
        "decision_authority": ("Decision maker", weights.decision_authority),
        "business_fit": ("Service fit", weights.business_fit),
    }
    signals = []
    for key, points in breakdown.items():
        label, maximum = labels[key]
        if points <= 0:
            signals.append(f"{label} was not established (0/{maximum}).")
        elif points < maximum:
            signals.append(f"{label} is partial ({points}/{maximum}).")
        else:
            signals.append(f"{label} is established ({points}/{maximum}).")
    if facts.decision_maker is False:
        signals.append("The sender said they are not the decision maker.")
    return signals


def _reason(
    total: int,
    band: str,
    classification: str,
    signals: list[str],
    overrides: list[str],
) -> str:
    summary = f"Numeric score {total}/100 places the lead in {band} before safety rules."
    detail = " ".join(signals)
    if classification == band:
        return f"{summary} {detail}"
    override = " ".join(overrides)
    return (
        f"{summary} {detail} Classification is {classification} because a safety rule "
        f"overrides the numeric band. {override}"
    )
