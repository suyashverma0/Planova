import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Schedule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level schedule container for a user."""

    __tablename__ = "schedules"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), default="Primary Schedule", nullable=False)
    active_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    user = relationship("User", back_populates="schedules")
    versions = relationship("ScheduleVersion", back_populates="schedule", cascade="all, delete-orphan")
    items = relationship("ScheduleItem", back_populates="schedule", cascade="all, delete-orphan")


class ScheduleVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable snapshot metadata and explanation whenever a schedule is generated or adapted."""

    __tablename__ = "schedule_versions"

    schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("schedules.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_reason: Mapped[str] = mapped_column(String(64), nullable=False)
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    diff_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    schedule = relationship("Schedule", back_populates="versions")
    items = relationship("ScheduleItem", back_populates="version", cascade="all, delete-orphan")


class ScheduleItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Concrete time-slot assignment of a task within a specific schedule version."""

    __tablename__ = "schedule_items"
    __table_args__ = (
        CheckConstraint("start_datetime < end_datetime", name="ck_schedule_item_time_order"),
        Index("ix_schedule_items_version_start", "version_id", "start_datetime"),
    )

    schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("schedule_versions.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    start_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    schedule = relationship("Schedule", back_populates="items")
    version = relationship("ScheduleVersion", back_populates="items")
    task = relationship("Task", back_populates="schedule_items")
