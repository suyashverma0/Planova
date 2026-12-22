import uuid
from datetime import UTC, date, datetime, time

import pytest

from app.services.scheduler.cp_sat_solver import (
    DependencyEdge,
    SchedulableTask,
    ScheduledAssignment,
    solve_schedule,
)
from app.services.scheduler.slot_builder import (
    AvailabilityRule,
    LockedBlock,
    build_horizon_grid,
)
from app.services.scheduler.validator import (
    ScheduleValidationError,
    assert_valid_schedule,
    validate_schedule,
)


def _make_task(
    title: str,
    *,
    minutes: int = 60,
    priority: int = 3,
    status: str = "not_started",
    start_date: date | None = None,
    due_date: date | None = None,
) -> SchedulableTask:
    return SchedulableTask(
        id=uuid.uuid4(),
        title=title,
        estimated_minutes=minutes,
        priority=priority,
        status=status,
        start_date=start_date,
        due_date=due_date,
    )


def test_slot_builder_handles_recurring_one_time_blocked_and_locked() -> None:
    # 2026-12-21 is Monday (weekday=0)
    rules = [
        AvailabilityRule(
            day_of_week=0,
            specific_date=None,
            start_time=time(9, 0),
            end_time=time(13, 0),
            is_recurring=True,
            is_blocked=False,
        ),
        # Overlapping one-time availability on same day (12:00-14:00) merges cleanly
        AvailabilityRule(
            day_of_week=None,
            specific_date=date(2026, 12, 21),
            start_time=time(12, 0),
            end_time=time(14, 0),
            is_recurring=False,
            is_blocked=False,
        ),
        # Blocked commitment 10:00-11:00
        AvailabilityRule(
            day_of_week=None,
            specific_date=date(2026, 12, 21),
            start_time=time(10, 0),
            end_time=time(11, 0),
            is_recurring=False,
            is_blocked=True,
        ),
    ]
    locked = [
        LockedBlock(
            start_utc=datetime(2026, 12, 21, 12, 0, tzinfo=UTC),
            end_utc=datetime(2026, 12, 21, 12, 30, tzinfo=UTC),
        )
    ]

    grid = build_horizon_grid(rules, date(2026, 12, 21), horizon_days=1, timezone_name="UTC", locked_blocks=locked)

    # Free windows: [09:00-10:00], [11:00-12:00], [12:30-14:00]
    assert [(w.start_minute, w.end_minute) for w in grid.free_windows] == [
        (540, 600),
        (660, 720),
        (750, 840),
    ]


def test_slot_builder_handles_dst_spring_forward_and_invalid_timezone() -> None:
    # America/New_York spring forward on 2026-03-08 (23-hour local day)
    rules = [
        AvailabilityRule(
            day_of_week=6,  # Sunday
            specific_date=None,
            start_time=time(9, 0),
            end_time=time(11, 0),
            is_recurring=True,
            is_blocked=False,
        )
    ]
    grid = build_horizon_grid(rules, date(2026, 3, 8), horizon_days=1, timezone_name="America/New_York")

    assert grid.horizon_minutes == 23 * 60
    assert len(grid.free_windows) == 1
    assert grid.free_windows[0].end_minute - grid.free_windows[0].start_minute == 120

    with pytest.raises(ValueError, match="Invalid timezone"):
        build_horizon_grid(rules, date(2026, 3, 8), horizon_days=1, timezone_name="Mars/Olympus")


def test_solver_generates_valid_deterministic_schedule_with_dependencies() -> None:
    rules = [
        AvailabilityRule(
            day_of_week=d,
            specific_date=None,
            start_time=time(18, 0),
            end_time=time(21, 0),
            is_recurring=True,
            is_blocked=False,
        )
        for d in range(7)
    ]
    grid = build_horizon_grid(rules, date(2026, 12, 21), horizon_days=3, timezone_name="UTC")

    t1 = _make_task("Read Limits", minutes=60, priority=5)
    t2 = _make_task("Practice Limits", minutes=90, priority=3)
    t3 = _make_task("Mock Quiz", minutes=60, priority=1)
    deps = [
        DependencyEdge(predecessor_id=t1.id, successor_id=t2.id),
        DependencyEdge(predecessor_id=t2.id, successor_id=t3.id),
    ]

    res1 = solve_schedule([t3, t2, t1], deps, grid, daily_max_minutes=180, require_all_tasks=True)
    res2 = solve_schedule([t3, t2, t1], deps, grid, daily_max_minutes=180, require_all_tasks=True)

    assert res1.status == "optimal"
    assert len(res1.assignments) == 3
    assert res1.unscheduled == []
    assert [(a.task_id, a.start_minute, a.end_minute) for a in res1.assignments] == [
        (a.task_id, a.start_minute, a.end_minute) for a in res2.assignments
    ]

    by_id = {a.task_id: a for a in res1.assignments}
    assert by_id[t1.id].end_minute <= by_id[t2.id].start_minute
    assert by_id[t2.id].end_minute <= by_id[t3.id].start_minute
    assert_valid_schedule(res1.assignments, [t1, t2, t3], deps, grid, daily_max_minutes=180)


