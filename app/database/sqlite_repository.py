"""SQLite implementation of the capture store and the CRM records around it.

Webhook idempotency and contact matching follow the same rules as the
in-memory repository. The file survives a process restart.
"""

import json
from collections.abc import Callable
from datetime import datetime
from threading import Lock

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.database.session import ensure_follow_up_route_column
from app.models.crm import (
    ActivityRow,
    Base,
    FollowUpRow,
    LeadRow,
    ProcessingErrorRow,
    QualificationRow,
    ReviewCaseRow,
    ScoreRow,
    WebhookEventRow,
)
from app.schemas.events import WebhookEventRecord
from app.schemas.leads import LeadSource, LeadStatus, NormalizedLead
from app.schemas.qualification import (
    ActivityRecord,
    FollowUpMessage,
    LeadOutcome,
    ModelUsage,
    ProcessingErrorRecord,
    QualificationFacts,
    ReviewCase,
)
from app.schemas.scoring import ScoreResult
from app.services.exceptions import LeadNotFoundError, ReviewNotFoundError
from app.services.identity import choose_contact_match, email_key, fill_missing_contact
from app.services.status import assert_transition
from app.utils.ids import new_id
from app.utils.time import format_utc, utcnow

LeadFactory = Callable[[], NormalizedLead]


