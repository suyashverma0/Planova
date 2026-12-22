import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.progress import ProgressCreateRequest, ProgressListResponse, ProgressResponse
from app.services.progress import tracker

router = APIRouter(prefix="/progress", tags=["Progress"])


@router.post("", response_model=ProgressResponse, status_code=status.HTTP_201_CREATED)
def record_progress(
    payload: ProgressCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProgressResponse:
    """Log a task progress event (completed, skipped, or partial) and sync task/session state."""
    return tracker.record_progress(db, current_user.id, payload)


@router.get("", response_model=ProgressListResponse)
def list_progress(
    task_id: uuid.UUID | None = Query(default=None),
    goal_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProgressListResponse:
    """List historical progress records for the authenticated user."""
    items = tracker.list_progress(db, current_user.id, task_id=task_id, goal_id=goal_id, limit=limit)
    return ProgressListResponse(items=items, total=len(items))
