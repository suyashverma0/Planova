import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime

from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError, PlanovaException
from app.models.goal import Goal, Milestone
from app.repositories.milestone_repository import MilestoneRepository
from app.schemas.milestone import (
    MilestoneCreateRequest,
    MilestoneStatus,
    MilestoneUpdateRequest,
)
from app.services import goal_service


def calculate_goal_progress(milestones: Sequence[Milestone]) -> tuple[int, int, int]:
    """Return (active_count, completed_count, progress_percentage) excluding cancelled milestones."""
    active = [m for m in milestones if m.status != MilestoneStatus.cancelled.value]
    if not active:
        return 0, 0, 0
    completed = sum(1 for m in active if m.status == MilestoneStatus.completed.value)
    percentage = round((completed / len(active)) * 100)
    return len(active), completed, percentage


def _validate_milestone_dates_against_goal(
    goal: Goal,
    start_date: date | None,
    target_date: date | None,
) -> None:
    if start_date and target_date and start_date > target_date:
        raise PlanovaException(
            "target_date must be on or after start_date",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="validation_error",
        )
    if goal.start_date:
        if start_date and start_date < goal.start_date:
            raise PlanovaException(
                "Milestone start_date cannot be before parent goal start_date",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
        if target_date and target_date < goal.start_date:
            raise PlanovaException(
                "Milestone target_date cannot be before parent goal start_date",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
    if goal.target_deadline:
        if start_date and start_date > goal.target_deadline:
            raise PlanovaException(
                "Milestone start_date cannot be after parent goal target_deadline",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
        if target_date and target_date > goal.target_deadline:
            raise PlanovaException(
                "Milestone target_date cannot be after parent goal target_deadline",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )


def _sync_parent_goal_status_on_milestone_change(db: Session, goal: Goal, new_milestone_status: str) -> None:
    """Keep parent goal status consistent when milestones start or reopen."""
    if new_milestone_status == MilestoneStatus.in_progress.value and goal.status == "not_started":
        goal.status = "in_progress"
        db.add(goal)
    elif new_milestone_status != MilestoneStatus.completed.value and goal.status == "completed":
        goal.status = "in_progress"
        db.add(goal)


def create_milestone(
    db: Session,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
    payload: MilestoneCreateRequest,
    *,
    commit: bool = True,
) -> Milestone:
    """Create a milestone under a goal owned by the authenticated user."""
    goal = goal_service.get_goal(db, user_id, goal_id)
    _validate_milestone_dates_against_goal(goal, payload.start_date, payload.target_date)

    repo = MilestoneRepository(db)
    position = payload.position if payload.position is not None else repo.get_next_position(goal.id)
    completed_at = datetime.now(UTC) if payload.status == MilestoneStatus.completed else None

    _sync_parent_goal_status_on_milestone_change(db, goal, payload.status.value)

    return repo.create(
        goal_id=goal.id,
        title=payload.title,
        description=payload.description,
        position=position,
        status=payload.status.value,
        start_date=payload.start_date,
        target_date=payload.target_date,
        completed_at=completed_at,
        commit=commit,
    )


def list_milestones(
    db: Session,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
) -> tuple[list[Milestone], int, int, int]:
    """List ordered milestones for a goal and compute server-side progress."""
    goal = goal_service.get_goal(db, user_id, goal_id)
    milestones = MilestoneRepository(db).list_by_goal(goal.id)
    active_count, completed_count, progress_percentage = calculate_goal_progress(milestones)
    return milestones, active_count, completed_count, progress_percentage


def get_milestone(
    db: Session,
    user_id: uuid.UUID,
    milestone_id: uuid.UUID,
) -> Milestone:
    """Fetch a single milestone and enforce ownership via its parent goal."""
    milestone = MilestoneRepository(db).get_by_id(milestone_id)
    if milestone is None:
        raise NotFoundError("Milestone not found")
    if milestone.goal.user_id != user_id:
        raise ForbiddenError("You do not have permission to access this milestone")
    return milestone


def update_milestone(
    db: Session,
    user_id: uuid.UUID,
    milestone_id: uuid.UUID,
    payload: MilestoneUpdateRequest,
) -> Milestone:
    """Update a milestone, validating dates, completion timestamps, and parent goal state."""
    milestone = get_milestone(db, user_id, milestone_id)
    updates = payload.model_dump(exclude_unset=True)

    effective_start = updates["start_date"] if "start_date" in updates else milestone.start_date
    effective_target = updates["target_date"] if "target_date" in updates else milestone.target_date
    _validate_milestone_dates_against_goal(milestone.goal, effective_start, effective_target)

    if "status" in updates and updates["status"] is not None:
        new_status = updates["status"].value
        updates["status"] = new_status
        if new_status == MilestoneStatus.completed.value:
            if milestone.completed_at is None:
                updates["completed_at"] = datetime.now(UTC)
        else:
            updates["completed_at"] = None

        _sync_parent_goal_status_on_milestone_change(db, milestone.goal, new_status)

    return MilestoneRepository(db).update(milestone, updates)


def delete_milestone(
    db: Session,
    user_id: uuid.UUID,
    milestone_id: uuid.UUID,
) -> None:
    """Delete a milestone owned by the authenticated user."""
    milestone = get_milestone(db, user_id, milestone_id)
    MilestoneRepository(db).delete(milestone)
