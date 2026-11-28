"""Reusable inbound field types.

These types enforce the boundary rules: trim text, treat blank contact fields
as missing, and normalize phones before a lead is stored.
"""

from typing import Annotated

from pydantic import BeforeValidator, EmailStr, Field

from app.utils.phones import parse_optional_phone
from app.utils.text import strip_optional, strip_required

OptionalText = Annotated[str | None, BeforeValidator(strip_optional)]
RequiredText = Annotated[str, BeforeValidator(strip_required)]
OptionalEmail = Annotated[EmailStr | None, BeforeValidator(strip_optional)]
OptionalPhone = Annotated[str | None, BeforeValidator(parse_optional_phone)]
EventId = Annotated[
    str,
    Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$",
        description="Caller-supplied idempotency key. A retry must reuse the same id.",
    ),
]
