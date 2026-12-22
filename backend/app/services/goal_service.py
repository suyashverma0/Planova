import uuid

from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError, PlanovaException
from app.models.goal import Goal
from app.repositories.goal_repository import GoalRepository
from app.schemas.goal import GoalCreateRequest, GoalStatus, GoalUpdateRequest


def create_goal(
    db: Session,
    user_id: uuid.UUID,
    payload: GoalCreateRequest,
    *,
    approval_idempotency_key: str | None = None,
    commit: bool = True,
) -> Goal:
    """Create a new goal owned by the authenticated user."""
    return GoalRepository(db).create(
        user_id=user_id,
        data=payload,
        approval_idempotency_key=approval_idempotency_key,
        commit=commit,
    )


def list_goals(
    db: Session,
    user_id: uuid.UUID,
    *,
    status: GoalStatus | None = None,
    search: str | None = None,
) -> list[Goal]:
    """List all goals owned by the authenticated user with optional filters."""
    return GoalRepository(db).list_by_user(
        user_id,
        status=status.value if status else None,
        search=search,
    )


def get_goal(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> Goal:
    """Fetch a single goal and enforce user ownership."""
    goal = GoalRepository(db).get_by_id(goal_id)
    if goal is None:
        raise NotFoundError("Goal not found")
    if goal.user_id != user_id:
        raise ForbiddenError("You do not have permission to access this goal")
    return goal


def update_goal(
    db: Session,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
    payload: GoalUpdateRequest,
) -> Goal:
    """Update a goal owned by the authenticated user, validating effective date ranges."""
    goal = get_goal(db, user_id, goal_id)
    updates = payload.model_dump(exclude_unset=True)

    if "priority" in updates and updates["priority"] is not None:
        updates["priority"] = updates["priority"].value
    if "status" in updates and updates["status"] is not None:
        updates["status"] = updates["status"].value

    effective_start = updates["start_date"] if "start_date" in updates else goal.start_date
    effective_target = updates["target_deadline"] if "target_deadline" in updates else goal.target_deadline

    if effective_start and effective_target and effective_start > effective_target:
        raise PlanovaException(
            "target_deadline must be on or after start_date",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="validation_error",
        )

    return GoalRepository(db).update(goal, updates)


def delete_goal(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> None:
    """Delete a goal owned by the authenticated user."""
    goal = get_goal(db, user_id, goal_id)
    GoalRepository(db).delete(goal)
