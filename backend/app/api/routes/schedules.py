import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.schedule import (
    ScheduleAdaptRequest,
    ScheduleGenerateRequest,
    ScheduleItemResponse,
    ScheduleItemUpdateRequest,
    ScheduleResponse,
    ScheduleVersionListResponse,
)
from app.services.adaptive_planner import replanner
from app.services.scheduler import schedule_service

router = APIRouter(prefix="/schedules", tags=["Schedules"])


@router.post("/generate", response_model=ScheduleResponse)
def generate_schedule(
    payload: ScheduleGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScheduleResponse:
    """Run OR-Tools CP-SAT to generate and persist a new schedule version."""
    return schedule_service.generate_schedule(db, current_user, payload)


@router.get("/active", response_model=ScheduleResponse)
def get_active_schedule(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScheduleResponse:
    """Retrieve the authenticated user's active schedule and items."""
    return schedule_service.get_active_schedule(db, current_user)


@router.get("/versions", response_model=ScheduleVersionListResponse)
def list_schedule_versions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScheduleVersionListResponse:
    """List schedule version history and change explanations."""
    return replanner.list_schedule_versions(db, current_user.id)


@router.post("/adapt", response_model=ScheduleResponse)
def adapt_schedule(
    payload: ScheduleAdaptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScheduleResponse:
    """Detect missed sessions and adaptively replan remaining tasks while preserving completed/locked work."""
    return replanner.adapt_schedule(db, current_user, payload)


@router.patch("/items/{item_id}", response_model=ScheduleItemResponse)
def update_schedule_item(
    item_id: uuid.UUID,
    payload: ScheduleItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScheduleItemResponse:
    """Manually reschedule, lock/unlock, or update the status of a scheduled item."""
    return schedule_service.update_schedule_item(db, current_user.id, item_id, payload)
