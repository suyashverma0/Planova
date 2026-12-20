import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


# Task lifecycle values. "Blocked" is intentionally NOT a stored status: it is derived from
# incomplete predecessor tasks. Keep in sync with migration 0002_phase8_tasks.
TASK_STATUSES = ("not_started", "in_progress", "completed", "cancelled")


class Task(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Actionable unit of work scheduled by the OR-Tools solver.

    A task always belongs to a goal and *optionally* to one of that goal's milestones.
    ``milestone_id IS NULL`` means "unassigned": the task lives directly under the goal.
    Deleting a milestone therefore unassigns its tasks (``ON DELETE SET NULL``) rather than
    deleting them.

    ``position`` orders tasks within their bucket, where a bucket is ``(goal_id, milestone_id)``
    and NULL is its own bucket, so unassigned tasks are ordered too. Like milestones, positions
    are not unique and nothing is shifted automatically.

    Rules the database cannot express and the service layer must enforce: ``milestone_id``
    must reference a milestone of the SAME goal as ``goal_id``.
    """

    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("priority BETWEEN 1 AND 5", name="ck_tasks_priority_range"),
        CheckConstraint("estimated_minutes > 0", name="ck_tasks_estimated_minutes_positive"),
        CheckConstraint(
            "status IN (" + ", ".join(f"'{value}'" for value in TASK_STATUSES) + ")",
            name="ck_tasks_status_valid",
        ),
        CheckConstraint("position >= 0", name="ck_tasks_position_non_negative"),
        CheckConstraint(
            "start_date IS NULL OR due_date IS NULL OR start_date <= due_date",
            name="ck_tasks_date_order",
        ),
        Index("ix_tasks_goal_status", "goal_id", "status"),
        # Milestone-scoped listing / max(position), and the FK lookup used by ON DELETE SET NULL
        Index("ix_tasks_milestone_position", "milestone_id", "position"),
        # Goal-wide listing and the unassigned bucket (milestone_id IS NULL), ordered by position
        Index("ix_tasks_goal_milestone_position", "goal_id", "milestone_id", "position"),
    )

    goal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("goals.id", ondelete="CASCADE"), nullable=False
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("milestones.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    completion_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=3, nullable=False)  # 1 (lowest) .. 5 (highest)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="not_started", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_user_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    goal = relationship("Goal", back_populates="tasks")
    milestone = relationship("Milestone", back_populates="tasks")
    schedule_items = relationship("ScheduleItem", back_populates="task", cascade="all, delete-orphan")
    progress_records = relationship("ProgressRecord", back_populates="task", cascade="all, delete-orphan")


class TaskDependency(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Directed edge (predecessor -> successor) representing task order constraints.

    Both tasks must belong to the same goal (service-layer rule; the database cannot express it).

    Concurrency contract for writers: the graph is only consistent if mutations are serialized
    per goal. Any operation that adds/removes an edge, or completes/reopens a task (which reads
    its edges), must first take ``SELECT ... FOR UPDATE`` on the parent ``goals`` row, perform its
    check and write in that same transaction, and commit once. Without the lock, two concurrent
    requests can each pass the cycle check and together commit a cycle.
    """

    __tablename__ = "task_dependencies"
    __table_args__ = (
        CheckConstraint("predecessor_task_id != successor_task_id", name="ck_no_self_dependency"),
        UniqueConstraint("predecessor_task_id", "successor_task_id", name="uq_task_dependency_pair"),
        # The unique constraint above serves predecessor lookups; this serves successor lookups.
        Index("ix_task_dependencies_successor", "successor_task_id"),
    )

    predecessor_task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    successor_task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(String(32), default="finish_to_start", nullable=False)
