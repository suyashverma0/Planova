"""PostgreSQL-only tests for migrations 0001_baseline and 0002_phase8_tasks.

They run only when TEST_DATABASE_URL points at a PostgreSQL database whose name contains
'test' (see tests/conftest.py); otherwise they are skipped.

Note: `alembic check` cannot see CHECK constraints, so the constraints are verified
behaviourally (invalid rows are rejected) rather than by drift detection alone.
"""

import re
import threading
import time
import uuid
from datetime import date

import pytest
from alembic import command
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.database.base import Base

CHECK_NAMES = {
    "ck_tasks_priority_range",
    "ck_tasks_estimated_minutes_positive",
    "ck_tasks_status_valid",
    "ck_tasks_position_non_negative",
    "ck_tasks_date_order",
}


@pytest.fixture()
def migrator(postgres_engine, postgres_url, use_database_url, alembic_config):
    """Alembic pointed at the emptied PostgreSQL test database."""
    use_database_url(postgres_url)
    return alembic_config


def _current_revision(engine) -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def _task_columns(engine) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns("tasks")}


def _task_check_names(engine) -> set[str]:
    return {constraint["name"] for constraint in inspect(engine).get_check_constraints("tasks")}


def _seed_goal(engine) -> uuid.UUID:
    user_id, goal_id = uuid.uuid4(), uuid.uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, email, password_hash, full_name, timezone, daily_max_minutes, is_active) "
                "VALUES (:id, :email, 'hash', 'Migration User', 'UTC', 240, true)"
            ),
            {"id": user_id, "email": f"{user_id}@planova.dev"},
        )
        connection.execute(
            text(
                "INSERT INTO goals (id, user_id, title, category, priority, status) "
                "VALUES (:id, :user_id, 'Goal', 'general', 'medium', 'not_started')"
            ),
            {"id": goal_id, "user_id": user_id},
        )
    return goal_id


def _insert_legacy_task(engine, goal_id: uuid.UUID, **overrides) -> uuid.UUID:
    """Insert a task using the PRE-Phase-8 shape (column `deadline`, no `position`)."""
    values = {
        "id": uuid.uuid4(),
        "goal_id": goal_id,
        "title": "Legacy task",
        "estimated_minutes": 45,
        "priority": 4,
        "deadline": date(2027, 3, 4),
        "status": "in_progress",
        "is_user_edited": False,
        **overrides,
    }
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO tasks (id, goal_id, title, estimated_minutes, priority, deadline, status, is_user_edited) "
                "VALUES (:id, :goal_id, :title, :estimated_minutes, :priority, :deadline, :status, :is_user_edited)"
            ),
            values,
        )
    return values["id"]


def _snapshot_legacy_tasks(engine) -> list[tuple]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT id, goal_id, title, estimated_minutes, priority, deadline, status, is_user_edited "
                "FROM tasks ORDER BY id"
            )
        )
        return [tuple(row) for row in rows]


# --- clean installs ------------------------------------------------------------------------


def test_upgrade_creates_phase8_schema_without_drift(migrator, postgres_engine) -> None:
    command.upgrade(migrator, "head")

    assert _current_revision(postgres_engine) == "0004_goal_idempotency_key"
    columns = _task_columns(postgres_engine)
    assert {"position", "start_date", "due_date", "completed_at"} <= columns
    assert "deadline" not in columns
    assert _task_check_names(postgres_engine) >= CHECK_NAMES

    inspector = inspect(postgres_engine)
    indexes = {index["name"]: index["column_names"] for index in inspector.get_indexes("tasks")}
    assert indexes["ix_tasks_milestone_position"] == ["milestone_id", "position"]
    assert indexes["ix_tasks_goal_milestone_position"] == ["goal_id", "milestone_id", "position"]
    dependency_indexes = {i["name"] for i in inspector.get_indexes("task_dependencies")}
    assert "ix_task_dependencies_successor" in dependency_indexes

    # Alembic raises if the migrated database differs from the models (tables/columns/indexes only)
    command.check(migrator)


def test_baseline_alone_matches_the_pre_phase8_shape(migrator, postgres_engine) -> None:
    command.upgrade(migrator, "0001_baseline")

    columns = _task_columns(postgres_engine)
    assert "deadline" in columns
    assert not {"position", "start_date", "due_date", "completed_at"} & columns
    assert not _task_check_names(postgres_engine) & CHECK_NAMES


