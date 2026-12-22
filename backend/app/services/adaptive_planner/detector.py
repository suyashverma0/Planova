import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from app.models.schedule import ScheduleItem


@dataclass(frozen=True)
class MissedSession:
    """A scheduled session whose end time has passed without being completed, skipped, or cancelled."""

    schedule_item_id: uuid.UUID
    task_id: uuid.UUID
    task_title: str
    original_start: datetime
    original_end: datetime


def detect_missed_sessions(
    items: Sequence[ScheduleItem],
    now_utc: datetime,
) -> list[MissedSession]:
    """Identify active schedule items whose end_datetime is strictly before now_utc."""
    missed: list[MissedSession] = []
    for item in items:
        if item.status != "scheduled":
            continue
        end_dt = item.end_datetime if item.end_datetime.tzinfo else item.end_datetime.replace(tzinfo=UTC)
        start_dt = item.start_datetime if item.start_datetime.tzinfo else item.start_datetime.replace(tzinfo=UTC)
        if end_dt < now_utc:
            missed.append(
                MissedSession(
                    schedule_item_id=item.id,
                    task_id=item.task_id,
                    task_title=item.task.title,
                    original_start=start_dt,
                    original_end=end_dt,
                )
            )
    return missed
