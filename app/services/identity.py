"""Match two enquiries to one customer without using the message text as an instruction."""

from app.schemas.leads import NormalizedLead


def email_key(email: str | None) -> str | None:
    """Return the comparison form of an email. Blank values do not match anyone."""
    if email is None:
        return None
    key = email.strip().lower()
    return key or None


def choose_contact_match(
    *,
    email: str | None,
    phone: str | None,
    email_owner: str | None,
    phone_owner: str | None,
) -> tuple[str, str | None]:
    """Decide whether a new enquiry belongs to a lead that is already stored.

    Returns `("none", None)`, `("match", lead_id)`, or `("conflict", None)`.
    A conflict means the email and the phone point at different leads. Those
    enquiries stay separate instead of being glued together.
    """
    if email_owner and phone_owner and email_owner != phone_owner:
        return "conflict", None
    matched = email_owner or phone_owner
    if matched:
        return "match", matched
    return "none", None


def fill_missing_contact(existing: NormalizedLead, incoming: NormalizedLead) -> tuple[NormalizedLead, bool]:
    """Copy contact fields onto `existing` only where it is still null.

    A second enquiry must not overwrite a name, email, or phone that was already
    accepted. Returns whether an extra phone was ignored.
    """
    updates: dict[str, str] = {}
    for field in ("name", "email", "phone", "company", "location"):
        current = getattr(existing, field)
        new_value = getattr(incoming, field)
        if current is None and new_value:
            updates[field] = new_value
    extra_phone = bool(incoming.phone and existing.phone and incoming.phone != existing.phone)
    if not updates:
        return existing, extra_phone
    return existing.model_copy(update=updates), extra_phone
