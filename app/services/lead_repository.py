"""Capture store.

The repository interface is the seam where SQLite will replace this in-memory
implementation. Routes and the webhook service depend on the methods below,
not on a dictionary.

Data in this implementation lives in the server process. A restart clears it.
That is an accepted limit of the capture milestone.
"""

from collections.abc import Callable
from copy import deepcopy
from datetime import datetime
from threading import Lock
from typing import Literal, Protocol

from app.schemas.events import WebhookEventRecord
from app.schemas.leads import LeadStatus, NormalizedLead
from app.schemas.qualification import ActivityRecord, FollowUpMessage, LeadOutcome, ProcessingErrorRecord, ReviewCase
from app.services.exceptions import LeadNotFoundError, ReviewNotFoundError
from app.services.identity import choose_contact_match, email_key, fill_missing_contact
from app.services.status import assert_transition
from app.utils.ids import new_id
from app.utils.time import utcnow

LeadFactory = Callable[[], NormalizedLead]
ChannelName = Literal["instagram", "website"]


class LeadRepository(Protocol):
    """Storage operations required by webhook capture."""

    def upsert_new(
        self,
        *,
        channel: ChannelName,
        event_id: str,
        payload: dict,
        source_timestamp: datetime | None,
        lead_factory: LeadFactory,
    ) -> tuple[NormalizedLead, bool]:
        """Insert a lead once, or return the original lead when the event was already stored."""

    def list_leads(self) -> list[NormalizedLead]:
        """Return leads newest first."""

    def get_lead(self, lead_id: str) -> NormalizedLead | None:
        """Return one lead, or `None` when the id is unknown."""

    def list_events(self) -> list[WebhookEventRecord]:
        """Return webhook deliveries newest first."""


