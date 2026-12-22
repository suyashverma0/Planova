from datetime import UTC, datetime
from typing import Any

from app.models.schedule import ScheduleItem
from app.services.adaptive_planner.detector import MissedSession


def _iso(dt: datetime) -> str:
    aware = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    return aware.astimezone(UTC).isoformat()


def compute_schedule_diff(
    previous_items: list[ScheduleItem],
    new_items: list[dict[str, Any]],
    task_titles: dict[str, str],
    missed_sessions: list[MissedSession],
) -> tuple[str, dict[str, Any]]:
    """Produce a human-readable summary and structured diff_payload comparing schedule versions."""
    prev_by_task = {str(item.task_id): item for item in previous_items}
    new_by_task = {str(item["task_id"]): item for item in new_items}

    moved: list[dict[str, str]] = []
    added: list[dict[str, str]] = []
    removed: list[dict[str, str]] = []
    preserved_count = 0

    for task_id, new_item in new_by_task.items():
        title = task_titles.get(task_id, "Task")
        prev = prev_by_task.get(task_id)
        if prev is None:
            added.append(
                {
                    "task_id": task_id,
                    "title": title,
                    "start_datetime": _iso(new_item["start_datetime"]),
                }
            )
        else:
            prev_start = _iso(prev.start_datetime)
            new_start = _iso(new_item["start_datetime"])
            if prev_start != new_start:
                moved.append(
                    {
                        "task_id": task_id,
                        "title": title,
                        "from_start": prev_start,
                        "to_start": new_start,
                    }
                )
            else:
                preserved_count += 1

    for task_id, prev in prev_by_task.items():
        if task_id not in new_by_task:
            removed.append(
                {
                    "task_id": task_id,
                    "title": prev.task.title,
                }
            )

    parts = [f"Adapted for {len(missed_sessions)} missed session(s)"]
    if moved:
        parts.append(f"rescheduled {len(moved)} task(s)")
    if added:
        parts.append(f"added {len(added)} task(s)")
    if preserved_count:
        parts.append(f"preserved {preserved_count} session(s)")
    summary = "; ".join(parts)

    diff_payload: dict[str, Any] = {
        "missed_count": len(missed_sessions),
        "missed_tasks": [
            {"task_id": str(m.task_id), "title": m.task_title} for m in missed_sessions
        ],
        "moved": moved,
        "added": added,
        "removed": removed,
        "preserved_count": preserved_count,
    }
    return summary, diff_payload
