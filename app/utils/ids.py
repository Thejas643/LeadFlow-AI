"""Identifier generation."""

from uuid import uuid4


def new_id(prefix: str) -> str:
    """Return a random id with a recognizable prefix and no personal data."""
    return f"{prefix}_{uuid4().hex}"


def new_lead_id() -> str:
    """Return a random lead id.

    UUID4 avoids guessable sequences. The `lead_` prefix makes ids recognizable
    in logs and API responses without adding personal data.
    """
    return new_id("lead")
