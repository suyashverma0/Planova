import uuid

from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError, PlanovaException
from app.models.progress import ProgressRecord
from app.repositories.progress_repository import ProgressRepository
from app.repositories.schedule_repository import ScheduleRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.progress import ProgressCreateRequest, ProgressEventType, ProgressResponse
from app.schemas.task import TaskStatus, TaskUpdateRequest
from app.services import task_service


def _serialize_record(record: ProgressRecord, task_status: str) -> ProgressResponse:
    return ProgressResponse(
        id=record.id,
        user_id=record.user_id,
        task_id=record.task_id,
        schedule_item_id=record.schedule_item_id,
        event_type=ProgressEventType(record.event_type),
        actual_minutes=record.actual_minutes,
        completion_percentage=record.completion_percentage,
        notes=record.notes,
        recorded_at=record.recorded_at,
        task_status=task_status,
    )


def record_progress(
    db: Session,
    user_id: uuid.UUID,
    payload: ProgressCreateRequest,
) -> ProgressResponse:
    """Atomically append a ProgressRecord and synchronize Task and optional ScheduleItem state."""
    task_service.authorize_task(db, user_id, payload.task_id)
    task = TaskRepository(db).get_by_id(payload.task_id)
    if task is None:
        raise NotFoundError("Task not found")

    schedule_item = None
    if payload.schedule_item_id is not None:
        sched_repo = ScheduleRepository(db)
        schedule_item = sched_repo.get_item_by_id(payload.schedule_item_id)
        if schedule_item is None:
            raise NotFoundError("Schedule item not found")
        if schedule_item.schedule.user_id != user_id:
            raise ForbiddenError("You do not have permission to access this schedule item")
        if schedule_item.task_id != task.id:
            raise PlanovaException(
                "schedule_item_id does not belong to the specified task",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="validation_error",
            )
        if schedule_item.status == "cancelled":
            raise PlanovaException(
                "Cannot record progress on a cancelled schedule item",
                status_code=http_status.HTTP_409_CONFLICT,
                code="schedule_item_cancelled",
            )

    target_task_status: TaskStatus | None = None
    if payload.event_type == ProgressEventType.completed:
        target_task_status = TaskStatus.completed
    elif payload.event_type == ProgressEventType.partial:
        if task.status == TaskStatus.cancelled.value:
            raise PlanovaException(
                "Cannot record partial progress on a cancelled task",
                status_code=http_status.HTTP_409_CONFLICT,
                code="task_cancelled",
            )
        if task.status in (TaskStatus.not_started.value, TaskStatus.completed.value):
            target_task_status = TaskStatus.in_progress

    try:
        updated_task_status = task.status
        if target_task_status is not None and target_task_status.value != task.status:
            # Reuse task_service validation + graph_lock without committing prematurely
            task_res = task_service.update_task(
                db,
                user_id,
                task.id,
                TaskUpdateRequest(status=target_task_status),
                commit=False,
            )
            updated_task_status = task_res.status.value

        if schedule_item is not None:
            if payload.event_type == ProgressEventType.completed:
                ScheduleRepository(db).update_item(
                    schedule_item, {"status": "completed"}, commit=False
                )
            elif payload.event_type == ProgressEventType.skipped:
                ScheduleRepository(db).update_item(
                    schedule_item, {"status": "skipped"}, commit=False
                )

        record = ProgressRepository(db).create(
            user_id=user_id,
            task_id=task.id,
            schedule_item_id=payload.schedule_item_id,
            event_type=payload.event_type.value,
            actual_minutes=payload.actual_minutes,
            completion_percentage=payload.completion_percentage or 0,
            notes=payload.notes,
            commit=False,
        )
        db.commit()
        db.refresh(record)
        return _serialize_record(record, updated_task_status)
    except Exception:
        db.rollback()
        raise


def list_progress(
    db: Session,
    user_id: uuid.UUID,
    *,
    task_id: uuid.UUID | None = None,
    goal_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[ProgressResponse]:
    """List historical progress records owned by the authenticated user."""
    records = ProgressRepository(db).list_by_user(
        user_id,
        task_id=task_id,
        goal_id=goal_id,
        limit=limit,
    )
    return [_serialize_record(r, r.task.status) for r in records]
