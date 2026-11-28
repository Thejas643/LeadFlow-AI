"""Mask personal data before it reaches logs.

The database stores the real values for the CRM. Log lines only need enough
context to trace a request, so emails, phones, and names are reduced here.
"""

import re

_EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
_PHONE_PATTERN = re.compile(r"(?:\+?\d[\d\s().-]{8,}\d)")


def mask_email(email: str | None) -> str:
    """Return a log-safe email such as `p***@example.com`."""
    if not email or "@" not in email:
        return "[none]"
    local, domain = email.split("@", 1)
    initial = local[0] if local else "*"
    return f"{initial}***@{domain}"


def mask_phone(phone: str | None) -> str:
    """Return a log-safe phone that keeps only the last four digits."""
    if not phone:
        return "[none]"
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "[phone]"
    return f"+** ******{digits[-4:]}"


def mask_name(name: str | None) -> str:
    """Return a log-safe name that keeps only the first character."""
    if not name:
        return "[none]"
    return f"{name[0]}***"


def redact_free_text(text: str, limit: int = 80) -> str:
    """Hide contact details inside free text and shorten the result for a log preview."""
    redacted = _EMAIL_PATTERN.sub("[email]", text)
    redacted = _PHONE_PATTERN.sub("[phone]", redacted)
    compact = " ".join(redacted.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1] + "…"
