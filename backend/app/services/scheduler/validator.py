import uuid
from datetime import timedelta

from app.services.scheduler.cp_sat_solver import DependencyEdge, SchedulableTask, ScheduledAssignment
from app.services.scheduler.slot_builder import HorizonGrid, date_to_horizon_bounds
from app.services.task_graph import is_resolved


class ScheduleValidationError(Exception):
    """Raised when a generated or modified schedule violates any hard constraint."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def validate_schedule(
    assignments: list[ScheduledAssignment],
    tasks: list[SchedulableTask],
    dependencies: list[DependencyEdge],
    grid: HorizonGrid,
    *,
    daily_max_minutes: int,
) -> list[str]:
    """Independently verify that assignments satisfy all hard scheduling constraints."""
    errors: list[str] = []
    task_map = {t.id: t for t in tasks}
    assignment_map: dict[uuid.UUID, ScheduledAssignment] = {}

    for item in assignments:
        if item.task_id in assignment_map:
            errors.append(f"Task {item.task_id} is scheduled more than once")
            continue
        assignment_map[item.task_id] = item

        task = task_map.get(item.task_id)
        if task is None:
            errors.append(f"Scheduled unknown task {item.task_id}")
            continue

        if is_resolved(task.status):
            errors.append(f"Resolved task '{task.title}' ({task.status}) must not be scheduled")
            continue

        # 1. Exact duration check (minutes and UTC timestamps)
        if (
            item.end_minute - item.start_minute != task.estimated_minutes
            or item.end_utc - item.start_utc != timedelta(minutes=task.estimated_minutes)
        ):
            errors.append(
                f"Task '{task.title}' duration mismatch: expected {task.estimated_minutes}m, got {item.end_minute - item.start_minute}m"
            )

        # 2. Must fit completely inside a single free window & collide with no blocker interval
        fits_window = any(
            item.start_minute >= w.start_minute and item.end_minute <= w.end_minute
            for w in grid.free_windows
        )
        hits_blocker = any(
            item.start_minute < b_end and b_start < item.end_minute
            for b_start, b_end in grid.blocker_intervals
        )
        if not fits_window or hits_blocker:
            errors.append(f"Task '{task.title}' is outside available time windows or collides with a blocked period")

        # 3. Date bounds check
        earliest, latest = date_to_horizon_bounds(task.start_date, task.due_date, grid)
        if item.start_minute < earliest or item.end_minute > latest:
            errors.append(f"Task '{task.title}' violates start_date or due_date bounds")

    # 4. Pairwise non-overlap check
    sorted_items = sorted(assignments, key=lambda a: a.start_minute)
    for idx in range(len(sorted_items) - 1):
        curr = sorted_items[idx]
        nxt = sorted_items[idx + 1]
        if curr.end_minute > nxt.start_minute:
            errors.append(f"Overlap detected between '{curr.title}' and '{nxt.title}'")

    # 5. Dependency ordering check (only active predecessors constrain successors)
    for dep in dependencies:
        pred_task = task_map.get(dep.predecessor_id)
        succ_task = task_map.get(dep.successor_id)
        if pred_task is None or succ_task is None:
            continue
        if is_resolved(pred_task.status) or is_resolved(succ_task.status):
            continue

        succ = assignment_map.get(dep.successor_id)
        if succ is None:
            continue
        pred = assignment_map.get(dep.predecessor_id)
        if pred is None:
            errors.append(f"Task '{succ.title}' is scheduled without its active predecessor '{pred_task.title}'")
        elif pred.end_minute > succ.start_minute:
            errors.append(f"Dependency violated: '{pred.title}' must finish before '{succ.title}' starts")

    # 6. Daily working-hour limit check
    for day_idx, (day_start, day_end) in enumerate(grid.day_minute_ranges):
        day_minutes = sum(
            item.end_minute - item.start_minute
            for item in assignments
            if item.start_minute >= day_start and item.end_minute <= day_end
        )
        if day_minutes > daily_max_minutes:
            errors.append(
                f"Day {day_idx} exceeds daily_max_minutes ({day_minutes}m > {daily_max_minutes}m)"
            )

    return errors


def assert_valid_schedule(
    assignments: list[ScheduledAssignment],
    tasks: list[SchedulableTask],
    dependencies: list[DependencyEdge],
    grid: HorizonGrid,
    *,
    daily_max_minutes: int,
) -> None:
    """Validate schedule and raise ScheduleValidationError if any violations are found."""
    errors = validate_schedule(
        assignments,
        tasks,
        dependencies,
        grid,
        daily_max_minutes=daily_max_minutes,
    )
    if errors:
        raise ScheduleValidationError(errors)
