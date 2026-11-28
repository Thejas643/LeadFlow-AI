"""Qualification route. Capture stays on the webhook routes."""

from fastapi import APIRouter, Depends

from app.api.deps import get_workflow
from app.schemas.responses import ErrorResponse, QualificationRunResponse
from app.workflows.qualify import LeadWorkflow

router = APIRouter(prefix="/api/v1", tags=["qualification"])


@router.post(
    "/leads/{lead_id}/qualify",
    response_model=QualificationRunResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Qualify one captured lead",
)
def qualify_lead(lead_id: str, workflow: LeadWorkflow = Depends(get_workflow)) -> QualificationRunResponse:
    """Extract facts, score them in Python, and store the outcome.

    A repeated call returns the stored outcome and does not call the model again.
    Opt-out messages skip the model.
    """
    return workflow.qualify(lead_id)


@router.get(
    "/leads/{lead_id}/qualification",
    response_model=QualificationRunResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Read a stored qualification",
)
def read_qualification(lead_id: str, workflow: LeadWorkflow = Depends(get_workflow)) -> QualificationRunResponse:
    """Return the qualification and score already stored for this lead."""
    return workflow.saved(lead_id)
