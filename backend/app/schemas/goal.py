import uuid
from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator


class GoalStatus(str, Enum):
    not_started = "not_started"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class GoalPriority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class GoalCreateRequest(BaseModel):
    """Schema for creating a new goal."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str = Field(default="general", min_length=1, max_length=64)
    priority: GoalPriority = GoalPriority.medium
    status: GoalStatus = GoalStatus.not_started
    start_date: date | None = None
    target_deadline: date | None = None

    @field_validator("title", "category")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "GoalCreateRequest":
        if self.start_date and self.target_deadline and self.start_date > self.target_deadline:
            raise ValueError("target_deadline must be on or after start_date")
        return self


class GoalUpdateRequest(BaseModel):
    """Schema for partially updating an existing goal."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, min_length=1, max_length=64)
    priority: GoalPriority | None = None
    status: GoalStatus | None = None
    start_date: date | None = None
    target_deadline: date | None = None

    @field_validator("title", "category", "priority", "status", mode="before")
    @classmethod
    def reject_explicit_null(cls, value: object, info: ValidationInfo) -> object:
        """Omitting a field leaves it unchanged; sending null for a NOT NULL column is invalid."""
        if value is None:
            raise ValueError(f"{info.field_name} cannot be null")
        return value

    @field_validator("title", "category")
    @classmethod
    def strip_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "GoalUpdateRequest":
        if self.start_date and self.target_deadline and self.start_date > self.target_deadline:
            raise ValueError("target_deadline must be on or after start_date")
        return self


class GoalResponse(BaseModel):
    """Serialized Goal returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    description: str | None
    category: str
    priority: GoalPriority
    status: GoalStatus
    start_date: date | None
    target_deadline: date | None
    progress_percentage: int = 0
    created_at: datetime
    updated_at: datetime


class GoalListResponse(BaseModel):
    """List wrapper for goals."""

    items: list[GoalResponse]
    total: int
