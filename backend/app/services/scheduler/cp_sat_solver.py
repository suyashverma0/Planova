import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import networkx as nx
from ortools.sat.python import cp_model

from app.services.scheduler.slot_builder import HorizonGrid, date_to_horizon_bounds
from app.services.task_graph import is_resolved

PRIORITY_WEIGHTS: dict[int, int] = {
    1: 10,
    2: 25,
    3: 50,
    4: 85,
    5: 130,
}


@dataclass(frozen=True)
class SchedulableTask:
    """Task input projected into the CP-SAT scheduling domain."""

    id: uuid.UUID
    title: str
    estimated_minutes: int
    priority: int  # 1 (lowest) .. 5 (highest)
    status: str  # not_started | in_progress | completed | cancelled
    start_date: date | None
    due_date: date | None


@dataclass(frozen=True)
class DependencyEdge:
    """Directed finish-to-start dependency between two tasks."""

    predecessor_id: uuid.UUID
    successor_id: uuid.UUID


@dataclass(frozen=True)
class ScheduledAssignment:
    """Concrete scheduled time block produced by CP-SAT."""

    task_id: uuid.UUID
    title: str
    start_minute: int
    end_minute: int
    start_utc: datetime
    end_utc: datetime


@dataclass(frozen=True)
class UnscheduledReason:
    """Explanation for why a task could not be scheduled."""

    task_id: uuid.UUID
    title: str
    reason: str


@dataclass(frozen=True)
class SolverResult:
    """Complete output from the CP-SAT scheduling solver."""

    status: str  # "optimal" | "feasible" | "infeasible"
    assignments: list[ScheduledAssignment]
    unscheduled: list[UnscheduledReason]
    objective_value: float


