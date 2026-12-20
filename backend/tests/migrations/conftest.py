from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic.config import Config

from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture()
def alembic_config() -> Config:
    """Alembic config with an absolute script location, so tests do not depend on the cwd."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    # The ini file is parsed by now. Forget its path so env.py skips logging.config.fileConfig,
    # which would otherwise disable every existing logger for the rest of the pytest session.
    config.config_file_name = None
    return config


@pytest.fixture()
def use_database_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[str], None]]:
    """Point the app settings, and therefore Alembic's env.py, at a URL for one test."""

    def _use(url: str) -> None:
        monkeypatch.setenv("DATABASE_URL", url)
        get_settings.cache_clear()

    yield _use
    monkeypatch.undo()
    get_settings.cache_clear()
