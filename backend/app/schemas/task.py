import uuid
from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator


class TaskStatus(str, Enum):
    """Stored task statuses. "Blocked" is derived (see TaskResponse.is_blocked), never stored."""

    not_started = "not_started"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class TaskCreateRequest(BaseModel):
    """Schema for creating a task directly under a goal, optionally inside one of its milestones."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    milestone_id: uuid.UUID | None = None  # omitted / null => an unassigned task
    estimated_minutes: int = Field(default=60, ge=1, le=1440)
    priority: int = Field(default=3, ge=1, le=5)  # 1 (lowest) .. 5 (highest)
    position: int | None = Field(default=None, ge=0)
    status: TaskStatus = TaskStatus.not_started
    start_date: date | None = None
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def strip_required_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Title cannot be blank")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "TaskCreateRequest":
        if self.start_date and self.due_date and self.start_date > self.due_date:
            raise ValueError("due_date must be on or after start_date")
        return self


class TaskUpdateRequest(BaseModel):
    """Schema for partially updating a task.

    Omitted fields are left unchanged. ``description``, ``milestone_id``, ``start_date`` and
    ``due_date`` are nullable, so an explicit ``null`` clears them (``milestone_id: null``
    unassigns the task). The remaining fields are NOT NULL and reject an explicit ``null``.
    """

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    milestone_id: uuid.UUID | None = None
    estimated_minutes: int | None = Field(default=None, ge=1, le=1440)
    priority: int | None = Field(default=None, ge=1, le=5)
    position: int | None = Field(default=None, ge=0)
    status: TaskStatus | None = None
    start_date: date | None = None
    due_date: date | None = None

    @field_validator("title", "estimated_minutes", "priority", "position", "status", mode="before")
    @classmethod
    def reject_explicit_null(cls, value: object, info: ValidationInfo) -> object:
        """Omitting a field leaves it unchanged; sending null for a NOT NULL column is invalid."""
        if value is None:
            raise ValueError(f"{info.field_name} cannot be null")
        return value

    @field_validator("title")
    @classmethod
    def strip_optional_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Title cannot be blank")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "TaskUpdateRequest":
        if self.start_date and self.due_date and self.start_date > self.due_date:
            raise ValueError("due_date must be on or after start_date")
        return self


class TaskDependencyCreateRequest(BaseModel):
    """Declare that the task in the URL cannot be completed before ``predecessor_task_id``."""

    predecessor_task_id: uuid.UUID


class TaskResponse(BaseModel):
    """Serialized Task returned by the API, including its dependency context."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    goal_id: uuid.UUID
    milestone_id: uuid.UUID | None
    title: str
    description: str | None
    estimated_minutes: int
    priority: int
    position: int
    status: TaskStatus
    start_date: date | None
    due_date: date | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    predecessor_ids: list[uuid.UUID] = Field(default_factory=list)
    successor_ids: list[uuid.UUID] = Field(default_factory=list)
    # True while any predecessor is neither completed nor cancelled
    is_blocked: bool = False


class TaskProgress(BaseModel):
    """Progress of a group of tasks. Cancelled tasks are excluded from the percentage."""

    total_count: int  # every task in the group, including cancelled ones
    active_count: int  # tasks that are not cancelled
    completed_count: int
    progress_percentage: int


class MilestoneTaskProgress(TaskProgress):
    """Progress of one bucket of tasks; ``milestone_id`` null is the unassigned bucket."""

    milestone_id: uuid.UUID | None


class TaskListResponse(BaseModel):
    """Tasks of a goal. ``progress`` covers the WHOLE goal, independent of any filter."""

    items: list[TaskResponse]
    total: int
    progress: TaskProgress
    milestone_progress: list[MilestoneTaskProgress]
