"""Load a prompt version and run the selected qualification model."""

import logging
from pathlib import Path

from app.agents.mock_model import extract_mock
from app.agents.openai_model import OpenAIQualificationModel
from app.config import Settings
from app.schemas.leads import NormalizedLead
from app.schemas.qualification import ModelUsage, QualificationFacts

logger = logging.getLogger(__name__)
_PROMPTS = Path(__file__).resolve().parents[2] / "prompts"


class QualificationAgent:
    """Extract facts with either the mock rules or OpenAI structured output."""

    def __init__(self, settings: Settings, model: OpenAIQualificationModel | None = None) -> None:
        self._settings = settings
        self._model = model
        self._use_mock = model is None and (settings.mock_llm or not settings.openai_configured)

    def extract(self, lead: NormalizedLead) -> tuple[QualificationFacts, ModelUsage, bool]:
        """Return facts, usage, and whether the safe fallback was used.

        The boolean is true only when a live model was requested and failed.
        The mock path is a supported mode, not a failure.
        """
        if self._use_mock:
            facts = extract_mock(lead)
            usage = ModelUsage(
                model_name="mock-qualification",
                prompt_version=self._settings.prompt_version,
                cost_basis="unavailable",
            )
            return facts, usage, False

        assert self._model is not None
        try:
            facts, usage = self._model.extract(
                lead,
                system_prompt=load_prompt(self._settings.prompt_version),
                prompt_version=self._settings.prompt_version,
            )
        except Exception:
            logger.exception("qualification.fallback lead_id=%s", lead.lead_id)
            facts = extract_mock(lead)
            usage = ModelUsage(
                model_name="mock-qualification",
                prompt_version=self._settings.prompt_version,
                cost_basis="unavailable",
            )
            return facts, usage, True
        return facts, usage, False


def load_prompt(version: str) -> str:
    """Read `prompts/qualification_v1.txt` or `prompts/qualification_v2.txt`."""
    path = _PROMPTS / f"qualification_{version}.txt"
    if not path.is_file():
        raise FileNotFoundError(f"Prompt file is missing: {path.name}")
    return path.read_text(encoding="utf-8")


def build_agent(settings: Settings) -> QualificationAgent:
    """Select the mock model unless a live key is configured and mock mode is off."""
    if settings.mock_llm or not settings.openai_configured:
        return QualificationAgent(settings)
    model = OpenAIQualificationModel(
        api_key=settings.openai_api_key.get_secret_value(),
        model=settings.openai_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.max_retries,
    )
    return QualificationAgent(settings, model)
