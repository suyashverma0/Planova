"""Migration checks that need no database, so they also run in the default SQLite test run."""

import io

import pytest
from alembic import command
from alembic.script import ScriptDirectory


def test_history_is_linear_with_a_single_head(alembic_config) -> None:
    script = ScriptDirectory.from_config(alembic_config)

    assert script.get_heads() == ["0004_goal_idempotency_key"]
    assert [revision.revision for revision in script.walk_revisions()] == [
        "0004_goal_idempotency_key",
        "0003_phase9_availability_checks",
        "0002_phase8_tasks",
        "0001_baseline",
    ]
    assert script.get_revision("0001_baseline").down_revision is None


def test_phase8_migration_refuses_offline_sql_mode(alembic_config, use_database_url) -> None:
    """It must inspect live rows before changing the schema, so it cannot emit a SQL script."""
    use_database_url("postgresql+psycopg://planova:secret@localhost:5432/planova")
    alembic_config.output_buffer = io.StringIO()

    with pytest.raises(RuntimeError, match="offline"):
        command.upgrade(alembic_config, "0001_baseline:0002_phase8_tasks", sql=True)
