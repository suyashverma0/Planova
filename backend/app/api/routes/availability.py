import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.availability import (
    AvailabilityCreateRequest,
    AvailabilityListResponse,
    AvailabilityResponse,
    AvailabilityUpdateRequest,
)
from app.services import availability_service

router = APIRouter(prefix="/availability", tags=["Availability"])


@router.get("", response_model=AvailabilityListResponse)
def list_availabilities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AvailabilityListResponse:
    """List all availability windows and blocked commitments for the authenticated user."""
    slots = availability_service.list_availabilities(db, current_user.id)
    return AvailabilityListResponse(
        items=[AvailabilityResponse.model_validate(s) for s in slots],
        total=len(slots),
    )


@router.post("", response_model=AvailabilityResponse, status_code=status.HTTP_201_CREATED)
def create_availability(
    payload: AvailabilityCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AvailabilityResponse:
    """Create a recurring study window or one-off blocked/available slot."""
    slot = availability_service.create_availability(db, current_user.id, payload)
    return AvailabilityResponse.model_validate(slot)


@router.patch("/{availability_id}", response_model=AvailabilityResponse)
def update_availability(
    availability_id: uuid.UUID,
    payload: AvailabilityUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AvailabilityResponse:
    """Update an existing availability slot owned by the authenticated user."""
    slot = availability_service.update_availability(db, current_user.id, availability_id, payload)
    return AvailabilityResponse.model_validate(slot)


@router.delete("/{availability_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_availability(
    availability_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an availability slot owned by the authenticated user."""
    availability_service.delete_availability(db, current_user.id, availability_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
