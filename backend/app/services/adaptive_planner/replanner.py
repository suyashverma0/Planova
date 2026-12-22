import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import PlanovaException
from app.models.goal import Goal
from app.models.schedule import ScheduleItem
from app.models.task import Task, TaskDependency
from app.models.user import User
from app.repositories.availability_repository import AvailabilityRepository
from app.repositories.schedule_repository import ScheduleRepository
from app.schemas.schedule import (
    ScheduleAdaptRequest,
    ScheduleGenerateRequest,
    ScheduleItemStatus,
    ScheduleResponse,
    ScheduleVersionListResponse,
    ScheduleVersionResponse,
    UnscheduledTaskDiagnostic,
)
from app.services.adaptive_planner.detector import detect_missed_sessions
from app.services.adaptive_planner.explainer import compute_schedule_diff
from app.services.scheduler.cp_sat_solver import DependencyEdge, SchedulableTask, solve_schedule
from app.services.scheduler.schedule_service import _serialize_item
from app.services.scheduler.slot_builder import AvailabilityRule, LockedBlock, build_horizon_grid
from app.services.scheduler.validator import ScheduleValidationError, assert_valid_schedule


def adapt_schedule(
    db: Session,
    user: User,
    payload: ScheduleAdaptRequest,
    *,
    now_utc: datetime | None = None,
) -> ScheduleResponse:
    """Detect missed sessions, preserve completed/locked items, and re-optimize remaining tasks."""
    now = now_utc or datetime.now(UTC)
    sched_repo = ScheduleRepository(db)
    schedule = sched_repo.get_user_schedule(user.id)

    if schedule is None or schedule.active_version_id is None:
        from app.services.scheduler import schedule_service

        return schedule_service.generate_schedule(
            db,
            user,
            ScheduleGenerateRequest(
                horizon_days=payload.horizon_days,
                start_date=payload.start_date,
                require_all_tasks=payload.require_all_tasks,
            ),
        )

    previous_items = sched_repo.list_version_items(schedule.active_version_id)
    missed_sessions = detect_missed_sessions(previous_items, now)

    # Preserve completed, skipped, cancelled, and locked sessions from the previous version
    preserved_items: list[ScheduleItem] = [
        item
        for item in previous_items
        if item.is_locked or item.status in ("completed", "skipped", "cancelled")
    ]
    preserved_task_ids = {item.task_id for item in preserved_items}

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

    db_tasks = list(
        db.scalars(select(Task).join(Goal, Goal.id == Task.goal_id).where(Goal.user_id == user.id)).all()
    )
    task_ids = [t.id for t in db_tasks]
    task_titles = {str(t.id): t.title for t in db_tasks}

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

    tz_name = user.timezone or "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
        tz_name = "UTC"

    horizon_start = payload.start_date or now.astimezone(tz).date()

    # Block out preserved sessions inside the new planning horizon so solver won't overlap them
    locked_blocks: list[LockedBlock] = []
    for item in preserved_items:
        s_dt = item.start_datetime if item.start_datetime.tzinfo else item.start_datetime.replace(tzinfo=UTC)
        e_dt = item.end_datetime if item.end_datetime.tzinfo else item.end_datetime.replace(tzinfo=UTC)
        locked_blocks.append(LockedBlock(start_utc=s_dt, end_utc=e_dt))

    # Also block elapsed time earlier today so tasks aren't placed in the past
    today_start_utc = datetime.combine(horizon_start, datetime.min.time(), tzinfo=tz).astimezone(UTC)
    if now > today_start_utc:
        locked_blocks.append(LockedBlock(start_utc=today_start_utc, end_utc=now))

    grid = build_horizon_grid(
        avail_rules,
        horizon_start,
        payload.horizon_days,
        timezone_name=tz_name,
        locked_blocks=locked_blocks,
    )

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
        if t.id not in preserved_task_ids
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
            "Unable to adapt schedule with the current constraints",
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
            f"Adapted schedule failed validation: {exc}",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="schedule_validation_failed",
        ) from exc

    items_to_save = [
        {
            "task_id": item.task_id,
            "start_datetime": item.start_datetime,
            "end_datetime": item.end_datetime,
            "status": item.status,
            "is_locked": item.is_locked,
        }
        for item in preserved_items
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

    summary, diff_payload = compute_schedule_diff(
        previous_items,
        items_to_save,
        task_titles,
        missed_sessions,
    )

    version = sched_repo.create_version_with_items(
        schedule=schedule,
        trigger_reason="adaptive_replan",
        change_summary=summary,
        diff_payload=diff_payload,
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


def list_schedule_versions(db: Session, user_id: uuid.UUID) -> ScheduleVersionListResponse:
    """Return all schedule versions for the user, newest first."""
    repo = ScheduleRepository(db)
    schedule = repo.get_user_schedule(user_id)
    if schedule is None:
        return ScheduleVersionListResponse(items=[], total=0, active_version_id=None)
    versions = repo.list_versions(schedule.id)
    return ScheduleVersionListResponse(
        items=[ScheduleVersionResponse.model_validate(v) for v in versions],
        total=len(versions),
        active_version_id=schedule.active_version_id,
    )
