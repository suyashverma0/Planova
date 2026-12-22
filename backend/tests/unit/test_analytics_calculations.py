import uuid
from datetime import UTC, date, datetime

from app.models.schedule import ScheduleItem
from app.services.progress.analytics_service import (
    compute_schedule_adherence,
    get_user_zone,
    is_task_overdue,
    safe_percentage,
)


def _item(status: str, end_dt: datetime) -> ScheduleItem:
    return ScheduleItem(
        schedule_id=uuid.uuid4(),
        version_id=uuid.uuid4(),
        task_id=uuid.uuid4(),
        start_datetime=end_dt.replace(hour=9),
        end_datetime=end_dt,
        status=status,
        is_locked=False,
    )


def test_safe_percentage_handles_zero_and_rounding() -> None:
    assert safe_percentage(0, 0) == 0
    assert safe_percentage(5, 0) == 0
    assert safe_percentage(2, 3) == 67


def test_overdue_rules_exclude_cancelled_completed_and_completed_goals() -> None:
    today = date(2026, 12, 21)

    assert is_task_overdue(task_status="not_started", goal_status="active", due_date=date(2026, 12, 20), user_today=today) is True
    assert is_task_overdue(task_status="in_progress", goal_status="in_progress", due_date=date(2026, 12, 21), user_today=today) is False
    assert is_task_overdue(task_status="completed", goal_status="active", due_date=date(2026, 12, 10), user_today=today) is False
    assert is_task_overdue(task_status="cancelled", goal_status="active", due_date=date(2026, 12, 10), user_today=today) is False
    assert is_task_overdue(task_status="not_started", goal_status="completed", due_date=date(2026, 12, 10), user_today=today) is False
    assert is_task_overdue(task_status="not_started", goal_status="active", due_date=None, user_today=today) is False


def test_schedule_adherence_counts_completed_skipped_and_missed_past_items() -> None:
    now = datetime(2026, 12, 21, 15, 0, tzinfo=UTC)
    items = [
        _item("completed", datetime(2026, 12, 21, 10, 0, tzinfo=UTC)),  # completed (1/3)
        _item("skipped", datetime(2026, 12, 21, 11, 0, tzinfo=UTC)),    # skipped (2)
        _item("scheduled", datetime(2026, 12, 21, 12, 0, tzinfo=UTC)),  # past & uncompleted -> missed (3)
        _item("scheduled", datetime(2026, 12, 21, 18, 0, tzinfo=UTC)),  # future -> ignored
        _item("cancelled", datetime(2026, 12, 21, 13, 0, tzinfo=UTC)),  # cancelled -> ignored
    ]
    assert compute_schedule_adherence(items, now) == 33
    assert compute_schedule_adherence([], now) == 0


def test_invalid_timezone_falls_back_to_utc() -> None:
    assert str(get_user_zone("Invalid/Zone")) == "UTC"
    assert str(get_user_zone("Asia/Kolkata")) == "Asia/Kolkata"