class InMemoryLeadRepository:
    """Thread-safe process-local store with webhook idempotency.

    The check and the insert share one lock. A retry storm for the same event
    id therefore creates one lead. `lead_factory` runs only for the first
    delivery and must not call back into the repository.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._leads: dict[str, NormalizedLead] = {}
        self._lead_order: list[str] = []
        self._by_event: dict[tuple[str, str], str] = {}
        self._events: dict[tuple[str, str], WebhookEventRecord] = {}
        self._event_order: list[tuple[str, str]] = []
        self._by_email: dict[str, str] = {}
        self._by_phone: dict[str, str] = {}
        self._outcomes: dict[str, LeadOutcome] = {}
        self._activities: list[ActivityRecord] = []
        self._reviews: list[ReviewCase] = []
        self._follow_ups: list[FollowUpMessage] = []
        self._errors: list[ProcessingErrorRecord] = []

    def upsert_new(
        self,
        *,
        channel: ChannelName,
        event_id: str,
        payload: dict,
        source_timestamp: datetime | None,
        lead_factory: LeadFactory,
    ) -> tuple[NormalizedLead, bool]:
        key = (channel, event_id)
        with self._lock:
            existing_id = self._by_event.get(key)
            if existing_id is not None:
                self._events[key].retry_count += 1
                return self._leads[existing_id].model_copy(deep=True), True

            lead = lead_factory()
            if lead.source_event_id != event_id:
                raise ValueError("Normalized lead event id does not match the webhook event id.")
            decision, matched_id = choose_contact_match(
                email=email_key(lead.email),
                phone=lead.phone,
                email_owner=self._by_email.get(email_key(lead.email) or ""),
                phone_owner=self._by_phone.get(lead.phone or ""),
            )
            if decision == "match" and matched_id is not None:
                merged, extra_phone = fill_missing_contact(self._leads[matched_id], lead)
                self._leads[matched_id] = merged
                self._remember_contact(merged)
                self._store_event(key, channel, event_id, merged.lead_id, source_timestamp, payload)
                detail = f"event_id={event_id} source={lead.source.value} attached_to_existing_lead"
                if extra_phone:
                    detail += " extra_phone_not_copied"
                self._activities.append(self._activity(merged.lead_id, "contact_merged", detail))
                return merged.model_copy(deep=True), False

            self._leads[lead.lead_id] = lead
            self._lead_order.append(lead.lead_id)
            self._by_event[key] = lead.lead_id
            self._remember_contact(lead)
            self._store_event(key, channel, event_id, lead.lead_id, source_timestamp, payload)
            if decision == "conflict":
                self._activities.append(
                    self._activity(
                        lead.lead_id,
                        "identity_conflict",
                        f"event_id={event_id} email_and_phone_match_different_leads",
                    )
                )
            return lead.model_copy(deep=True), False

    def list_leads(self) -> list[NormalizedLead]:
        with self._lock:
            return [self._leads[lead_id].model_copy(deep=True) for lead_id in reversed(self._lead_order)]

    def get_lead(self, lead_id: str) -> NormalizedLead | None:
        with self._lock:
            lead = self._leads.get(lead_id)
            if lead is None:
                return None
            return lead.model_copy(deep=True)

    def list_events(self) -> list[WebhookEventRecord]:
        with self._lock:
            return [self._events[key].model_copy(deep=True) for key in reversed(self._event_order)]

    def update_status(self, lead_id: str, status: LeadStatus) -> NormalizedLead:
        """Move a lead to `status` when the transition table allows it."""
        with self._lock:
            lead = self._require(lead_id)
            assert_transition(lead.status, status)
            updated = lead.model_copy(update={"status": status})
            self._leads[lead_id] = updated
            self._activities.append(self._activity(lead_id, "status_changed", f"{lead.status.value}->{status.value}"))
            return updated.model_copy(deep=True)

    def get_outcome(self, lead_id: str) -> LeadOutcome | None:
        """Return the saved qualification, or `None` when this lead has not been qualified."""
        with self._lock:
            outcome = self._outcomes.get(lead_id)
            if outcome is None:
                return None
            return outcome.model_copy(deep=True)

    def save_outcome(self, outcome: LeadOutcome) -> None:
        """Replace the current qualification for this lead. Webhook rows are left untouched."""
        with self._lock:
            self._require(outcome.lead_id)
            self._outcomes[outcome.lead_id] = outcome.model_copy(deep=True)
            self._activities.append(
                self._activity(
                    outcome.lead_id,
                    "qualified",
                    f"classification={outcome.score.classification} score={outcome.score.score}",
                )
            )

    def add_review_case(self, case: ReviewCase) -> None:
        """Append a human-review record."""
        with self._lock:
            self._require(case.lead_id)
            self._reviews.append(case.model_copy(deep=True))

    def add_processing_error(self, error: ProcessingErrorRecord) -> None:
        """Append an error-queue record."""
        with self._lock:
            self._errors.append(error.model_copy(deep=True))

    def list_activities(self, lead_id: str) -> list[ActivityRecord]:
        """Return activities for one lead, oldest first."""
        with self._lock:
            return [item.model_copy(deep=True) for item in self._activities if item.lead_id == lead_id]

    def _require(self, lead_id: str) -> NormalizedLead:
        lead = self._leads.get(lead_id)
        if lead is None:
            raise LeadNotFoundError(lead_id)
        return lead

    def _remember_contact(self, lead: NormalizedLead) -> None:
        email = email_key(lead.email)
        if email:
            self._by_email.setdefault(email, lead.lead_id)
        if lead.phone:
            self._by_phone.setdefault(lead.phone, lead.lead_id)

    def _store_event(
        self,
        key: tuple[str, str],
        channel: ChannelName,
        event_id: str,
        lead_id: str,
        source_timestamp: datetime | None,
        payload: dict,
    ) -> None:
        self._by_event[key] = lead_id
        self._events[key] = WebhookEventRecord(
            channel=channel,
            event_id=event_id,
            lead_id=lead_id,
            received_at=utcnow(),
            source_timestamp=source_timestamp,
            retry_count=0,
            payload=deepcopy(payload),
        )
        self._event_order.append(key)

    def _activity(self, lead_id: str, kind: str, detail: str) -> ActivityRecord:
        return ActivityRecord(
            activity_id=new_id("act"),
            lead_id=lead_id,
            kind=kind,
            detail=detail,
            created_at=utcnow(),
        )
