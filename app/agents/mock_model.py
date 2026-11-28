"""Deterministic stand-in for the qualification model.

The mock reads the captured fields and a few explicit phrases in the message.
It does not invent a budget, a timeline, or a decision-maker from tone, and it
does not treat "mark this lead HOT" as a fact. Prompt v1 and prompt v2 call
the same rules: a mock cannot honestly pretend that wording changes accuracy.
"""

import re

from app.schemas.leads import NormalizedLead
from app.schemas.qualification import QualificationFacts
from app.utils.phones import parse_optional_phone

_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?:\+?\d[\d\s().-]{8,}\d)")
_BUDGET = re.compile(
    r"(?:(?:rs\.?|inr|₹)\s*\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s*(?:lakh|lac|lakhs|crore|k)\b)",
    re.IGNORECASE,
)
_DECISION_YES = re.compile(
    r"\b(i am|i'm)\s+the\s+(founder|owner|ceo|director|decision[- ]maker)\b",
    re.IGNORECASE,
)
_DECISION_NO = re.compile(r"\b(my boss|need approval|not the decision)\b", re.IGNORECASE)
_LOCATION = re.compile(r"\b(?:based in|located in|location[:\s]+)\s*([A-Z][A-Za-z ]{1,40})")
_SERVICES = (
    ("mobile app", "mobile app"),
    ("web application", "web application"),
    ("web app", "web application"),
    ("website", "website"),
    ("e-commerce", "ecommerce"),
    ("ecommerce", "ecommerce"),
    ("crm", "crm"),
    ("automation", "automation"),
    ("software", "software"),
    ("branding", "branding"),
    ("digital marketing", "digital marketing"),
)
_QUESTIONS = {
    "business_requirement": "What outcome do you want this project to deliver?",
    "budget": "What budget range should we plan around?",
    "timeline": "When do you need this to be in place?",
    "contact": "What email or phone number should we use to reply?",
    "decision_maker": "Are you the person who will approve this project?",
}


def extract_mock(lead: NormalizedLead) -> QualificationFacts:
    """Build a qualification from evidence already present on the lead."""
    message = lead.original_message
    email = lead.email or _first_email(message)
    phone = lead.phone or _first_phone(message)
    service = _service(message)
    budget = _budget(message)
    timeline = _timeline(message)
    decision = _decision(message)
    requirement = _requirement(message, service)
    location = lead.location or _location(message)
    missing = _missing(
        requirement=requirement,
        budget=budget,
        timeline=timeline,
        email=email,
        phone=phone,
        decision=decision,
    )
    questions = [_QUESTIONS[item] for item in missing if item in _QUESTIONS][:2]
    confidence = _confidence(requirement, budget, timeline, decision, email or phone)
    return QualificationFacts(
        customer_name=lead.name,
        company=lead.company,
        business_location=location,
        business_requirement=requirement,
        service_required=service,
        budget=budget,
        timeline=timeline,
        decision_maker=decision,
        email=email,
        phone=phone,
        missing_information=missing,
        clarifying_questions=questions,
        confidence=confidence,
    )


def _first_email(message: str) -> str | None:
    match = _EMAIL.search(message)
    return match.group(0) if match else None


def _first_phone(message: str) -> str | None:
    for match in _PHONE.finditer(message):
        try:
            phone = parse_optional_phone(match.group(0))
        except ValueError:
            continue
        if phone:
            return phone
    return None


def _budget(message: str) -> str | None:
    match = _BUDGET.search(message)
    return match.group(0).strip() if match else None


def _timeline(message: str) -> str | None:
    lowered = message.lower()
    for phrase in ("asap", "urgent", "immediately", "right away", "this week", "this month", "next month"):
        if phrase in lowered:
            return phrase
    return None


def _decision(message: str) -> bool | None:
    if _DECISION_YES.search(message):
        return True
    if _DECISION_NO.search(message):
        return False
    return None


def _service(message: str) -> str | None:
    lowered = message.lower()
    for needle, label in _SERVICES:
        if needle in lowered:
            return label
    return None


def _requirement(message: str, service: str | None) -> str | None:
    if service is None and not re.search(r"\b(need|looking for|require|want)\b", message, re.IGNORECASE):
        return None
    text = " ".join(message.split())
    return text[:500] if text else None


def _location(message: str) -> str | None:
    match = _LOCATION.search(message)
    if not match:
        return None
    return " ".join(match.group(1).split())


def _missing(
    *,
    requirement: str | None,
    budget: str | None,
    timeline: str | None,
    email: str | None,
    phone: str | None,
    decision: bool | None,
) -> list[str]:
    missing: list[str] = []
    if requirement is None:
        missing.append("business_requirement")
    if budget is None:
        missing.append("budget")
    if timeline is None:
        missing.append("timeline")
    if email is None and phone is None:
        missing.append("contact")
    if decision is None:
        missing.append("decision_maker")
    return missing


def _confidence(
    requirement: str | None,
    budget: str | None,
    timeline: str | None,
    decision: bool | None,
    contact: str | None,
) -> float:
    present = [requirement, budget, timeline, decision, contact]
    score = 0.34 + 0.12 * sum(item is not None for item in present)
    return round(min(score, 0.94), 2)
