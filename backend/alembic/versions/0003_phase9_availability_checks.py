"""Add weekday range check constraint to availabilities table.

Revision ID: 0003_phase9_availability_checks
Revises: 0002_phase8_tasks
Create Date: 2026-12-21
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0003_phase9_availability_checks"
down_revision: str | None = "0002_phase8_tasks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_availability_weekday_range",
        "availabilities",
        "day_of_week IS NULL OR (day_of_week >= 0 AND day_of_week <= 6)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_availability_weekday_range", "availabilities", type_="check")
