import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProgressEventType(str, Enum):
    completed = "completed"
    skipped = "skipped"
    partial = "partial"


class ProgressCreateRequest(BaseModel):
    """Schema for logging a historical progress event for a task (and optional schedule session)."""

    task_id: uuid.UUID
    schedule_item_id: uuid.UUID | None = None
    event_type: ProgressEventType
    actual_minutes: int = Field(default=0, ge=0, le=1440)
    completion_percentage: int | None = Field(default=None, ge=0, le=100)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def strip_optional_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def apply_default_completion_percentage(self) -> "ProgressCreateRequest":
        if self.completion_percentage is None:
            if self.event_type == ProgressEventType.completed:
                self.completion_percentage = 100
            elif self.event_type == ProgressEventType.skipped:
                self.completion_percentage = 0
            else:
                self.completion_percentage = 50
        return self


class ProgressResponse(BaseModel):
    """Serialized historical ProgressRecord returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    task_id: uuid.UUID
    schedule_item_id: uuid.UUID | None
    event_type: ProgressEventType
    actual_minutes: int
    completion_percentage: int
    notes: str | None
    recorded_at: datetime
    task_status: str


class ProgressListResponse(BaseModel):
    """List wrapper for historical progress records."""

    items: list[ProgressResponse]
    total: int
