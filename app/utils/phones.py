"""Phone normalization for Indian business enquiries.

The capture API stores one canonical form so later duplicate detection can
compare numbers. It does not guess a phone number out of a free-text message.
"""

import re

_ALLOWED_CHARACTERS = re.compile(r"^[0-9+\s().-]+$")
_INDIAN_MOBILE = re.compile(r"^[6-9]\d{9}$")


def normalize_phone(value: str) -> str:
    """Return a canonical phone string or raise `ValueError`.

    Accepted forms:
    - Indian mobile: `9845012345`, `09845012345`, `919845012345`
    - International: a number that already starts with `+` and has 10 to 15 digits

    The stored Indian form is E.164, for example `+919845012345`.
    """
    raw = value.strip()
    if not raw:
        raise ValueError("Phone number cannot be empty.")
    if not _ALLOWED_CHARACTERS.fullmatch(raw):
        raise ValueError(
            "Phone number may contain only digits, spaces, and the characters + ( ) . -"
        )
    if raw.count("+") > 1 or ("+" in raw[1:]):
        raise ValueError("The + character is only allowed at the start of the number.")

    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+"):
        if not 10 <= len(digits) <= 15:
            raise ValueError("International phone numbers must contain 10 to 15 digits.")
        return f"+{digits}"

    national = digits
    if national.startswith("0"):
        national = national[1:]
    elif national.startswith("91") and len(national) == 12:
        national = national[2:]

    if _INDIAN_MOBILE.fullmatch(national):
        return f"+91{national}"

    raise ValueError(
        "Enter a valid Indian mobile number or an international number starting with +."
    )


def parse_optional_phone(value: object) -> str | None:
    """Normalize a phone field. Blank values become missing rather than invalid."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Phone number must be a string.")
    stripped = value.strip()
    if not stripped:
        return None
    return normalize_phone(stripped)
