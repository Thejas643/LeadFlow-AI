"""Text cleanup used at the inbound boundary."""


def strip_optional(value: object) -> object:
    """Trim text and treat a blank string as missing."""
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    return stripped or None


def strip_required(value: object) -> object:
    """Trim required text and reject a blank string."""
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if not stripped:
        raise ValueError("This field cannot be empty.")
    return stripped
