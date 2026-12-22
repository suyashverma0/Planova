import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator


class ScheduleItemStatus(str, Enum):
    scheduled = "scheduled"
    completed = "completed"
    skipped = "skipped"
    cancelled = "cancelled"


class ScheduleGenerateRequest(BaseModel):
    """Request parameters for running the OR-Tools CP-SAT schedule generator."""

    horizon_days: int = Field(default=14, ge=1, le=60)
    start_date: date | None = None
    goal_ids: list[uuid.UUID] | None = None
    require_all_tasks: bool = False


class ScheduleItemUpdateRequest(BaseModel):
    """Schema for manually rescheduling, locking, or updating a scheduled item."""

    start_datetime: datetime | None = None
    end_datetime: datetime | None = None
    is_locked: bool | None = None
    status: ScheduleItemStatus | None = None

    @field_validator("start_datetime", "end_datetime", "is_locked", "status", mode="before")
    @classmethod
    def reject_explicit_null(cls, value: object, info: ValidationInfo) -> object:
        if value is None:
            raise ValueError(f"{info.field_name} cannot be null")
        return value

    @model_validator(mode="after")
    def validate_times(self) -> "ScheduleItemUpdateRequest":
        if self.start_datetime and self.end_datetime and self.start_datetime >= self.end_datetime:
            raise ValueError("end_datetime must be after start_datetime")
        return self


class ScheduleItemResponse(BaseModel):
    """Serialized ScheduleItem enriched with task metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    schedule_id: uuid.UUID
    version_id: uuid.UUID
    task_id: uuid.UUID
    task_title: str
    task_priority: int
    task_status: str
    start_datetime: datetime
    end_datetime: datetime
    status: ScheduleItemStatus
    is_locked: bool


class ScheduleVersionResponse(BaseModel):
    """Immutable schedule version metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    schedule_id: uuid.UUID
    version_number: int
    trigger_reason: str
    change_summary: str | None
    diff_payload: dict[str, Any] | None
    created_at: datetime


class UnscheduledTaskDiagnostic(BaseModel):
    """Explanation for a task that could not be scheduled."""

    task_id: uuid.UUID
    title: str
    reason: str


class ScheduleAdaptRequest(BaseModel):
    """Request parameters for running adaptive schedule replanning."""

    horizon_days: int = Field(default=14, ge=1, le=60)
    start_date: date | None = None
    require_all_tasks: bool = False


class ScheduleVersionListResponse(BaseModel):
    """Version history for a user's schedule."""

    items: list[ScheduleVersionResponse]
    total: int
    active_version_id: uuid.UUID | None


class ScheduleResponse(BaseModel):
    """Active schedule payload returned by generate and active endpoints."""

    schedule_id: uuid.UUID | None
    title: str
    active_version: ScheduleVersionResponse | None
    items: list[ScheduleItemResponse]
    unscheduled: list[UnscheduledTaskDiagnostic] = Field(default_factory=list)
    solver_status: str = "active"
