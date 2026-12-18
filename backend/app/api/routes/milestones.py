import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.milestone import (
    MilestoneCreateRequest,
    MilestoneListResponse,
    MilestoneResponse,
    MilestoneUpdateRequest,
)
from app.services import milestone_service

router = APIRouter(tags=["Milestones"])


@router.post(
    "/goals/{goal_id}/milestones",
    response_model=MilestoneResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_milestone(
    goal_id: uuid.UUID,
    payload: MilestoneCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MilestoneResponse:
    """Create a milestone under a goal owned by the authenticated user."""
    milestone = milestone_service.create_milestone(db, current_user.id, goal_id, payload)
    return MilestoneResponse.model_validate(milestone)


@router.get("/goals/{goal_id}/milestones", response_model=MilestoneListResponse)
def list_milestones(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MilestoneListResponse:
    """List ordered milestones and progress summary for a goal."""
    milestones, active_count, completed_count, progress_percentage = (
        milestone_service.list_milestones(db, current_user.id, goal_id)
    )
    return MilestoneListResponse(
        items=[MilestoneResponse.model_validate(m) for m in milestones],
        total=len(milestones),
        active_count=active_count,
        completed_count=completed_count,
        progress_percentage=progress_percentage,
    )


@router.get("/milestones/{milestone_id}", response_model=MilestoneResponse)
def get_milestone(
    milestone_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MilestoneResponse:
    """Retrieve a specific milestone owned by the authenticated user."""
    milestone = milestone_service.get_milestone(db, current_user.id, milestone_id)
    return MilestoneResponse.model_validate(milestone)


@router.patch("/milestones/{milestone_id}", response_model=MilestoneResponse)
def update_milestone(
    milestone_id: uuid.UUID,
    payload: MilestoneUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MilestoneResponse:
    """Update an existing milestone owned by the authenticated user."""
    milestone = milestone_service.update_milestone(db, current_user.id, milestone_id, payload)
    return MilestoneResponse.model_validate(milestone)


@router.delete("/milestones/{milestone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_milestone(
    milestone_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a milestone owned by the authenticated user."""
    milestone_service.delete_milestone(db, current_user.id, milestone_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