def solve_schedule(
    tasks: list[SchedulableTask],
    dependencies: list[DependencyEdge],
    grid: HorizonGrid,
    *,
    daily_max_minutes: int = 240,
    require_all_tasks: bool = False,
    time_limit_seconds: float = 5.0,
) -> SolverResult:
    """Solve the task scheduling problem deterministically using Google OR-Tools CP-SAT."""
    active_tasks = [t for t in tasks if not is_resolved(t.status)]
    if not active_tasks:
        return SolverResult(status="optimal", assignments=[], unscheduled=[], objective_value=0.0)

    task_by_id = {t.id: t for t in tasks}

    # Only enforce edges whose predecessor is NOT already completed/cancelled
    active_edges: list[DependencyEdge] = []
    graph = nx.DiGraph()
    for t in active_tasks:
        graph.add_node(t.id)
    for dep in dependencies:
        pred = task_by_id.get(dep.predecessor_id)
        succ = task_by_id.get(dep.successor_id)
        if pred is None or succ is None:
            continue
        if is_resolved(pred.status) or is_resolved(succ.status):
            continue
        active_edges.append(dep)
        graph.add_edge(dep.predecessor_id, dep.successor_id)

    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Task dependency graph contains a cycle")

    if not grid.free_windows:
        return SolverResult(
            status="infeasible",
            assignments=[],
            unscheduled=[
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason="No available time windows in the planning horizon",
                )
                for t in active_tasks
            ],
            objective_value=0.0,
        )

    max_window_minutes = max(w.end_minute - w.start_minute for w in grid.free_windows)
    unscheduled_precheck: list[UnscheduledReason] = []
    eligible_tasks: list[SchedulableTask] = []
    task_bounds: dict[uuid.UUID, tuple[int, int]] = {}

    for t in active_tasks:
        if t.estimated_minutes <= 0:
            unscheduled_precheck.append(
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason="Task estimated_minutes must be positive",
                )
            )
            continue
        if t.estimated_minutes > daily_max_minutes:
            unscheduled_precheck.append(
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason=f"Task duration ({t.estimated_minutes}m) exceeds daily limit ({daily_max_minutes}m)",
                )
            )
            continue
        if t.estimated_minutes > max_window_minutes:
            unscheduled_precheck.append(
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason=f"Task duration ({t.estimated_minutes}m) exceeds longest available window ({max_window_minutes}m)",
                )
            )
            continue

        earliest, latest = date_to_horizon_bounds(t.start_date, t.due_date, grid)
        if latest - earliest < t.estimated_minutes:
            unscheduled_precheck.append(
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason="Task start/due date window is narrower than its estimated duration",
                )
            )
            continue

        eligible_tasks.append(t)
        task_bounds[t.id] = (earliest, latest)

    if not eligible_tasks:
        return SolverResult(
            status="infeasible",
            assignments=[],
            unscheduled=unscheduled_precheck,
            objective_value=0.0,
        )

    model = cp_model.CpModel()

    blocker_intervals = [
        model.NewFixedSizeIntervalVar(b_start, b_end - b_start, f"blocker_{idx}")
        for idx, (b_start, b_end) in enumerate(grid.blocker_intervals)
        if b_end > b_start
    ]

    is_present: dict[uuid.UUID, cp_model.IntVar] = {}
    start_vars: dict[uuid.UUID, cp_model.IntVar] = {}
    end_vars: dict[uuid.UUID, cp_model.IntVar] = {}
    task_intervals: list[cp_model.IntervalVar] = []

    for t in eligible_tasks:
        earliest, latest = task_bounds[t.id]
        dur = t.estimated_minutes
        present = model.NewBoolVar(f"present_{t.id}")
        start_v = model.NewIntVar(earliest, latest - dur, f"start_{t.id}")
        end_v = model.NewIntVar(earliest + dur, latest, f"end_{t.id}")
        interval = model.NewOptionalIntervalVar(start_v, dur, end_v, present, f"interval_{t.id}")

        is_present[t.id] = present
        start_vars[t.id] = start_v
        end_vars[t.id] = end_v
        task_intervals.append(interval)

    # 1. No overlap between tasks or with unavailable/blocked/locked periods
    model.AddNoOverlap(task_intervals + blocker_intervals)

    # 2. Dependency precedence for active tasks
    for dep in active_edges:
        p_id, s_id = dep.predecessor_id, dep.successor_id
        if p_id in is_present and s_id in is_present:
            model.Add(is_present[s_id] <= is_present[p_id])
            model.Add(end_vars[p_id] <= start_vars[s_id]).OnlyEnforceIf(
                [is_present[p_id], is_present[s_id]]
            )
        elif s_id in is_present and p_id not in is_present:
            model.Add(is_present[s_id] == 0)

    # 3. Daily working-hour limits per local calendar day
    for day_idx, (day_start, day_end) in enumerate(grid.day_minute_ranges):
        day_terms = []
        for t in eligible_tasks:
            on_day = model.NewBoolVar(f"on_day_{t.id}_{day_idx}")
            in_day_low = model.NewBoolVar(f"low_{t.id}_{day_idx}")
            in_day_high = model.NewBoolVar(f"high_{t.id}_{day_idx}")

            model.Add(start_vars[t.id] >= day_start).OnlyEnforceIf(in_day_low)
            model.Add(start_vars[t.id] < day_start).OnlyEnforceIf(in_day_low.Not())
            model.Add(start_vars[t.id] < day_end).OnlyEnforceIf(in_day_high)
            model.Add(start_vars[t.id] >= day_end).OnlyEnforceIf(in_day_high.Not())

            model.AddBoolAnd([is_present[t.id], in_day_low, in_day_high]).OnlyEnforceIf(on_day)
            model.Add(on_day <= is_present[t.id])
            model.AddBoolOr([is_present[t.id].Not(), in_day_low.Not(), in_day_high.Not(), on_day])

            day_terms.append(t.estimated_minutes * on_day)

        if day_terms:
            model.Add(sum(day_terms) <= daily_max_minutes)

    # 4. Scaled lexicographic objective:
    # sum(start_v) <= len(eligible_tasks) * horizon_minutes < scale,
    # guaranteeing priority selection ALWAYS dominates start-time earliness tie-breaking.
    scale = len(eligible_tasks) * grid.horizon_minutes + 1
    objective_terms = []
    for t in eligible_tasks:
        weight = PRIORITY_WEIGHTS.get(t.priority, 50)
        objective_terms.append(weight * scale * is_present[t.id] - start_vars[t.id])
    model.Maximize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    solver.parameters.max_time_in_seconds = time_limit_seconds

    status_code = solver.Solve(model)
    if status_code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return SolverResult(
            status="infeasible",
            assignments=[],
            unscheduled=unscheduled_precheck
            + [
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason="No feasible schedule found within constraints",
                )
                for t in eligible_tasks
            ],
            objective_value=0.0,
        )

    assignments: list[ScheduledAssignment] = []
    unscheduled = list(unscheduled_precheck)

    for t in eligible_tasks:
        if solver.Value(is_present[t.id]) == 1:
            s_min = int(solver.Value(start_vars[t.id]))
            e_min = int(solver.Value(end_vars[t.id]))
            assignments.append(
                ScheduledAssignment(
                    task_id=t.id,
                    title=t.title,
                    start_minute=s_min,
                    end_minute=e_min,
                    start_utc=grid.horizon_start_utc + timedelta(minutes=s_min),
                    end_utc=grid.horizon_start_utc + timedelta(minutes=e_min),
                )
            )
        else:
            unscheduled.append(
                UnscheduledReason(
                    task_id=t.id,
                    title=t.title,
                    reason="Insufficient available capacity or dependency/deadline conflict",
                )
            )

    assignments.sort(key=lambda a: (a.start_minute, str(a.task_id)))

    if require_all_tasks and unscheduled:
        return SolverResult(
            status="infeasible",
            assignments=[],
            unscheduled=unscheduled,
            objective_value=0.0,
        )

    status_label = "optimal" if status_code == cp_model.OPTIMAL else "feasible"
    return SolverResult(
        status=status_label,
        assignments=assignments,
        unscheduled=unscheduled,
        objective_value=float(solver.ObjectiveValue()),
    )
