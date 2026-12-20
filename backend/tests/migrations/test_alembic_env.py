"""Regression test for alembic/env.py (kept separate from the migration-content tests)."""

import io
import logging

from alembic import command


def test_env_handles_percent_encoded_database_urls(alembic_config, use_database_url) -> None:
    """A password such as 'p@ss%' is URL-encoded as 'p%40ss%25'; ConfigParser used to reject the '%'."""
    use_database_url("postgresql+psycopg://planova:p%40ss%25word@localhost:5432/planova")
    alembic_config.output_buffer = io.StringIO()

    command.upgrade(alembic_config, "base:0001_baseline", sql=True)

    sql = alembic_config.output_buffer.getvalue()
    assert "CREATE TABLE users" in sql and "CREATE TABLE tasks" in sql


def test_running_alembic_does_not_disable_application_loggers(alembic_config, use_database_url) -> None:
    """env.py calls logging.config.fileConfig, which disables all existing loggers by default."""
    use_database_url("postgresql+psycopg://planova:secret@localhost:5432/planova")
    logger = logging.getLogger("planova.tests.logger_probe")
    alembic_config.output_buffer = io.StringIO()

    command.upgrade(alembic_config, "base:0001_baseline", sql=True)

    assert logger.disabled is False
