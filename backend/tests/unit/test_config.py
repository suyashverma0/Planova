from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_EXAMPLE_PATH = Path(__file__).resolve().parents[3] / ".env.example"
DEFAULT_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


@pytest.fixture(autouse=True)
def _isolate_cors_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure a developer's shell or .env never leaks into these tests."""
    monkeypatch.delenv("CORS_ORIGINS", raising=False)


def test_cors_origins_defaults_when_unset() -> None:
    assert Settings(_env_file=None).CORS_ORIGINS == DEFAULT_ORIGINS


def test_cors_origins_parses_comma_separated_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    assert Settings(_env_file=None).CORS_ORIGINS == DEFAULT_ORIGINS


def test_cors_origins_trims_whitespace_and_ignores_empty_entries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", " http://a.dev , ,http://b.dev, ")
    assert Settings(_env_file=None).CORS_ORIGINS == ["http://a.dev", "http://b.dev"]


def test_cors_origins_single_origin_without_comma(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://app.planova.dev")
    assert Settings(_env_file=None).CORS_ORIGINS == ["https://app.planova.dev"]


def test_cors_origins_still_accepts_json_array_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    """Backward compatibility: JSON-array values worked before and must keep working."""
    monkeypatch.setenv("CORS_ORIGINS", '["http://a.dev", "http://b.dev"]')
    assert Settings(_env_file=None).CORS_ORIGINS == ["http://a.dev", "http://b.dev"]


def test_cors_origins_rejects_malformed_json_array(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", '["http://a.dev",')
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_cors_origins_accepts_list_passed_directly() -> None:
    settings = Settings(_env_file=None, CORS_ORIGINS=["http://x.dev"])
    assert settings.CORS_ORIGINS == ["http://x.dev"]


def test_env_example_file_loads_into_settings() -> None:
    """Regression: `cp .env.example .env` (README step 1) must produce a loadable Settings."""
    assert ENV_EXAMPLE_PATH.is_file(), f"Missing {ENV_EXAMPLE_PATH}"
    settings = Settings(_env_file=ENV_EXAMPLE_PATH)
    assert settings.CORS_ORIGINS == DEFAULT_ORIGINS