@pytest.mark.parametrize(
    "overrides",
    [
        {"priority": 0},
        {"priority": 6},
        {"estimated_minutes": 0},
        {"estimated_minutes": -5},
        {"status": "pending"},
        {"status": "garbage"},
        {"position": -1},
        {"start_date": date(2027, 1, 2), "due_date": date(2027, 1, 1)},
    ],
)
def test_migrated_schema_enforces_every_check_constraint(migrator, postgres_engine, overrides) -> None:
    command.upgrade(migrator, "head")
    goal_id = _seed_goal(postgres_engine)
    row = {
        "id": uuid.uuid4(),
        "goal_id": goal_id,
        "title": "T",
        "estimated_minutes": 30,
        "priority": 3,
        "position": 0,
        "status": "not_started",
        "is_user_edited": False,
        "start_date": None,
        "due_date": None,
        **overrides,
    }
    insert = text(
        "INSERT INTO tasks (id, goal_id, title, estimated_minutes, priority, position, status, is_user_edited, "
        "start_date, due_date) VALUES (:id, :goal_id, :title, :estimated_minutes, :priority, :position, :status, "
        ":is_user_edited, :start_date, :due_date)"
    )

    with pytest.raises(IntegrityError):
        with postgres_engine.begin() as connection:
            connection.execute(insert, row)

    # ...while the same row with valid values (and no milestone: an unassigned task) is accepted
    valid = {**row, "priority": 3, "estimated_minutes": 30, "status": "not_started", "position": 0,
             "start_date": None, "due_date": None}
    with postgres_engine.begin() as connection:
        connection.execute(insert, valid)


def test_downgrade_to_base_removes_every_table(migrator, postgres_engine) -> None:
    command.upgrade(migrator, "head")
    command.downgrade(migrator, "base")

    assert inspect(postgres_engine).get_table_names() == ["alembic_version"]


def test_downgrade_to_baseline_restores_old_shape_and_keeps_deadline_values(migrator, postgres_engine) -> None:
    command.upgrade(migrator, "head")
    goal_id = _seed_goal(postgres_engine)
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO tasks (id, goal_id, title, estimated_minutes, priority, position, status, is_user_edited, "
                "due_date) VALUES (:id, :goal_id, 'T', 30, 3, 7, 'not_started', false, :due)"
            ),
            {"id": uuid.uuid4(), "goal_id": goal_id, "due": date(2027, 3, 4)},
        )

    command.downgrade(migrator, "0001_baseline")

    assert _current_revision(postgres_engine) == "0001_baseline"
    assert "deadline" in _task_columns(postgres_engine) and "due_date" not in _task_columns(postgres_engine)
    assert not _task_check_names(postgres_engine) & CHECK_NAMES
    with postgres_engine.connect() as connection:
        assert connection.execute(text("SELECT deadline FROM tasks")).scalar_one() == date(2027, 3, 4)

    command.upgrade(migrator, "head")  # the round trip works


# --- databases that already contain task rows ---------------------------------------------


def test_upgrade_preserves_existing_valid_rows(migrator, postgres_engine) -> None:
    command.upgrade(migrator, "0001_baseline")
    goal_id = _seed_goal(postgres_engine)
    _insert_legacy_task(postgres_engine, goal_id, title="One", deadline=date(2027, 3, 4), status="in_progress")
    _insert_legacy_task(postgres_engine, goal_id, title="Two", deadline=None, status="completed", priority=1)
    before = {row[2]: row for row in _snapshot_legacy_tasks(postgres_engine)}

    command.upgrade(migrator, "head")

    with postgres_engine.connect() as connection:
        rows = connection.execute(
            text("SELECT title, estimated_minutes, priority, due_date, status, position, start_date, completed_at "
                 "FROM tasks ORDER BY title")
        ).all()
    assert [row.title for row in rows] == ["One", "Two"]
    for row in rows:
        original = before[row.title]
        assert (row.estimated_minutes, row.priority, row.due_date, row.status) == (
            original[3], original[4], original[5], original[6]
        )
        assert row.position == 0  # the only invented value: initial position of a brand-new column
        assert row.start_date is None and row.completed_at is None  # nothing backfilled


def test_upgrade_aborts_and_changes_nothing_when_existing_rows_violate_the_new_constraints(
    migrator, postgres_engine
) -> None:
    command.upgrade(migrator, "0001_baseline")
    goal_id = _seed_goal(postgres_engine)
    _insert_legacy_task(postgres_engine, goal_id, title="fine")
    legacy_pending = _insert_legacy_task(postgres_engine, goal_id, title="legacy", status="pending")
    _insert_legacy_task(postgres_engine, goal_id, title="garbage", status="garbage")
    _insert_legacy_task(postgres_engine, goal_id, title="bad priority", priority=99)
    _insert_legacy_task(postgres_engine, goal_id, title="bad minutes", estimated_minutes=-5)
    before = _snapshot_legacy_tasks(postgres_engine)

    with pytest.raises(RuntimeError) as failure:
        command.upgrade(migrator, "head")

    message = str(failure.value)
    assert "aborted" in message and "No changes were made" in message
    assert "1 row(s) violate: priority must be between 1 and 5" in message
    assert "99" in message
    assert "1 row(s) violate: estimated_minutes must be greater than 0" in message
    assert "2 row(s) violate: status must be one of" in message
    assert "'pending' (x1)" in message and "'garbage' (x1)" in message
    assert str(legacy_pending) in message  # example ids are reported
    assert "UPDATE tasks SET status = 'not_started' WHERE status = 'pending'" in message  # suggested, never run

    # Nothing changed: same revision, same schema, byte-for-byte identical rows
    assert _current_revision(postgres_engine) == "0001_baseline"
    assert "deadline" in _task_columns(postgres_engine) and "position" not in _task_columns(postgres_engine)
    assert not _task_check_names(postgres_engine) & CHECK_NAMES
    assert _snapshot_legacy_tasks(postgres_engine) == before

    # After the owner fixes the data deliberately, the very same upgrade succeeds
    with postgres_engine.begin() as connection:
        connection.execute(text("UPDATE tasks SET status = 'not_started' WHERE status IN ('pending', 'garbage')"))
        connection.execute(text("UPDATE tasks SET priority = 5 WHERE priority = 99"))
        connection.execute(text("UPDATE tasks SET estimated_minutes = 5 WHERE estimated_minutes = -5"))
    command.upgrade(migrator, "0002_phase8_tasks")
    assert _current_revision(postgres_engine) == "0002_phase8_tasks"
    assert _task_check_names(postgres_engine) >= CHECK_NAMES


