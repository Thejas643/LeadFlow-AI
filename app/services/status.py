"""Allowed lead status changes.

The model can recommend a next step. Only this table may change `status`.
"""

from app.schemas.leads import LeadStatus
from app.services.exceptions import InvalidStatusTransition

ALLOWED_TRANSITIONS: dict[LeadStatus, frozenset[LeadStatus]] = {
    LeadStatus.NEW: frozenset(
        {LeadStatus.QUALIFYING, LeadStatus.HANDED_OVER, LeadStatus.OPTED_OUT, LeadStatus.CLOSED}
    ),
    LeadStatus.QUALIFYING: frozenset(
        {LeadStatus.SCORED, LeadStatus.HANDED_OVER, LeadStatus.OPTED_OUT}
    ),
    LeadStatus.SCORED: frozenset(
        {
            LeadStatus.FOLLOW_UP_SENT,
            LeadStatus.HANDED_OVER,
            LeadStatus.CLOSED,
            LeadStatus.OPTED_OUT,
        }
    ),
    LeadStatus.FOLLOW_UP_SENT: frozenset(
        {LeadStatus.HANDED_OVER, LeadStatus.CLOSED, LeadStatus.OPTED_OUT}
    ),
    LeadStatus.HANDED_OVER: frozenset({LeadStatus.CLOSED, LeadStatus.OPTED_OUT}),
    LeadStatus.CLOSED: frozenset(),
    LeadStatus.OPTED_OUT: frozenset(),
}


def assert_transition(current: LeadStatus, target: LeadStatus) -> None:
    """Raise `InvalidStatusTransition` when `target` is not a legal next status."""
    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidStatusTransition(current.value, target.value)
