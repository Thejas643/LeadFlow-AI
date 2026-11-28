"""Phone canonicalization used before duplicate detection."""

import pytest

from app.utils.phones import normalize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("9845012345", "+919845012345"),
        ("98450 12345", "+919845012345"),
        ("09845012345", "+919845012345"),
        ("919845012345", "+919845012345"),
        ("+91 98450-12345", "+919845012345"),
        ("+1 (415) 555-2671", "+14155552671"),
    ],
)
def test_accepts_common_phone_formats(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["12345", "1234567890", "call me 9845012345", "98+45012345", "++919845012345"],
)
def test_rejects_ambiguous_or_invalid_phones(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_phone(raw)
