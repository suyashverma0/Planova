from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.goal import GoalPriority, GoalResponse
from app.schemas.milestone import MilestoneResponse
from app.schemas.task import TaskResponse


class GoalParseRequest(BaseModel):
    """Natural-language goal prompt submitted by an authenticated user for AI parsing."""

    prompt: str = Field(min_length=10, max_length=2000)
    availability_hint: str | None = Field(default=None, max_length=500)
    preferred_start_date: date | None = None

    @field_validator("prompt")
    @classmethod
    def strip_prompt(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 10:
            raise ValueError("Prompt must be at least 10 characters long")
        return stripped

    @field_validator("availability_hint")
    @classmethod
    def strip_hint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class ParsedGoalDraft(BaseModel):
    """Editable AI-generated goal draft (not yet persisted)."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str = Field(default="general", min_length=1, max_length=64)
    priority: GoalPriority = GoalPriority.medium
    start_date: date | None = None
    target_deadline: date | None = None

    @field_validator("title", "category")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank")
        return stripped

    @model_validator(mode="after")
    def validate_dates(self) -> "ParsedGoalDraft":
        if self.start_date and self.target_deadline and self.start_date > self.target_deadline:
            raise ValueError("target_deadline must be on or after start_date")
        return self


class ParsedMilestoneDraft(BaseModel):
    """Editable AI-generated milestone draft (not yet persisted)."""

    client_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    position: int = Field(default=0, ge=0)
    start_date: date | None = None
    target_date: date | None = None

    @field_validator("client_id", "title")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank")
        return stripped

    @model_validator(mode="after")
    def validate_dates(self) -> "ParsedMilestoneDraft":
        if self.start_date and self.target_date and self.start_date > self.target_date:
            raise ValueError("target_date must be on or after start_date")
        return self


class ParsedTaskDraft(BaseModel):
    """Editable AI-generated task draft (not yet persisted)."""

    client_id: str = Field(min_length=1, max_length=64)
    milestone_client_id: str | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    estimated_minutes: int = Field(default=60, ge=1, le=1440)
    priority: int = Field(default=3, ge=1, le=5)
    position: int = Field(default=0, ge=0)
    start_date: date | None = None
    due_date: date | None = None
    depends_on_client_ids: list[str] = Field(default_factory=list)

    @field_validator("client_id", "title")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank")
        return stripped

    @model_validator(mode="after")
    def validate_dates(self) -> "ParsedTaskDraft":
        if self.start_date and self.due_date and self.start_date > self.due_date:
            raise ValueError("due_date must be on or after start_date")
        return self


class GoalParseResponse(BaseModel):
    """Structured preview returned by the AI goal parser prior to user approval."""

    status: Literal["ready", "needs_clarification"]
    missing_info: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    model: str
    goal: ParsedGoalDraft
    milestones: list[ParsedMilestoneDraft] = Field(default_factory=list)
    tasks: list[ParsedTaskDraft] = Field(default_factory=list)


class GoalApproveRequest(BaseModel):
    """User-reviewed and edited AI goal plan submitted for atomic persistence."""

    goal: ParsedGoalDraft
    milestones: list[ParsedMilestoneDraft] = Field(default_factory=list)
    tasks: list[ParsedTaskDraft] = Field(min_length=1)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("idempotency_key")
    @classmethod
    def strip_idempotency_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class GoalApproveResponse(BaseModel):
    """Persisted Goal, Milestones, and Tasks returned after atomic approval."""

    goal: GoalResponse
    milestones: list[MilestoneResponse]
    tasks: list[TaskResponse]
    dependency_count: int
    duplicate_prevented: bool = False
