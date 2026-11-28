"""Errors raised by application services. HTTP mapping stays in the API layer."""


class LeadNotFoundError(Exception):
    """The requested lead id is not in the capture store."""

    def __init__(self, lead_id: str) -> None:
        self.lead_id = lead_id
        super().__init__(f"No lead exists with id {lead_id}.")


class InvalidStatusTransition(Exception):
    """A lead status change that the transition table does not allow."""

    def __init__(self, current: str, target: str) -> None:
        self.current = current
        self.target = target
        super().__init__(f"Cannot change lead status from {current} to {target}.")


class LLMUnavailable(Exception):
    """The model did not return a usable qualification after retries."""


class QualificationNotFoundError(Exception):
    """The lead exists, but qualification has not been stored."""

    def __init__(self, lead_id: str) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead {lead_id} has not been qualified.")


class ReviewNotFoundError(Exception):
    """No human-review case exists with this id."""

    def __init__(self, review_id: str) -> None:
        self.review_id = review_id
        super().__init__(f"No review case exists with id {review_id}.")
