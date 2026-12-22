import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, PlanovaException
from app.models.goal import Goal
from app.models.schedule import ScheduleItem
from app.models.task import Task, TaskDependency
from app.models.user import User
from app.repositories.availability_repository import AvailabilityRepository
from app.repositories.schedule_repository import ScheduleRepository
from app.schemas.schedule import (
    ScheduleGenerateRequest,
    ScheduleItemResponse,
    ScheduleItemStatus,
    ScheduleItemUpdateRequest,
    ScheduleResponse,
    ScheduleVersionResponse,
    UnscheduledTaskDiagnostic,
)
from app.services.scheduler.cp_sat_solver import (
    DependencyEdge,
    SchedulableTask,
    solve_schedule,
)
from app.services.scheduler.slot_builder import (
    AvailabilityRule,
    LockedBlock,
    build_horizon_grid,
)
from app.services.scheduler.validator import ScheduleValidationError, assert_valid_schedule


def _serialize_item(item: ScheduleItem) -> ScheduleItemResponse:
    return ScheduleItemResponse(
        id=item.id,
        schedule_id=item.schedule_id,
        version_id=item.version_id,
        task_id=item.task_id,
        task_title=item.task.title,
        task_priority=item.task.priority,
        task_status=item.task.status,
        start_datetime=item.start_datetime,
        end_datetime=item.end_datetime,
        status=ScheduleItemStatus(item.status),
        is_locked=item.is_locked,
    )


def _user_today(timezone_name: str) -> datetime:
    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
    return datetime.now(tz)


def generate_schedule(
    db: Session,
    user: User,
    payload: ScheduleGenerateRequest,
) -> ScheduleResponse:
    """Generate a deterministic, validated schedule version using Google OR-Tools CP-SAT."""
    avail_records = AvailabilityRepository(db).list_by_user(user.id)
    avail_rules = [
        AvailabilityRule(
            day_of_week=a.day_of_week,
            specific_date=a.specific_date,
            start_time=a.start_time,
            end_time=a.end_time,
            is_recurring=a.is_recurring,
            is_blocked=a.is_blocked,
        )
        for a in avail_records
    ]

    task_stmt = select(Task).join(Goal, Goal.id == Task.goal_id).where(Goal.user_id == user.id)
    if payload.goal_ids:
        task_stmt = task_stmt.where(Task.goal_id.in_(payload.goal_ids))
    db_tasks = list(db.scalars(task_stmt).all())
    task_ids = [t.id for t in db_tasks]

    db_edges: list[tuple[uuid.UUID, uuid.UUID]] = []
    if task_ids:
        edge_stmt = select(
            TaskDependency.predecessor_task_id,
            TaskDependency.successor_task_id,
        ).where(
            TaskDependency.predecessor_task_id.in_(task_ids),
            TaskDependency.successor_task_id.in_(task_ids),
        )
        db_edges = [(row[0], row[1]) for row in db.execute(edge_stmt).all()]

    sched_repo = ScheduleRepository(db)
    existing_schedule = sched_repo.get_user_schedule(user.id)
    locked_items: list[ScheduleItem] = []
    if existing_schedule and existing_schedule.active_version_id:
        current_items = sched_repo.list_version_items(existing_schedule.active_version_id)
        locked_items = [item for item in current_items if item.is_locked]

    locked_task_ids = {item.task_id for item in locked_items}
    locked_blocks = [
        LockedBlock(
            start_utc=item.start_datetime if item.start_datetime.tzinfo else item.start_datetime.replace(tzinfo=UTC),
            end_utc=item.end_datetime if item.end_datetime.tzinfo else item.end_datetime.replace(tzinfo=UTC),
        )
        for item in locked_items
    ]

    horizon_start = payload.start_date or _user_today(user.timezone).date()
    tz_name = user.timezone or "UTC"
    try:
        grid = build_horizon_grid(
            avail_rules,
            horizon_start,
            payload.horizon_days,
            timezone_name=tz_name,
            locked_blocks=locked_blocks,
        )
    except ValueError as exc:
        raise PlanovaException(
            str(exc),
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="invalid_timezone",
        ) from exc

    # Exclude tasks that are already locked into fixed slots
    solver_tasks = [
        SchedulableTask(
            id=t.id,
            title=t.title,
            estimated_minutes=t.estimated_minutes,
            priority=t.priority,
            status=t.status,
            start_date=t.start_date,
            due_date=t.due_date,
        )
        for t in db_tasks
        if t.id not in locked_task_ids
    ]
    solver_edges = [DependencyEdge(predecessor_id=p, successor_id=s) for p, s in db_edges]

    result = solve_schedule(
        solver_tasks,
        solver_edges,
        grid,
        daily_max_minutes=user.daily_max_minutes,
        require_all_tasks=payload.require_all_tasks,
    )

    if result.status == "infeasible":
        raise PlanovaException(
            "Unable to generate a feasible schedule with the current constraints",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="schedule_infeasible",
            details={
                "unscheduled": [
                    {"task_id": str(u.task_id), "title": u.title, "reason": u.reason}
                    for u in result.unscheduled
                ]
            },
        )

    try:
        assert_valid_schedule(
            result.assignments,
            solver_tasks,
            solver_edges,
            grid,
            daily_max_minutes=user.daily_max_minutes,
        )
    except ScheduleValidationError as exc:
        raise PlanovaException(
            f"Generated schedule failed validation: {exc}",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="schedule_validation_failed",
        ) from exc

    schedule = sched_repo.get_or_create_user_schedule(user.id)
    items_to_save = [
        {
            "task_id": item.task_id,
            "start_datetime": item.start_datetime,
            "end_datetime": item.end_datetime,
            "status": item.status,
            "is_locked": True,
        }
        for item in locked_items
    ] + [
        {
            "task_id": a.task_id,
            "start_datetime": a.start_utc,
            "end_datetime": a.end_utc,
            "status": ScheduleItemStatus.scheduled.value,
            "is_locked": False,
        }
        for a in result.assignments
    ]

    summary = f"Scheduled {len(items_to_save)} task(s) across {payload.horizon_days} day(s)"
    if result.unscheduled:
        summary += f" ({len(result.unscheduled)} unscheduled)"

    version = sched_repo.create_version_with_items(
        schedule=schedule,
        trigger_reason="manual_generate",
        change_summary=summary,
        diff_payload={
            "scheduled_count": len(items_to_save),
            "unscheduled_count": len(result.unscheduled),
            "horizon_days": payload.horizon_days,
            "start_date": horizon_start.isoformat(),
        },
        items_data=items_to_save,
    )

    saved_items = sched_repo.list_version_items(version.id)
    return ScheduleResponse(
        schedule_id=schedule.id,
        title=schedule.title,
        active_version=ScheduleVersionResponse.model_validate(version),
        items=[_serialize_item(i) for i in saved_items],
        unscheduled=[
            UnscheduledTaskDiagnostic(task_id=u.task_id, title=u.title, reason=u.reason)
            for u in result.unscheduled
        ],
        solver_status=result.status,
    )


