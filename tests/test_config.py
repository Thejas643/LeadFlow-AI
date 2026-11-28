"""Settings must boot without a key and must not reveal a key."""

from pydantic import SecretStr

from app.config import Settings


def test_defaults_match_the_example_env(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("MOCK_LLM", "true")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("MAX_RETRIES", "2")
    monkeypatch.setenv("LLM_TIMEOUT", "30")
    settings = Settings(_env_file=None)
    assert settings.mock_llm is True
    assert settings.openai_model == "gpt-4o-mini"
    assert settings.max_retries == 2
    assert settings.llm_timeout_seconds == 30
    assert settings.openai_configured is False
    assert settings.storage_backend == "memory"
    assert settings.database_url == "sqlite:///./data/leadflow.sqlite3"


def test_sqlite_storage_is_read_from_an_env_file(tmp_path, monkeypatch) -> None:
    """`LEADFLOW_STORAGE` in the project env file must win over the memory default."""
    monkeypatch.delenv("LEADFLOW_STORAGE", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LEADFLOW_STORAGE=sqlite\nDATABASE_URL=sqlite:///./data/custom.sqlite3\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=env_file)
    assert settings.storage_backend == "sqlite"
    assert settings.database_url == "sqlite:///./data/custom.sqlite3"


def test_api_key_is_not_present_in_the_settings_text(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-should-not-leak")
    settings = Settings(_env_file=None)
    assert settings.openai_configured is True
    assert isinstance(settings.openai_api_key, SecretStr)
    assert "should-not-leak" not in repr(settings)
    assert "should-not-leak" not in str(settings)
