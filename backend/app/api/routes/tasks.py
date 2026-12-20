import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.error import ErrorResponse
from app.schemas.task import (
    TaskCreateRequest,
    TaskDependencyCreateRequest,
    TaskListResponse,
    TaskResponse,
    TaskStatus,
    TaskUpdateRequest,
)
from app.services import task_dependency_service, task_service

router = APIRouter(tags=["Tasks"])

# Error responses shared by the task endpoints (documentation only; behaviour lives in the services)
_UNAUTHENTICATED = {401: {"model": ErrorResponse, "description": "Missing or invalid access token"}}
_FORBIDDEN = {403: {"model": ErrorResponse, "description": "The resource belongs to another user"}}
_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Resource not found"}}
_COMMON_ERRORS = {**_UNAUTHENTICATED, **_FORBIDDEN, **_NOT_FOUND}
_STATUS_CONFLICTS = {
    409: {
        "model": ErrorResponse,
        "description": "Dependency rule violated: task_blocked or task_has_completed_successors",
    }
}
_DEPENDENCY_CONFLICTS = {
    409: {
        "model": ErrorResponse,
        "description": "dependency_exists, dependency_cycle or successor_already_completed",
    }
}


@router.post(
    "/goals/{goal_id}/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    responses=_COMMON_ERRORS,
)
def create_task(
    goal_id: uuid.UUID,
    payload: TaskCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Create a task under a goal; ``milestone_id`` is optional (omit it for an unassigned task)."""
    return task_service.create_task(db, current_user.id, goal_id, payload)


@router.get("/goals/{goal_id}/tasks", response_model=TaskListResponse, responses=_COMMON_ERRORS)
def list_tasks(
    goal_id: uuid.UUID,
    milestone_id: uuid.UUID | None = Query(default=None, description="Only tasks of this milestone"),
    unassigned: bool = Query(default=False, description="Only tasks without a milestone"),
    status_filter: TaskStatus | None = Query(default=None, alias="status", description="Only tasks with this status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskListResponse:
    """List a goal's tasks with dependency context and goal/milestone progress."""
    return task_service.list_tasks(
        db,
        current_user.id,
        goal_id,
        milestone_id=milestone_id,
        unassigned=unassigned,
        status=status_filter,
    )


@router.get("/tasks/{task_id}", response_model=TaskResponse, responses=_COMMON_ERRORS)
def get_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Retrieve one task owned by the authenticated user."""
    return task_service.get_task(db, current_user.id, task_id)


@router.patch("/tasks/{task_id}", response_model=TaskResponse, responses={**_COMMON_ERRORS, **_STATUS_CONFLICTS})
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Update a task, change its status, or move it (``milestone_id: null`` unassigns it)."""
    return task_service.update_task(db, current_user.id, task_id, payload)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_COMMON_ERRORS)
def delete_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a task together with its dependency edges."""
    task_service.delete_task(db, current_user.id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/tasks/{task_id}/dependencies",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**_COMMON_ERRORS, **_DEPENDENCY_CONFLICTS},
)
def add_dependency(
    task_id: uuid.UUID,
    payload: TaskDependencyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Make the task depend on a predecessor task of the same goal."""
    return task_dependency_service.add_dependency(db, current_user.id, task_id, payload.predecessor_task_id)


@router.delete(
    "/tasks/{task_id}/dependencies/{predecessor_task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_COMMON_ERRORS,
)
def remove_dependency(
    task_id: uuid.UUID,
    predecessor_task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Remove the dependency of the task on the given predecessor."""
    task_dependency_service.remove_dependency(db, current_user.id, task_id, predecessor_task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
