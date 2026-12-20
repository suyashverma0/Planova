import uuid
from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator


class MilestoneStatus(str, Enum):
    not_started = "not_started"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class MilestoneCreateRequest(BaseModel):
    """Schema for creating a milestone under a goal."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=0)
    status: MilestoneStatus = MilestoneStatus.not_started
    start_date: date | None = None
    target_date: date | None = None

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
    def validate_date_range(self) -> "MilestoneCreateRequest":
        if self.start_date and self.target_date and self.start_date > self.target_date:
            raise ValueError("target_date must be on or after start_date")
        return self


class MilestoneUpdateRequest(BaseModel):
    """Schema for partially updating an existing milestone."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=0)
    status: MilestoneStatus | None = None
    start_date: date | None = None
    target_date: date | None = None

    @field_validator("title", "position", "status", mode="before")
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
    def validate_date_range(self) -> "MilestoneUpdateRequest":
        if self.start_date and self.target_date and self.start_date > self.target_date:
            raise ValueError("target_date must be on or after start_date")
        return self


class MilestoneResponse(BaseModel):
    """Serialized Milestone returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    goal_id: uuid.UUID
    title: str
    description: str | None
    position: int
    status: MilestoneStatus
    start_date: date | None
    target_date: date | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MilestoneListResponse(BaseModel):
    """Ordered list of milestones along with server-calculated goal progress."""

    items: list[MilestoneResponse]
    total: int
    active_count: int
    completed_count: int
    progress_percentage: int
