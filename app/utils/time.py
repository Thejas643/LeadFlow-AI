"""UTC time helpers.

Customer payloads may include a source timestamp. LeadFlow stores that value
separately and always records `created_at` from the server clock in UTC.
"""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def format_utc(value: datetime) -> str:
    """Serialize a timestamp as ISO-8601 UTC with a numeric offset.

    Pydantic's default JSON encoder writes UTC as `Z`. The capture contract
    uses `+00:00`, which is the same instant and is what `datetime.isoformat`
    produces for `timezone.utc`.
    """
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def ensure_utc(value: datetime | None) -> datetime | None:
    """Require a timezone and convert the instant to UTC.

    Naive timestamps are rejected. A value like `2026-11-26T09:00:00` does not
    say whether it was meant as IST or UTC, so accepting it would corrupt the
    audit trail.
    """
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            "Timestamp must include a timezone, for example 2026-11-26T09:00:00Z."
        )
    return value.astimezone(timezone.utc)
