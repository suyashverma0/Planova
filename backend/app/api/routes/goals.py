import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.goal import (
    GoalCreateRequest,
    GoalListResponse,
    GoalResponse,
    GoalStatus,
    GoalUpdateRequest,
)
from app.services import goal_service

router = APIRouter(prefix="/goals", tags=["Goals"])


@router.post("", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: GoalCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoalResponse:
    """Create a new goal for the authenticated user."""
    goal = goal_service.create_goal(db, current_user.id, payload)
    return GoalResponse.model_validate(goal)


@router.get("", response_model=GoalListResponse)
def list_goals(
    status_filter: GoalStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoalListResponse:
    """List all goals belonging to the authenticated user."""
    goals = goal_service.list_goals(db, current_user.id, status=status_filter, search=search)
    return GoalListResponse(
        items=[GoalResponse.model_validate(g) for g in goals],
        total=len(goals),
    )


@router.get("/{goal_id}", response_model=GoalResponse)
def get_goal(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoalResponse:
    """Retrieve details of a specific goal owned by the authenticated user."""
    goal = goal_service.get_goal(db, current_user.id, goal_id)
    return GoalResponse.model_validate(goal)


@router.patch("/{goal_id}", response_model=GoalResponse)
def update_goal(
    goal_id: uuid.UUID,
    payload: GoalUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoalResponse:
    """Update an existing goal owned by the authenticated user."""
    goal = goal_service.update_goal(db, current_user.id, goal_id, payload)
    return GoalResponse.model_validate(goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(
    goal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a goal owned by the authenticated user."""
    goal_service.delete_goal(db, current_user.id, goal_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
