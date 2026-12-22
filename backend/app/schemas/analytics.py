import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class GoalSummaryStats(BaseModel):
    total: int
    not_started: int
    in_progress: int
    completed: int
    cancelled: int


class MilestoneSummaryStats(BaseModel):
    total: int
    active: int
    completed: int
    cancelled: int
    completion_percentage: int


class TaskSummaryStats(BaseModel):
    total: int
    active: int
    completed: int
    in_progress: int
    not_started: int
    cancelled: int
    overdue: int
    completion_percentage: int


class OverdueTaskItem(BaseModel):
    id: uuid.UUID
    goal_id: uuid.UUID
    goal_title: str
    title: str
    priority: int
    status: str
    due_date: date
    days_overdue: int


class TodayScheduleSession(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    task_title: str
    task_priority: int
    start_datetime: datetime
    end_datetime: datetime
    status: str
    is_locked: bool


class AnalyticsOverviewResponse(BaseModel):
    """High-level summary of goals, milestones, tasks, overdue items, today's sessions, and adherence."""

    goals: GoalSummaryStats
    milestones: MilestoneSummaryStats
    tasks: TaskSummaryStats
    overdue_tasks: list[OverdueTaskItem] = Field(default_factory=list)
    today_sessions: list[TodayScheduleSession] = Field(default_factory=list)
    schedule_adherence_percentage: int
    total_actual_minutes: int
    recent_progress_count: int


class DailyProductivityPoint(BaseModel):
    """Planned vs. actual productivity metrics for one local calendar day."""

    date: date
    planned_minutes: int
    actual_minutes: int
    completed_sessions: int


class ProductivitySummaryResponse(BaseModel):
    """Daily productivity time-series for 7-day or 30-day windows."""

    days: int
    total_planned_minutes: int
    total_actual_minutes: int
    adherence_percentage: int
    series: list[DailyProductivityPoint]