class SqliteLeadRepository:
    """CRM store backed by one SQLAlchemy engine."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._lock = Lock()
        Base.metadata.create_all(engine)
        ensure_follow_up_route_column(engine)

    def upsert_new(
        self,
        *,
        channel: str,
        event_id: str,
        payload: dict,
        source_timestamp: datetime | None,
        lead_factory: LeadFactory,
    ) -> tuple[NormalizedLead, bool]:
        """Insert a lead once, attach a repeat customer, or record a retry."""
        with self._lock, Session(self._engine) as session, session.begin():
            existing = session.scalar(
                select(WebhookEventRow).where(
                    WebhookEventRow.channel == channel,
                    WebhookEventRow.event_id == event_id,
                )
            )
            if existing is not None:
                existing.retry_count += 1
                lead = self._require_row(session, existing.lead_id)
                return self._to_lead(lead), True

            incoming = lead_factory()
            if incoming.source_event_id != event_id:
                raise ValueError("Normalized lead event id does not match the webhook event id.")
            email_owner = self._owner_by_email(session, incoming.email)
            phone_owner = self._owner_by_phone(session, incoming.phone)
            decision, matched_id = choose_contact_match(
                email=email_key(incoming.email),
                phone=incoming.phone,
                email_owner=email_owner,
                phone_owner=phone_owner,
            )
            if decision == "match" and matched_id is not None:
                row = self._require_row(session, matched_id)
                current = self._to_lead(row)
                merged, extra_phone = fill_missing_contact(current, incoming)
                self._write_contact(row, merged)
                self._insert_event(session, channel, event_id, merged.lead_id, source_timestamp, payload)
                detail = f"event_id={event_id} source={incoming.source.value} attached_to_existing_lead"
                if extra_phone:
                    detail += " extra_phone_not_copied"
                self._insert_activity(session, merged.lead_id, "contact_merged", detail)
                return merged, False

            self._insert_lead(session, incoming)
            session.flush()
            self._insert_event(session, channel, event_id, incoming.lead_id, source_timestamp, payload)
            if decision == "conflict":
                self._insert_activity(
                    session,
                    incoming.lead_id,
                    "identity_conflict",
                    f"event_id={event_id} email_and_phone_match_different_leads",
                )
            return incoming.model_copy(deep=True), False

    def list_leads(self) -> list[NormalizedLead]:
        """Return leads newest first."""
        with self._lock, Session(self._engine) as session:
            rows = session.scalars(select(LeadRow).order_by(LeadRow.created_at.desc(), LeadRow.lead_id.desc()))
            return [self._to_lead(row) for row in rows]

    def get_lead(self, lead_id: str) -> NormalizedLead | None:
        """Return one lead, or `None` when the id is unknown."""
        with self._lock, Session(self._engine) as session:
            row = session.get(LeadRow, lead_id)
            if row is None:
                return None
            return self._to_lead(row)

    def list_events(self) -> list[WebhookEventRecord]:
        """Return webhook deliveries newest first."""
        with self._lock, Session(self._engine) as session:
            rows = session.scalars(select(WebhookEventRow).order_by(WebhookEventRow.received_at.desc(), WebhookEventRow.id.desc()))
            return [self._to_event(row) for row in rows]

    def update_status(self, lead_id: str, status: LeadStatus) -> NormalizedLead:
        """Move a lead to `status` when the transition table allows it."""
        with self._lock, Session(self._engine) as session, session.begin():
            row = self._require_row(session, lead_id)
            current = LeadStatus(row.status)
            assert_transition(current, status)
            row.status = status.value
            row.updated_at = format_utc(utcnow())
            self._insert_activity(session, lead_id, "status_changed", f"{current.value}->{status.value}")
            return self._to_lead(row)

    def get_outcome(self, lead_id: str) -> LeadOutcome | None:
        """Return the saved qualification and score, if both rows exist."""
        with self._lock, Session(self._engine) as session:
            qualification = session.get(QualificationRow, lead_id)
            score = session.get(ScoreRow, lead_id)
            if qualification is None or score is None:
                return None
            return LeadOutcome(
                lead_id=lead_id,
                qualification=QualificationFacts.model_validate_json(qualification.payload),
                score=ScoreResult.model_validate_json(score.payload),
                usage=ModelUsage(
                    model_name=qualification.model_name,
                    prompt_version=qualification.prompt_version,  # type: ignore[arg-type]
                    input_tokens=qualification.input_tokens,
                    output_tokens=qualification.output_tokens,
                    estimated_cost_usd=qualification.estimated_cost_usd,
                    cost_basis=qualification.cost_basis,  # type: ignore[arg-type]
                    attempts=qualification.attempts,
                ),
                used_fallback=qualification.used_fallback,
                created_at=datetime.fromisoformat(qualification.created_at),
            )

    def save_outcome(self, outcome: LeadOutcome) -> None:
        """Replace the current qualification and score for this lead."""
        with self._lock, Session(self._engine) as session, session.begin():
            self._require_row(session, outcome.lead_id)
            created = format_utc(outcome.created_at)
            qualification = session.get(QualificationRow, outcome.lead_id)
            if qualification is None:
                qualification = QualificationRow(lead_id=outcome.lead_id, payload="{}")
                session.add(qualification)
            qualification.payload = outcome.qualification.model_dump_json()
            qualification.model_name = outcome.usage.model_name
            qualification.prompt_version = outcome.usage.prompt_version
            qualification.input_tokens = outcome.usage.input_tokens
            qualification.output_tokens = outcome.usage.output_tokens
            qualification.estimated_cost_usd = outcome.usage.estimated_cost_usd
            qualification.cost_basis = outcome.usage.cost_basis
            qualification.attempts = outcome.usage.attempts
            qualification.used_fallback = outcome.used_fallback
            qualification.created_at = created
            score = session.get(ScoreRow, outcome.lead_id)
            if score is None:
                score = ScoreRow(lead_id=outcome.lead_id, score=0, classification="COLD", payload="{}", created_at=created)
                session.add(score)
            score.score = outcome.score.score
            score.classification = outcome.score.classification
            score.payload = outcome.score.model_dump_json()
            score.created_at = created
            self._insert_activity(
                session,
                outcome.lead_id,
                "qualified",
                f"classification={outcome.score.classification} score={outcome.score.score}",
            )

    def add_review_case(self, case: ReviewCase) -> None:
        """Append a human-review record."""
        with self._lock, Session(self._engine) as session, session.begin():
            self._require_row(session, case.lead_id)
            session.add(
                ReviewCaseRow(
                    review_id=case.review_id,
                    lead_id=case.lead_id,
                    reason=case.reason,
                    status=case.status,
                    assigned_owner=case.assigned_owner,
                    created_at=format_utc(case.created_at),
                )
            )

    def add_processing_error(self, error: ProcessingErrorRecord) -> None:
        """Append an error-queue record."""
        with self._lock, Session(self._engine) as session, session.begin():
            session.add(
                ProcessingErrorRow(
                    error_id=error.error_id,
                    lead_id=error.lead_id,
                    operation=error.operation,
                    message=error.message,
                    created_at=format_utc(error.created_at),
                )
            )

    def list_activities(self, lead_id: str) -> list[ActivityRecord]:
        """Return activities for one lead, oldest first."""
        with self._lock, Session(self._engine) as session:
            rows = session.scalars(
                select(ActivityRow).where(ActivityRow.lead_id == lead_id).order_by(ActivityRow.created_at.asc())
            )
            return [
                ActivityRecord(
                    activity_id=row.activity_id,
                    lead_id=row.lead_id,
                    kind=row.kind,
                    detail=row.detail,
                    created_at=datetime.fromisoformat(row.created_at),
                )
                for row in rows
            ]

    def add_follow_up(self, message: FollowUpMessage) -> None:
        """Store one simulated outbound message."""
        with self._lock, Session(self._engine) as session, session.begin():
            self._require_row(session, message.lead_id)
            session.add(
                FollowUpRow(
                    follow_up_id=message.follow_up_id,
                    lead_id=message.lead_id,
                    route=message.route,
                    body=message.body,
                    status=message.status,
                    created_at=format_utc(message.created_at),
                )
            )
            self._insert_activity(
                session,
                message.lead_id,
                "follow_up_sent",
                f"route={message.route} follow_up_id={message.follow_up_id}",
            )

    def list_follow_ups(self, lead_id: str) -> list[FollowUpMessage]:
        """Return simulated messages for one lead, oldest first."""
        with self._lock, Session(self._engine) as session:
            rows = session.scalars(
                select(FollowUpRow).where(FollowUpRow.lead_id == lead_id).order_by(FollowUpRow.created_at.asc())
            )
            return [
                FollowUpMessage(
                    follow_up_id=row.follow_up_id,
                    lead_id=row.lead_id,
                    route=row.route,  # type: ignore[arg-type]
                    body=row.body,
                    status=row.status,  # type: ignore[arg-type]
                    created_at=datetime.fromisoformat(row.created_at),
                )
                for row in rows
            ]

    def list_review_cases(self, lead_id: str) -> list[ReviewCase]:
        """Return handover records for one lead, oldest first."""
        with self._lock, Session(self._engine) as session:
            rows = session.scalars(
                select(ReviewCaseRow).where(ReviewCaseRow.lead_id == lead_id).order_by(ReviewCaseRow.created_at.asc())
            )
            return [self._to_review(row) for row in rows]

    def get_review_case(self, review_id: str) -> ReviewCase:
        """Return one handover, or raise `ReviewNotFoundError`."""
        with self._lock, Session(self._engine) as session:
            row = session.get(ReviewCaseRow, review_id)
            if row is None:
                raise ReviewNotFoundError(review_id)
            return self._to_review(row)

    def update_review_case(
        self,
        review_id: str,
        *,
        status: str | None = None,
        assigned_owner: str | None = None,
    ) -> ReviewCase:
        """Change the owner or the review state of an existing handover."""
        with self._lock, Session(self._engine) as session, session.begin():
            row = session.get(ReviewCaseRow, review_id)
            if row is None:
                raise ReviewNotFoundError(review_id)
            if status is not None:
                row.status = status
            if assigned_owner is not None:
                row.assigned_owner = assigned_owner
            self._insert_activity(
                session,
                row.lead_id,
                "review_updated",
                f"review_id={review_id} status={row.status}",
            )
            return self._to_review(row)

    def _to_review(self, row: ReviewCaseRow) -> ReviewCase:
        return ReviewCase(
            review_id=row.review_id,
            lead_id=row.lead_id,
            reason=row.reason,
            status=row.status,  # type: ignore[arg-type]
            assigned_owner=row.assigned_owner,
            created_at=datetime.fromisoformat(row.created_at),
        )

    def _owner_by_email(self, session: Session, email: str | None) -> str | None:
        key = email_key(email)
        if key is None:
            return None
        for candidate in session.scalars(select(LeadRow).where(LeadRow.email.is_not(None))):
            if email_key(candidate.email) == key:
                return candidate.lead_id
        return None

    def _owner_by_phone(self, session: Session, phone: str | None) -> str | None:
        if not phone:
            return None
        found = session.scalar(select(LeadRow.lead_id).where(LeadRow.phone == phone))
        return found

    def _require_row(self, session: Session, lead_id: str) -> LeadRow:
        row = session.get(LeadRow, lead_id)
        if row is None:
            raise LeadNotFoundError(lead_id)
        return row

    def _insert_lead(self, session: Session, lead: NormalizedLead) -> None:
        stamp = format_utc(lead.created_at)
        session.add(
            LeadRow(
                lead_id=lead.lead_id,
                source=lead.source.value,
                source_event_id=lead.source_event_id,
                name=lead.name,
                email=email_key(lead.email),
                phone=lead.phone,
                company=lead.company,
                location=lead.location,
                original_message=lead.original_message,
                created_at=stamp,
                updated_at=stamp,
                status=lead.status.value,
                assigned_owner=None,
            )
        )

    def _write_contact(self, row: LeadRow, lead: NormalizedLead) -> None:
        row.name = lead.name
        row.email = email_key(lead.email)
        row.phone = lead.phone
        row.company = lead.company
        row.location = lead.location
        row.updated_at = format_utc(utcnow())

    def _insert_event(
        self,
        session: Session,
        channel: str,
        event_id: str,
        lead_id: str,
        source_timestamp: datetime | None,
        payload: dict,
    ) -> None:
        session.add(
            WebhookEventRow(
                channel=channel,
                event_id=event_id,
                lead_id=lead_id,
                received_at=format_utc(utcnow()),
                source_timestamp=format_utc(source_timestamp) if source_timestamp else None,
                retry_count=0,
                payload=json.dumps(payload),
            )
        )

    def _insert_activity(self, session: Session, lead_id: str, kind: str, detail: str) -> None:
        session.add(
            ActivityRow(
                activity_id=new_id("act"),
                lead_id=lead_id,
                kind=kind,
                detail=detail,
                created_at=format_utc(utcnow()),
            )
        )

    def _to_lead(self, row: LeadRow) -> NormalizedLead:
        return NormalizedLead(
            lead_id=row.lead_id,
            source=LeadSource(row.source),
            source_event_id=row.source_event_id,
            name=row.name,
            email=row.email,
            phone=row.phone,
            company=row.company,
            location=row.location,
            original_message=row.original_message,
            created_at=datetime.fromisoformat(row.created_at),
            status=LeadStatus(row.status),
        )

    def _to_event(self, row: WebhookEventRow) -> WebhookEventRecord:
        return WebhookEventRecord(
            channel=row.channel,  # type: ignore[arg-type]
            event_id=row.event_id,
            lead_id=row.lead_id,
            received_at=datetime.fromisoformat(row.received_at),
            source_timestamp=datetime.fromisoformat(row.source_timestamp) if row.source_timestamp else None,
            retry_count=row.retry_count,
            payload=json.loads(row.payload),
        )
