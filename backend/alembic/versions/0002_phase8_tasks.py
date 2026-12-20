"""Phase 8: task management schema.

Revision ID: 0002_phase8_tasks
Revises: 0001_baseline
Create Date: 2026-12-19

Changes to ``tasks``:
  * adds ``position``, ``start_date`` and ``completed_at``
  * renames ``deadline`` -> ``due_date`` (a real rename: existing values are preserved)
  * adds CHECK constraints for priority, estimated minutes, status, position and date order
  * adds indexes for milestone-scoped and unassigned (milestone_id IS NULL) ordering
Changes to ``task_dependencies``:
  * adds an index on ``successor_task_id``

This revision is written by hand because ``alembic revision --autogenerate`` would turn the
rename into DROP COLUMN + ADD COLUMN (destroying data), would add ``position`` as NOT NULL
without a default (failing on any non-empty table), and cannot see CHECK constraints at all.

Fail-safe behaviour
-------------------
Before changing anything, the upgrade inspects the existing ``tasks`` rows. If any row would
violate a new CHECK constraint, the migration aborts with a report of the offending rows. It
runs no DDL, rewrites no values, and leaves ``alembic_version`` untouched. Fix the rows
yourself, then re-run ``alembic upgrade head``.

The only value this migration invents is ``position = 0`` for existing rows, because
``position`` is a brand-new NOT NULL column; no pre-existing value is modified.

Downgrade drops the new columns, so ``position``, ``start_date`` and ``completed_at`` data is
lost; ``due_date`` is renamed back to ``deadline`` with its values intact.

Targets PostgreSQL and requires a live connection (it cannot run with ``--sql``).
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "0002_phase8_tasks"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Frozen copy of app.models.task.TASK_STATUSES: migrations must not import application code.
_STATUS_LIST = "'not_started', 'in_progress', 'completed', 'cancelled'"

# (description, column, condition that every VALID row satisfies)
# Only these three CHECKs can be violated by existing data. ``position`` and ``start_date`` are
# created by this migration (every existing row gets 0 / NULL), so ck_tasks_position_non_negative
# and ck_tasks_date_order cannot fail and need no preflight.
_PREFLIGHT_CHECKS = (
    ("priority must be between 1 and 5", "priority", "priority BETWEEN 1 AND 5"),
    ("estimated_minutes must be greater than 0", "estimated_minutes", "estimated_minutes > 0"),
    (f"status must be one of {_STATUS_LIST}", "status", f"status IN ({_STATUS_LIST})"),
)


def _require_online_postgresql() -> None:
    if context.is_offline_mode():
        raise RuntimeError(
            "0002_phase8_tasks inspects existing task rows before changing the schema, so it "
            "cannot run in offline (--sql) mode. Run it against a live PostgreSQL database."
        )
    dialect = op.get_bind().dialect.name
    if dialect != "postgresql":
        raise RuntimeError(f"Planova migrations target PostgreSQL; refusing to run on '{dialect}'.")


def _preflight_existing_rows() -> None:
    """Abort, changing nothing, if existing rows would violate the new CHECK constraints."""
    bind = op.get_bind()
    problems: list[str] = []
    legacy_pending = False

    for description, column, valid_condition in _PREFLIGHT_CHECKS:
        offending = bind.execute(
            sa.text(
                f"SELECT {column} AS value, count(*) AS rows FROM tasks "
                f"WHERE NOT ({valid_condition}) GROUP BY {column} ORDER BY rows DESC, value LIMIT 10"
            )
        ).all()
        if not offending:
            continue
        total = bind.execute(sa.text(f"SELECT count(*) FROM tasks WHERE NOT ({valid_condition})")).scalar_one()
        values = ", ".join(f"{row.value!r} (x{row.rows})" for row in offending)
        sample_ids = bind.execute(
            sa.text(f"SELECT id FROM tasks WHERE NOT ({valid_condition}) ORDER BY id LIMIT 5")
        ).scalars().all()
        problems.append(
            f"  - {total} row(s) violate: {description}\n"
            f"      offending values: {values}\n"
            f"      example task ids: {', '.join(str(i) for i in sample_ids)}"
        )
        legacy_pending = legacy_pending or (column == "status" and any(r.value == "pending" for r in offending))

    if not problems:
        return

    hint = ""
    if legacy_pending:
        hint = (
            "\nThe old model defaulted status to 'pending'. If those rows should become "
            "not-yet-started tasks, run this yourself after reviewing them:\n"
            "  UPDATE tasks SET status = 'not_started' WHERE status = 'pending';\n"
        )
    raise RuntimeError(
        "Phase 8 migration aborted: existing rows in \"tasks\" would violate the new CHECK "
        "constraints.\nNo changes were made (no DDL was run and alembic_version is unchanged).\n"
        + "\n".join(problems)
        + "\n\nPlanova never rewrites existing data silently. Review and correct these rows, "
        "then re-run `alembic upgrade head`."
        + hint
    )


def upgrade() -> None:
    _require_online_postgresql()
    # Block concurrent writers (readers are unaffected) until this transaction ends. Without it a
    # row inserted after the preflight but before ADD CONSTRAINT would still be refused by the
    # database and roll everything back safely, but with a raw constraint error instead of the
    # report below.
    op.execute("LOCK TABLE tasks IN SHARE ROW EXCLUSIVE MODE")
    _preflight_existing_rows()

    # --- new columns -------------------------------------------------------------------------
    # position is NOT NULL: a temporary server default gives existing rows an initial 0, then is
    # removed so the schema matches the model (which supplies the default in Python).
    op.add_column("tasks", sa.Column("position", sa.Integer(), nullable=False, server_default="0"))
    op.alter_column("tasks", "position", server_default=None)
    op.add_column("tasks", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("tasks", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))

    # --- rename (values preserved) -----------------------------------------------------------
    op.alter_column("tasks", "deadline", new_column_name="due_date")

    # --- CHECK constraints (rows were verified above) ----------------------------------------
    op.create_check_constraint("ck_tasks_priority_range", "tasks", "priority BETWEEN 1 AND 5")
    op.create_check_constraint("ck_tasks_estimated_minutes_positive", "tasks", "estimated_minutes > 0")
    op.create_check_constraint("ck_tasks_status_valid", "tasks", f"status IN ({_STATUS_LIST})")
    op.create_check_constraint("ck_tasks_position_non_negative", "tasks", "position >= 0")
    op.create_check_constraint(
        "ck_tasks_date_order",
        "tasks",
        "start_date IS NULL OR due_date IS NULL OR start_date <= due_date",
    )

    # --- indexes -----------------------------------------------------------------------------
    op.create_index("ix_tasks_milestone_position", "tasks", ["milestone_id", "position"])
    op.create_index("ix_tasks_goal_milestone_position", "tasks", ["goal_id", "milestone_id", "position"])
    op.create_index("ix_task_dependencies_successor", "task_dependencies", ["successor_task_id"])


def downgrade() -> None:
    op.drop_index("ix_task_dependencies_successor", table_name="task_dependencies")
    op.drop_index("ix_tasks_goal_milestone_position", table_name="tasks")
    op.drop_index("ix_tasks_milestone_position", table_name="tasks")

    op.drop_constraint("ck_tasks_date_order", "tasks", type_="check")
    op.drop_constraint("ck_tasks_position_non_negative", "tasks", type_="check")
    op.drop_constraint("ck_tasks_status_valid", "tasks", type_="check")
    op.drop_constraint("ck_tasks_estimated_minutes_positive", "tasks", type_="check")
    op.drop_constraint("ck_tasks_priority_range", "tasks", type_="check")

    op.alter_column("tasks", "due_date", new_column_name="deadline")

    op.drop_column("tasks", "completed_at")
    op.drop_column("tasks", "start_date")
    op.drop_column("tasks", "position")