# --- the migrated schema must equal what the models create -----------------------------------


def _schema_snapshot(engine) -> dict:
    """Everything `alembic check` can see PLUS the CHECK constraints it cannot."""
    inspector = inspect(engine)
    snapshot = {}
    for table in sorted(inspector.get_table_names()):
        if table == "alembic_version":
            continue
        snapshot[table] = {
            "columns": {
                column["name"]: (str(column["type"]), column["nullable"], column["default"])
                for column in inspector.get_columns(table)
            },
            "primary_key": tuple(inspector.get_pk_constraint(table)["constrained_columns"]),
            "foreign_keys": sorted(
                (tuple(fk["constrained_columns"]), fk["referred_table"], tuple(fk["referred_columns"]),
                 (fk["options"] or {}).get("ondelete"))
                for fk in inspector.get_foreign_keys(table)
            ),
            "unique": sorted((u["name"], tuple(u["column_names"])) for u in inspector.get_unique_constraints(table)),
            "checks": sorted(
                (c["name"], re.sub(r"[\s()]+", "", c["sqltext"])) for c in inspector.get_check_constraints(table)
            ),
            "indexes": sorted((i["name"], tuple(i["column_names"]), bool(i["unique"])) for i in inspector.get_indexes(table)),
        }
    return snapshot


def test_migrated_schema_matches_the_schema_the_models_create(migrator, postgres_engine) -> None:
    """Guards model/migration drift. `alembic check` ignores CHECK constraints, so a CHECK edited in
    the model but not in a migration (or vice versa) would otherwise go unnoticed."""
    command.upgrade(migrator, "head")
    migrated = _schema_snapshot(postgres_engine)

    Base.metadata.drop_all(postgres_engine)
    with postgres_engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    Base.metadata.create_all(postgres_engine)
    from_models = _schema_snapshot(postgres_engine)

    assert migrated.keys() == from_models.keys()
    for table in migrated:
        assert migrated[table] == from_models[table], f"schema drift in table '{table}'"


# --- concurrency: the preflight must not miss rows that are still being written ---------------


def _wait_until(predicate, description: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for {description}")


def test_preflight_waits_for_in_flight_writers_instead_of_missing_their_rows(migrator, postgres_engine) -> None:
    command.upgrade(migrator, "0001_baseline")
    goal_id = _seed_goal(postgres_engine)

    # A writer holds an UNCOMMITTED invalid row while the migration starts.
    writer = postgres_engine.connect()
    writer_transaction = writer.begin()
    writer.execute(
        text(
            "INSERT INTO tasks (id, goal_id, title, estimated_minutes, priority, status, is_user_edited) "
            "VALUES (:id, :goal_id, 'late writer', 30, 3, 'pending', false)"
        ),
        {"id": uuid.uuid4(), "goal_id": goal_id},
    )

    outcome: dict[str, BaseException] = {}

    def migrate() -> None:
        try:
            command.upgrade(migrator, "head")
        except BaseException as error:  # noqa: BLE001 - reported to the test thread
            outcome["error"] = error

    def migration_is_blocked_on_the_table_lock() -> bool:
        with postgres_engine.connect() as connection:
            return bool(
                connection.execute(
                    text(
                        "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                        "AND wait_event_type = 'Lock' AND query LIKE 'LOCK TABLE tasks%'"
                    )
                ).scalar_one()
            )

    migration = threading.Thread(target=migrate)
    migration.start()
    try:
        _wait_until(migration_is_blocked_on_the_table_lock, "the migration to block on the tasks table lock")
    finally:
        writer_transaction.commit()
        writer.close()
        migration.join(timeout=30)

    assert not migration.is_alive()
    error = outcome.get("error")
    assert isinstance(error, RuntimeError), f"expected the friendly preflight report, got: {error!r}"
    assert "1 row(s) violate: status must be one of" in str(error)
    assert _current_revision(postgres_engine) == "0001_baseline"
    assert "position" not in _task_columns(postgres_engine)