def test_cancelled_and_completed_predecessors_do_not_block_successors() -> None:
    rules = [
        AvailabilityRule(
            day_of_week=0,
            specific_date=None,
            start_time=time(9, 0),
            end_time=time(12, 0),
            is_recurring=True,
            is_blocked=False,
        )
    ]
    grid = build_horizon_grid(rules, date(2026, 12, 21), horizon_days=1, timezone_name="UTC")

    cancelled_pred = _make_task("Cancelled Prep", minutes=60, status="cancelled")
    completed_pred = _make_task("Completed Prep", minutes=60, status="completed")
    active_succ = _make_task("Active Successor", minutes=60, priority=4, status="not_started")

    deps = [
        DependencyEdge(predecessor_id=cancelled_pred.id, successor_id=active_succ.id),
        DependencyEdge(predecessor_id=completed_pred.id, successor_id=active_succ.id),
    ]

    res = solve_schedule(
        [cancelled_pred, completed_pred, active_succ],
        deps,
        grid,
        daily_max_minutes=180,
        require_all_tasks=True,
    )
    assert res.status == "optimal"
    assert [a.task_id for a in res.assignments] == [active_succ.id]
    assert_valid_schedule(
        res.assignments,
        [cancelled_pred, completed_pred, active_succ],
        deps,
        grid,
        daily_max_minutes=180,
    )


def test_solver_respects_daily_limit_and_priority_1_to_5() -> None:
    rules = [
        AvailabilityRule(
            day_of_week=d,
            specific_date=None,
            start_time=time(9, 0),
            end_time=time(12, 0),
            is_recurring=True,
            is_blocked=False,
        )
        for d in range(7)
    ]
    grid = build_horizon_grid(rules, date(2026, 12, 21), horizon_days=2, timezone_name="UTC")

    p1_task = _make_task("Priority 1 Task", minutes=60, priority=1)
    p5_task_1 = _make_task("Priority 5 Task A", minutes=60, priority=5)
    p4_task_2 = _make_task("Priority 4 Task B", minutes=60, priority=4)

    res = solve_schedule(
        [p1_task, p5_task_1, p4_task_2],
        [],
        grid,
        daily_max_minutes=60,
        require_all_tasks=False,
    )

    scheduled_ids = {a.task_id for a in res.assignments}
    assert scheduled_ids == {p5_task_1.id, p4_task_2.id}
    assert len(res.unscheduled) == 1
    assert res.unscheduled[0].task_id == p1_task.id
    assert_valid_schedule(res.assignments, [p1_task, p5_task_1, p4_task_2], [], grid, daily_max_minutes=60)


def test_infeasible_scenarios_and_cycle_rejection() -> None:
    empty_grid = build_horizon_grid([], date(2026, 12, 21), horizon_days=3, timezone_name="UTC")
    t1 = _make_task("Task 1", minutes=60)
    res_empty = solve_schedule([t1], [], empty_grid)
    assert res_empty.status == "infeasible"
    assert len(res_empty.unscheduled) == 1

    short_rules = [
        AvailabilityRule(
            day_of_week=0,
            specific_date=None,
            start_time=time(9, 0),
            end_time=time(10, 0),
            is_recurring=True,
            is_blocked=False,
        )
    ]
    short_grid = build_horizon_grid(short_rules, date(2026, 12, 21), horizon_days=1, timezone_name="UTC")
    long_task = _make_task("Long Task", minutes=90)
    res_long = solve_schedule([long_task], [], short_grid, daily_max_minutes=240, require_all_tasks=True)
    assert res_long.status == "infeasible"
    assert "exceeds longest available window" in res_long.unscheduled[0].reason

    t2 = _make_task("Task 2", minutes=30)
    with pytest.raises(ValueError, match="cycle"):
        solve_schedule(
            [t1, t2],
            [DependencyEdge(t1.id, t2.id), DependencyEdge(t2.id, t1.id)],
            short_grid,
        )


def test_validator_rejects_overlaps_dependencies_and_daily_capacity() -> None:
    rules = [
        AvailabilityRule(
            day_of_week=0,
            specific_date=None,
            start_time=time(9, 0),
            end_time=time(12, 0),
            is_recurring=True,
            is_blocked=False,
        )
    ]
    grid = build_horizon_grid(rules, date(2026, 12, 21), horizon_days=1, timezone_name="UTC")
    t1 = _make_task("T1", minutes=60)
    t2 = _make_task("T2", minutes=60)
    deps = [DependencyEdge(t1.id, t2.id)]

    # Overlap + dependency violation + daily_max_minutes exceeded (120 > 90)
    bad_assignments = [
        ScheduledAssignment(
            task_id=t1.id,
            title=t1.title,
            start_minute=600,
            end_minute=660,
            start_utc=datetime(2026, 12, 21, 10, 0, tzinfo=UTC),
            end_utc=datetime(2026, 12, 21, 11, 0, tzinfo=UTC),
        ),
        ScheduledAssignment(
            task_id=t2.id,
            title=t2.title,
            start_minute=570,
            end_minute=630,
            start_utc=datetime(2026, 12, 21, 9, 30, tzinfo=UTC),
            end_utc=datetime(2026, 12, 21, 10, 30, tzinfo=UTC),
        ),
    ]

    errors = validate_schedule(bad_assignments, [t1, t2], deps, grid, daily_max_minutes=90)
    assert any("Overlap" in e for e in errors)
    assert any("Dependency violated" in e for e in errors)
    assert any("daily_max_minutes" in e for e in errors)

    with pytest.raises(ScheduleValidationError):
        assert_valid_schedule(bad_assignments, [t1, t2], deps, grid, daily_max_minutes=90)
