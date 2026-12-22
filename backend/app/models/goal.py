import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Goal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """High-level user goal parsed from natural language or entered manually."""

    __tablename__ = "goals"
    __table_args__ = (
        Index("ix_goals_user_status", "user_id", "status"),
        UniqueConstraint("user_id", "approval_idempotency_key", name="uq_goal_user_idempotency_key"),
        CheckConstraint(
            "start_date IS NULL OR target_deadline IS NULL OR start_date <= target_deadline",
            name="ck_goal_date_order",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    raw_input: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="not_started", nullable=False)
    parsed_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    approval_idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user = relationship("User", back_populates="goals")
    milestones = relationship(
        "Milestone",
        back_populates="goal",
        cascade="all, delete-orphan",
        order_by="Milestone.position",
    )
    tasks = relationship("Task", back_populates="goal", cascade="all, delete-orphan")

    @property
    def progress_percentage(self) -> int:
        """Calculate completion percentage from non-cancelled milestones."""
        active = [m for m in self.milestones if m.status != "cancelled"]
        if not active:
            return 0
        completed = sum(1 for m in active if m.status == "completed")
        return round((completed / len(active)) * 100)


class Milestone(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Ordered stage within a goal grouping related tasks."""

    __tablename__ = "milestones"
    __table_args__ = (
        Index("ix_milestones_goal_position", "goal_id", "position"),
        CheckConstraint("position >= 0", name="ck_milestone_position_non_negative"),
        CheckConstraint(
            "start_date IS NULL OR target_date IS NULL OR start_date <= target_date",
            name="ck_milestone_date_order",
        ),
    )

    goal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("goals.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="not_started", nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    goal = relationship("Goal", back_populates="milestones")
    tasks = relationship("Task", back_populates="milestone")
