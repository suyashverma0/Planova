import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.goal import Goal, Milestone
from app.models.progress import ProgressRecord
from app.models.schedule import Schedule, ScheduleItem
from app.models.task import Task
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    DailyProductivityPoint,
    GoalSummaryStats,
    MilestoneSummaryStats,
    OverdueTaskItem,
    ProductivitySummaryResponse,
    TaskSummaryStats,
    TodayScheduleSession,
)
from app.services.task_progress import summarize_progress


def get_user_zone(timezone_name: str | None) -> ZoneInfo:
    """Return ZoneInfo for the user's configured timezone, falling back to UTC."""
    try:
        return ZoneInfo(timezone_name or "UTC")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def safe_percentage(numerator: int, denominator: int) -> int:
    """Compute rounded percentage, returning 0 when denominator is zero or negative."""
    if denominator <= 0:
        return 0
    return round((numerator / denominator) * 100)


def is_task_overdue(*, task_status: str, goal_status: str, due_date: date | None, user_today: date) -> bool:
    """Return True if an active task in a non-completed goal has a due_date strictly before user_today."""
    if due_date is None:
        return False
    if task_status in ("completed", "cancelled"):
        return False
    if goal_status in ("completed", "cancelled"):
        return False
    return due_date < user_today


def compute_schedule_adherence(items: Sequence[ScheduleItem], now_utc: datetime) -> int:
    """Calculate adherence % across completed, skipped, and missed past scheduled items."""
    completed = 0
    accountable_total = 0

    for item in items:
        if item.status == "cancelled":
            continue
        if item.status == "completed":
            completed += 1
            accountable_total += 1
        elif item.status == "skipped":
            accountable_total += 1
        elif item.status == "scheduled":
            end_dt = item.end_datetime if item.end_datetime.tzinfo else item.end_datetime.replace(tzinfo=UTC)
            if end_dt < now_utc:
                accountable_total += 1

    return safe_percentage(completed, accountable_total)


def _load_active_schedule_items(db: Session, user_id: uuid.UUID) -> list[ScheduleItem]:
    schedule = db.scalar(select(Schedule).where(Schedule.user_id == user_id))
    if schedule is None or schedule.active_version_id is None:
        return []
    stmt = (
        select(ScheduleItem)
        .options(joinedload(ScheduleItem.task))
        .where(ScheduleItem.version_id == schedule.active_version_id)
        .order_by(ScheduleItem.start_datetime.asc())
    )
    return list(db.scalars(stmt).all())


def get_overview(
    db: Session,
    user: User,
    *,
    now_utc: datetime | None = None,
) -> AnalyticsOverviewResponse:
    """Aggregate goal, milestone, task, overdue, today's sessions, and adherence metrics."""
    now = now_utc or datetime.now(UTC)
    tz = get_user_zone(user.timezone)
    local_now = now.astimezone(tz)
    user_today = local_now.date()
    today_start_utc = datetime.combine(user_today, time.min, tzinfo=tz).astimezone(UTC)
    today_end_utc = datetime.combine(user_today + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)

    # 1. Goals
    goals = list(db.scalars(select(Goal).where(Goal.user_id == user.id)).all())
    goal_by_id = {g.id: g for g in goals}
    goal_stats = GoalSummaryStats(
        total=len(goals),
        not_started=sum(1 for g in goals if g.status == "not_started"),
        in_progress=sum(1 for g in goals if g.status == "in_progress"),
        completed=sum(1 for g in goals if g.status == "completed"),
        cancelled=sum(1 for g in goals if g.status == "cancelled"),
    )

    # 2. Milestones
    milestones = list(
        db.scalars(
            select(Milestone).join(Goal, Goal.id == Milestone.goal_id).where(Goal.user_id == user.id)
        ).all()
    )
    ms_summary = summarize_progress(m.status for m in milestones)
    milestone_stats = MilestoneSummaryStats(
        total=ms_summary.total_count,
        active=ms_summary.active_count,
        completed=ms_summary.completed_count,
        cancelled=ms_summary.total_count - ms_summary.active_count,
        completion_percentage=ms_summary.progress_percentage,
    )

    # 3. Tasks + Overdue
    tasks = list(
        db.scalars(
            select(Task).join(Goal, Goal.id == Task.goal_id).where(Goal.user_id == user.id)
        ).all()
    )
    task_summary = summarize_progress(t.status for t in tasks)
    overdue_items: list[OverdueTaskItem] = []
    for t in tasks:
        parent_goal = goal_by_id.get(t.goal_id)
        goal_status = parent_goal.status if parent_goal else "active"
        if is_task_overdue(
            task_status=t.status,
            goal_status=goal_status,
            due_date=t.due_date,
            user_today=user_today,
        ):
            assert t.due_date is not None
            overdue_items.append(
                OverdueTaskItem(
                    id=t.id,
                    goal_id=t.goal_id,
                    goal_title=parent_goal.title if parent_goal else "",
                    title=t.title,
                    priority=t.priority,
                    status=t.status,
                    due_date=t.due_date,
                    days_overdue=(user_today - t.due_date).days,
                )
            )
    overdue_items.sort(key=lambda item: (item.due_date, -item.priority))

    task_stats = TaskSummaryStats(
        total=task_summary.total_count,
        active=task_summary.active_count,
        completed=task_summary.completed_count,
        in_progress=sum(1 for t in tasks if t.status == "in_progress"),
        not_started=sum(1 for t in tasks if t.status == "not_started"),
        cancelled=task_summary.total_count - task_summary.active_count,
        overdue=len(overdue_items),
        completion_percentage=task_summary.progress_percentage,
    )

    # 4. Schedule items (today's sessions + adherence)
    schedule_items = _load_active_schedule_items(db, user.id)
    today_sessions: list[TodayScheduleSession] = []
    for item in schedule_items:
        start_dt = item.start_datetime if item.start_datetime.tzinfo else item.start_datetime.replace(tzinfo=UTC)
        end_dt = item.end_datetime if item.end_datetime.tzinfo else item.end_datetime.replace(tzinfo=UTC)
        if start_dt < today_end_utc and end_dt > today_start_utc:
            today_sessions.append(
                TodayScheduleSession(
                    id=item.id,
                    task_id=item.task_id,
                    task_title=item.task.title,
                    task_priority=item.task.priority,
                    start_datetime=start_dt,
                    end_datetime=end_dt,
                    status=item.status,
                    is_locked=item.is_locked,
                )
            )

    adherence = compute_schedule_adherence(schedule_items, now)

    # 5. Progress records totals
    progress_records = list(
        db.scalars(select(ProgressRecord).where(ProgressRecord.user_id == user.id)).all()
    )
    total_actual_minutes = sum(r.actual_minutes for r in progress_records)

    return AnalyticsOverviewResponse(
        goals=goal_stats,
        milestones=milestone_stats,
        tasks=task_stats,
        overdue_tasks=overdue_items,
        today_sessions=today_sessions,
        schedule_adherence_percentage=adherence,
        total_actual_minutes=total_actual_minutes,
        recent_progress_count=len(progress_records),
    )


