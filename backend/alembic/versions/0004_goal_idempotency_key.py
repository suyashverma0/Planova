"""Add approval_idempotency_key and unique constraint to goals table.

Revision ID: 0004_goal_idempotency_key
Revises: 0003_phase9_availability_checks
Create Date: 2026-12-23
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_goal_idempotency_key"
down_revision: str | None = "0003_phase9_availability_checks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "goals",
        sa.Column("approval_idempotency_key", sa.String(length=128), nullable=True),
    )
    op.create_unique_constraint(
        "uq_goal_user_idempotency_key",
        "goals",
        ["user_id", "approval_idempotency_key"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_goal_user_idempotency_key", "goals", type_="unique")
    op.drop_column("goals", "approval_idempotency_key")
