"""Qualify one captured lead and persist the score.

Capture stays a separate step. This workflow does not send a follow-up.
"""

import logging

from app.agents.qualification import build_agent
from app.config import Settings
from app.guardrails.inspection import inspect_message
from app.schemas.leads import LeadStatus, NormalizedLead
from app.schemas.qualification import LeadOutcome, ModelUsage, ProcessingErrorRecord, QualificationFacts, ReviewCase
from app.schemas.responses import QualificationRunResponse
from app.scoring.engine import score_lead
from app.services.exceptions import LeadNotFoundError, QualificationNotFoundError
from app.utils.ids import new_id
from app.utils.time import utcnow

logger = logging.getLogger(__name__)


class LeadWorkflow:
    """Run guardrails, extraction, scoring, and the legal status change."""

    def __init__(self, repository: object, settings: Settings, agent: object | None = None) -> None:
        self._repository = repository
        self._settings = settings
        self._agent = agent or build_agent(settings)

    def qualify(self, lead_id: str) -> QualificationRunResponse:
        """Qualify `lead_id` once. A second call returns the stored outcome."""
        lead = self._lead(lead_id)
        stored = self._repository.get_outcome(lead_id)
        if stored is not None:
            return self._response(self._lead(lead_id), stored, cached=True)

        finding = inspect_message(lead.original_message)
        if finding.opted_out:
            facts = QualificationFacts(confidence=0.0)
            usage = ModelUsage(model_name="rule-guardrail", prompt_version=self._settings.prompt_version)
            score = score_lead(
                facts,
                finding,
                review_confidence_below=self._settings.review_confidence_threshold,
            )
            lead = self._move(lead, LeadStatus.OPTED_OUT)
            outcome = self._persist(lead.lead_id, facts, score, usage, used_fallback=False)
            logger.info("lead.opted_out lead_id=%s", lead.lead_id)
            return self._response(lead, outcome, cached=False)

        if lead.status == LeadStatus.NEW:
            lead = self._move(lead, LeadStatus.QUALIFYING)
        elif lead.status != LeadStatus.QUALIFYING:
            stored = self._repository.get_outcome(lead_id)
            if stored is not None:
                return self._response(lead, stored, cached=True)
            raise QualificationNotFoundError(lead_id)

        facts, usage, used_fallback = self._agent.extract(lead)
        if used_fallback:
            self._repository.add_processing_error(
                ProcessingErrorRecord(
                    error_id=new_id("err"),
                    lead_id=lead.lead_id,
                    operation="qualify",
                    message="The qualification model failed. Facts were taken from the mock extractor.",
                    created_at=utcnow(),
                )
            )
        score = score_lead(
            facts,
            finding,
            review_confidence_below=self._settings.review_confidence_threshold,
        )
        if score.review_required:
            self._repository.add_review_case(
                ReviewCase(
                    review_id=new_id("rev"),
                    lead_id=lead.lead_id,
                    reason=" ".join(score.review_reasons) or "Human review required.",
                    created_at=utcnow(),
                )
            )
            target = LeadStatus.HANDED_OVER
        else:
            target = LeadStatus.SCORED
        lead = self._move(lead, target)
        outcome = self._persist(lead.lead_id, facts, score, usage, used_fallback)
        logger.info(
            "lead.qualified lead_id=%s classification=%s score=%s fallback=%s",
            lead.lead_id,
            score.classification,
            score.score,
            used_fallback,
        )
        return self._response(lead, outcome, cached=False)

    def saved(self, lead_id: str) -> QualificationRunResponse:
        """Return a qualification that was already stored."""
        lead = self._lead(lead_id)
        stored = self._repository.get_outcome(lead_id)
        if stored is None:
            raise QualificationNotFoundError(lead_id)
        return self._response(lead, stored, cached=True)

    def _lead(self, lead_id: str) -> NormalizedLead:
        lead = self._repository.get_lead(lead_id)
        if lead is None:
            raise LeadNotFoundError(lead_id)
        return lead

    def _move(self, lead: NormalizedLead, status: LeadStatus) -> NormalizedLead:
        if lead.status == status:
            return lead
        return self._repository.update_status(lead.lead_id, status)

    def _persist(self, lead_id, facts, score, usage, used_fallback: bool) -> LeadOutcome:
        outcome = LeadOutcome(
            lead_id=lead_id,
            qualification=facts,
            score=score,
            usage=usage,
            used_fallback=used_fallback,
            created_at=utcnow(),
        )
        self._repository.save_outcome(outcome)
        return outcome

    def _response(self, lead: NormalizedLead, outcome: LeadOutcome, *, cached: bool) -> QualificationRunResponse:
        return QualificationRunResponse(
            lead=lead,
            qualification=outcome.qualification,
            score=outcome.score,
            usage=outcome.usage,
            used_fallback=outcome.used_fallback,
            cached=cached,
        )