def get_active_schedule(db: Session, user: User) -> ScheduleResponse:
    """Return the user's current active schedule version and items, or an empty shell."""
    repo = ScheduleRepository(db)
    schedule = repo.get_user_schedule(user.id)
    if schedule is None or schedule.active_version_id is None:
        return ScheduleResponse(
            schedule_id=schedule.id if schedule else None,
            title=schedule.title if schedule else "Primary Schedule",
            active_version=None,
            items=[],
            unscheduled=[],
            solver_status="empty",
        )

    version = repo.get_version_by_id(schedule.active_version_id)
    items = repo.list_version_items(schedule.active_version_id)
    return ScheduleResponse(
        schedule_id=schedule.id,
        title=schedule.title,
        active_version=ScheduleVersionResponse.model_validate(version) if version else None,
        items=[_serialize_item(i) for i in items],
        unscheduled=[],
        solver_status="active",
    )


def update_schedule_item(
    db: Session,
    user_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ScheduleItemUpdateRequest,
) -> ScheduleItemResponse:
    """Manually reschedule, lock/unlock, or update status of a scheduled item."""
    repo = ScheduleRepository(db)
    item = repo.get_item_by_id(item_id)
    if item is None:
        raise NotFoundError("Schedule item not found")
    if item.schedule.user_id != user_id:
        raise ForbiddenError("You do not have permission to modify this schedule item")

    updates = payload.model_dump(exclude_unset=True)
    if "status" in updates and updates["status"] is not None:
        updates["status"] = updates["status"].value

    effective_start = updates.get("start_datetime", item.start_datetime)
    effective_end = updates.get("end_datetime", item.end_datetime)
    if effective_start.tzinfo is None:
        effective_start = effective_start.replace(tzinfo=UTC)
    if effective_end.tzinfo is None:
        effective_end = effective_end.replace(tzinfo=UTC)

    if effective_start >= effective_end:
        raise PlanovaException(
            "end_datetime must be after start_datetime",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="validation_error",
        )

    # Check overlap against other items in the same active version
    if "start_datetime" in updates or "end_datetime" in updates:
        siblings = repo.list_version_items(item.version_id)
        for other in siblings:
            if other.id == item.id:
                continue
            other_start = other.start_datetime if other.start_datetime.tzinfo else other.start_datetime.replace(tzinfo=UTC)
            other_end = other.end_datetime if other.end_datetime.tzinfo else other.end_datetime.replace(tzinfo=UTC)
            if effective_start < other_end and other_start < effective_end:
                raise ConflictError("Rescheduled time overlaps with another scheduled task")

    updated = repo.update_item(item, updates)
    return _serialize_item(updated)
