"""Runtime configuration loaded from the environment.

Secrets stay in environment variables. Importing this module never reads or
prints the OpenAI key.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# This file lives at app/config.py. The env file is next to the project, not
# whatever directory the process was started from.
PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Process configuration.

    Defaults match `.env.example` so the capture API can boot with no key and
    without a real model call. Later stages read the same object instead of
    calling `os.environ` themselves.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LeadFlow AI"
    openai_api_key: SecretStr = Field(default=SecretStr(""), alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    mock_llm: bool = Field(default=True, alias="MOCK_LLM")
    max_retries: int = Field(default=2, ge=0, le=5, alias="MAX_RETRIES")
    llm_timeout_seconds: float = Field(default=30, gt=0, le=120, alias="LLM_TIMEOUT")
    storage_backend: Literal["memory", "sqlite"] = Field(default="memory", alias="LEADFLOW_STORAGE")
    database_url: str = Field(default="sqlite:///./data/leadflow.sqlite3", alias="DATABASE_URL")
    prompt_version: Literal["v1", "v2"] = Field(default="v2", alias="PROMPT_VERSION")
    review_confidence_threshold: float = Field(
        default=0.6,
        ge=0,
        le=1,
        alias="REVIEW_CONFIDENCE_THRESHOLD",
    )
    max_automated_messages: int = Field(default=2, ge=0, le=5, alias="MAX_AUTOMATED_MESSAGES")

    @property
    def openai_configured(self) -> bool:
        """Return whether a non-empty API key is present. The key itself is not exposed."""
        return bool(self.openai_api_key.get_secret_value().strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings object."""
    return Settings()
