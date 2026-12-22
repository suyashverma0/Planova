import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AvailabilityCreateRequest(BaseModel):
    """Schema for creating a recurring study window or one-off blocked/available slot."""

    day_of_week: int | None = Field(default=None, ge=0, le=6)
    specific_date: date | None = None
    start_time: time
    end_time: time
    is_recurring: bool = True
    is_blocked: bool = False
    label: str | None = Field(default=None, max_length=120)

    @field_validator("label")
    @classmethod
    def strip_optional_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_slot_configuration(self) -> "AvailabilityCreateRequest":
        if self.start_time >= self.end_time:
            raise ValueError("end_time must be after start_time")
        if self.is_recurring:
            if self.day_of_week is None:
                raise ValueError("day_of_week (0-6) is required for recurring availability")
            if self.specific_date is not None:
                raise ValueError("specific_date must be omitted for recurring availability")
        else:
            if self.specific_date is None:
                raise ValueError("specific_date is required for non-recurring availability")
            if self.day_of_week is not None:
                raise ValueError("day_of_week must be omitted for non-recurring availability")
        return self


class AvailabilityUpdateRequest(BaseModel):
    """Schema for partially updating an availability slot."""

    day_of_week: int | None = Field(default=None, ge=0, le=6)
    specific_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    is_recurring: bool | None = None
    is_blocked: bool | None = None
    label: str | None = Field(default=None, max_length=120)

    @field_validator("label")
    @classmethod
    def strip_optional_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class AvailabilityResponse(BaseModel):
    """Serialized Availability slot returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    day_of_week: int | None
    specific_date: date | None
    start_time: time
    end_time: time
    is_recurring: bool
    is_blocked: bool
    label: str | None
    created_at: datetime
    updated_at: datetime


class AvailabilityListResponse(BaseModel):
    """List wrapper for user availability slots."""

    items: list[AvailabilityResponse]
    total: int
