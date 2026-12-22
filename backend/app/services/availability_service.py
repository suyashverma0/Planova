import uuid
from datetime import date, time

from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, PlanovaException
from app.models.availability import Availability
from app.repositories.availability_repository import AvailabilityRepository
from app.schemas.availability import AvailabilityCreateRequest, AvailabilityUpdateRequest


def _validate_effective_slot(
    *,
    is_recurring: bool,
    day_of_week: int | None,
    specific_date: date | None,
    start_time: time,
    end_time: time,
) -> None:
    if start_time >= end_time:
        raise PlanovaException(
            "end_time must be after start_time",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="validation_error",
        )
    if is_recurring:
        if day_of_week is None:
            raise PlanovaException(
                "day_of_week (0-6) is required for recurring availability",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
        if specific_date is not None:
            raise PlanovaException(
                "specific_date must be omitted for recurring availability",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
    else:
        if specific_date is None:
            raise PlanovaException(
                "specific_date is required for non-recurring availability",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
        if day_of_week is not None:
            raise PlanovaException(
                "day_of_week must be omitted for non-recurring availability",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )


def _check_overlap(
    existing_slots: list[Availability],
    *,
    is_recurring: bool,
    is_blocked: bool,
    day_of_week: int | None,
    specific_date: date | None,
    start_time: time,
    end_time: time,
    exclude_id: uuid.UUID | None = None,
) -> None:
    """Prevent overlapping slots of the same recurrence & blocked type for the same user."""
    for slot in existing_slots:
        if exclude_id is not None and slot.id == exclude_id:
            continue
        if slot.is_recurring != is_recurring or slot.is_blocked != is_blocked:
            continue
        if is_recurring and slot.day_of_week != day_of_week:
            continue
        if not is_recurring and slot.specific_date != specific_date:
            continue

        if start_time < slot.end_time and slot.start_time < end_time:
            raise ConflictError("This time slot overlaps with an existing availability entry")


def create_availability(
    db: Session,
    user_id: uuid.UUID,
    payload: AvailabilityCreateRequest,
) -> Availability:
    """Create a validated, non-overlapping availability slot for the user."""
    repo = AvailabilityRepository(db)
    existing = repo.list_by_user(user_id)
    _check_overlap(
        existing,
        is_recurring=payload.is_recurring,
        is_blocked=payload.is_blocked,
        day_of_week=payload.day_of_week,
        specific_date=payload.specific_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )
    return repo.create(
        user_id=user_id,
        day_of_week=payload.day_of_week,
        specific_date=payload.specific_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        is_recurring=payload.is_recurring,
        is_blocked=payload.is_blocked,
        label=payload.label,
    )


def list_availabilities(db: Session, user_id: uuid.UUID) -> list[Availability]:
    """List all availability windows owned by the authenticated user."""
    return AvailabilityRepository(db).list_by_user(user_id)


def get_availability(
    db: Session,
    user_id: uuid.UUID,
    availability_id: uuid.UUID,
) -> Availability:
    """Fetch a single availability slot and enforce user ownership."""
    slot = AvailabilityRepository(db).get_by_id(availability_id)
    if slot is None:
        raise NotFoundError("Availability slot not found")
    if slot.user_id != user_id:
        raise ForbiddenError("You do not have permission to access this availability slot")
    return slot


def update_availability(
    db: Session,
    user_id: uuid.UUID,
    availability_id: uuid.UUID,
    payload: AvailabilityUpdateRequest,
) -> Availability:
    """Update an availability slot after validating configuration and overlaps."""
    slot = get_availability(db, user_id, availability_id)
    updates = payload.model_dump(exclude_unset=True)

    effective_recurring = updates["is_recurring"] if "is_recurring" in updates else slot.is_recurring
    effective_blocked = updates["is_blocked"] if "is_blocked" in updates else slot.is_blocked
    effective_day = updates["day_of_week"] if "day_of_week" in updates else slot.day_of_week
    effective_date = updates["specific_date"] if "specific_date" in updates else slot.specific_date
    effective_start = updates["start_time"] if "start_time" in updates else slot.start_time
    effective_end = updates["end_time"] if "end_time" in updates else slot.end_time

    _validate_effective_slot(
        is_recurring=effective_recurring,
        day_of_week=effective_day,
        specific_date=effective_date,
        start_time=effective_start,
        end_time=effective_end,
    )

    repo = AvailabilityRepository(db)
    existing = repo.list_by_user(user_id)
    _check_overlap(
        existing,
        is_recurring=effective_recurring,
        is_blocked=effective_blocked,
        day_of_week=effective_day,
        specific_date=effective_date,
        start_time=effective_start,
        end_time=effective_end,
        exclude_id=slot.id,
    )

    return repo.update(slot, updates)


def delete_availability(
    db: Session,
    user_id: uuid.UUID,
    availability_id: uuid.UUID,
) -> None:
    """Delete an availability slot owned by the authenticated user."""
    slot = get_availability(db, user_id, availability_id)
    AvailabilityRepository(db).delete(slot)
