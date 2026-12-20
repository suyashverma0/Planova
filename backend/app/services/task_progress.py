"""Pure task-progress calculation (no database, no HTTP)."""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class ProgressSummary:
    total_count: int
    active_count: int
    completed_count: int
    progress_percentage: int


def summarize_progress(statuses: Iterable[str]) -> ProgressSummary:
    """Summarize task statuses; cancelled tasks are excluded from the percentage.

    Uses the same rule as milestone progress (``milestone_service.calculate_goal_progress``):
    ``round(completed / active * 100)`` with Python's half-to-even rounding, and 0 when there is
    nothing active.
    """
    statuses = list(statuses)
    active = [status for status in statuses if status != "cancelled"]
    completed = sum(1 for status in active if status == "completed")
    percentage = round((completed / len(active)) * 100) if active else 0
    return ProgressSummary(
        total_count=len(statuses),
        active_count=len(active),
        completed_count=completed,
        progress_percentage=percentage,
    )