def get_productivity(
    db: Session,
    user: User,
    *,
    days: int = 7,
    now_utc: datetime | None = None,
) -> ProductivitySummaryResponse:
    """Compute daily planned vs. actual productivity minutes over the requested local-day window."""
    now = now_utc or datetime.now(UTC)
    tz = get_user_zone(user.timezone)
    user_today = now.astimezone(tz).date()
    start_date = user_today - timedelta(days=days - 1)
    window_start_utc = datetime.combine(start_date, time.min, tzinfo=tz).astimezone(UTC)
    window_end_utc = datetime.combine(user_today + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)

    planned_by_day: dict[date, int] = defaultdict(int)
    completed_by_day: dict[date, int] = defaultdict(int)
    actual_by_day: dict[date, int] = defaultdict(int)

    schedule_items = _load_active_schedule_items(db, user.id)
    window_items: list[ScheduleItem] = []
    for item in schedule_items:
        if item.status == "cancelled":
            continue
        start_dt = item.start_datetime if item.start_datetime.tzinfo else item.start_datetime.replace(tzinfo=UTC)
        end_dt = item.end_datetime if item.end_datetime.tzinfo else item.end_datetime.replace(tzinfo=UTC)
        if start_dt >= window_start_utc and start_dt < window_end_utc:
            local_day = start_dt.astimezone(tz).date()
            minutes = max(0, int((end_dt - start_dt).total_seconds() // 60))
            planned_by_day[local_day] += minutes
            if item.status == "completed":
                completed_by_day[local_day] += 1
            window_items.append(item)

    records = list(
        db.scalars(
            select(ProgressRecord).where(
                ProgressRecord.user_id == user.id,
                ProgressRecord.recorded_at >= window_start_utc,
                ProgressRecord.recorded_at < window_end_utc,
            )
        ).all()
    )
    for rec in records:
        rec_dt = rec.recorded_at if rec.recorded_at.tzinfo else rec.recorded_at.replace(tzinfo=UTC)
        local_day = rec_dt.astimezone(tz).date()
        actual_by_day[local_day] += rec.actual_minutes

    series: list[DailyProductivityPoint] = []
    for offset in range(days):
        d = start_date + timedelta(days=offset)
        series.append(
            DailyProductivityPoint(
                date=d,
                planned_minutes=planned_by_day[d],
                actual_minutes=actual_by_day[d],
                completed_sessions=completed_by_day[d],
            )
        )

    return ProductivitySummaryResponse(
        days=days,
        total_planned_minutes=sum(p.planned_minutes for p in series),
        total_actual_minutes=sum(p.actual_minutes for p in series),
        adherence_percentage=compute_schedule_adherence(window_items, now),
        series=series,
    )
