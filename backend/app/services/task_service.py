import uuid
from collections import defaultdict
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError, PlanovaException
from app.models import Task
from app.repositories.milestone_repository import MilestoneRepository
from app.repositories.task_dependency_repository import TaskDependencyRepository, TaskRef
from app.repositories.task_repository import TaskRepository
from app.schemas.task import (
    MilestoneTaskProgress,
    TaskCreateRequest,
    TaskListResponse,
    TaskProgress,
    TaskResponse,
    TaskStatus,
    TaskUpdateRequest,
)
from app.services import goal_service
from app.services.task_graph import Edge, is_resolved
from app.services.task_progress import ProgressSummary, summarize_progress

_MAX_TITLES_IN_MESSAGE = 5


def _validation_error(message: str) -> PlanovaException:
    return PlanovaException(
        message,
        status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
        code="validation_error",
    )


def _conflict(message: str, code: str, details: dict[str, Any]) -> PlanovaException:
    return PlanovaException(message, status_code=http_status.HTTP_409_CONFLICT, code=code, details=details)


def describe_tasks(tasks: Sequence[TaskRef]) -> str:
    """Quoted task titles for an error message, capped so the message stays readable."""
    shown = ", ".join(f"'{task.title}'" for task in tasks[:_MAX_TITLES_IN_MESSAGE])
    extra = len(tasks) - _MAX_TITLES_IN_MESSAGE
    return f"{shown} and {extra} more" if extra > 0 else shown


def task_details(tasks: Sequence[TaskRef]) -> list[dict[str, str]]:
    return [{"id": str(task.id), "title": task.title, "status": task.status} for task in tasks]


# --- authorization and locking ------------------------------------------------------------------


def authorize_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> uuid.UUID:
    """Return the task's goal id after enforcing ownership (404 unknown, 403 someone else's)."""
    ref = TaskRepository(db).get_owner_ref(task_id)
    if ref is None:
        raise NotFoundError("Task not found")
    goal_id, owner_id = ref
    if owner_id != user_id:
        raise ForbiddenError("You do not have permission to access this task")
    return goal_id


@contextmanager
def graph_lock(db: Session, goal_id: uuid.UUID) -> Iterator[None]:
    """Serialize graph-affecting work on one goal.

    Protocol (lock order: goal -> dependency -> task):
      1. ``SELECT ... FOR UPDATE`` on the goal row, so concurrent graph operations queue up;
      2. expire everything cached in the session, so every following read sees the state
         committed by whoever held the lock before us;
      3. the caller reads dependency edges and then task rows, and finishes with ONE commit,
         which releases the lock.
    If the block raises (a rejected request), the transaction is rolled back so the lock is
    released immediately instead of lingering until the session is closed.

    Callers must capture any ORM attribute they still need (such as the user id) BEFORE entering.
    """
    if not TaskRepository(db).lock_goal(goal_id):
        db.rollback()
        raise NotFoundError("Goal not found")
    db.expire_all()
    try:
        yield
    except BaseException:
        db.rollback()
        raise


# --- response assembly ----------------------------------------------------------------------------


def build_task_response(db: Session, task: Task) -> TaskResponse:
    """Serialize one task with its predecessor/successor ids and derived ``is_blocked``."""
    dependencies = TaskDependencyRepository(db)
    predecessors = dependencies.list_predecessors(task.id)
    successors = dependencies.list_successors(task.id)
    response = TaskResponse.model_validate(task)
    return response.model_copy(
        update={
            "predecessor_ids": [ref.id for ref in predecessors],
            "successor_ids": [ref.id for ref in successors],
            "is_blocked": any(not is_resolved(ref.status) for ref in predecessors),
        }
    )


def _assemble_responses(tasks: Sequence[Task], edges: Sequence[Edge]) -> list[TaskResponse]:
    """Serialize many tasks from one tasks query and one edges query (no per-task queries)."""
    status_by_id = {task.id: task.status for task in tasks}
    predecessors: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    successors: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for predecessor_id, successor_id in edges:
        predecessors[successor_id].append(predecessor_id)
        successors[predecessor_id].append(successor_id)

    responses = []
    for task in tasks:
        blocked = any(not is_resolved(status_by_id[p]) for p in predecessors[task.id] if p in status_by_id)
        responses.append(
            TaskResponse.model_validate(task).model_copy(
                update={
                    "predecessor_ids": sorted(predecessors[task.id], key=str),
                    "successor_ids": sorted(successors[task.id], key=str),
                    "is_blocked": blocked,
                }
            )
        )
    return responses


def _progress_schema(summary: ProgressSummary) -> dict[str, int]:
    return {
        "total_count": summary.total_count,
        "active_count": summary.active_count,
        "completed_count": summary.completed_count,
        "progress_percentage": summary.progress_percentage,
    }


# --- milestone resolution -------------------------------------------------------------------------


def _resolve_milestone(
    db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, milestone_id: uuid.UUID | None
) -> uuid.UUID | None:
    """Validate that a milestone may hold tasks of ``goal_id``; ``None`` means unassigned.

    404 if it does not exist, 403 if it belongs to someone else, 422 if it is one of the
    caller's own milestones but belongs to a different goal.
    """
    if milestone_id is None:
        return None
    milestone = MilestoneRepository(db).get_by_id(milestone_id)
    if milestone is None:
        raise NotFoundError("Milestone not found")
    if milestone.goal.user_id != user_id:
        raise ForbiddenError("You do not have permission to access this milestone")
    if milestone.goal_id != goal_id:
        raise _validation_error("Milestone does not belong to the same goal as the task")
    return milestone.id


# --- operations -------------------------------------------------------------------------------------


def create_task(
    db: Session,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
    payload: TaskCreateRequest,
    *,
    commit: bool = True,
) -> TaskResponse:
    """Create a task directly under a goal, optionally inside one of the goal's milestones."""
    goal = goal_service.get_goal(db, user_id, goal_id)
    milestone_id = _resolve_milestone(db, user_id, goal.id, payload.milestone_id)

    repo = TaskRepository(db)
    position = payload.position if payload.position is not None else repo.get_next_position(goal.id, milestone_id)
    task = repo.create(
        commit=commit,
        goal_id=goal.id,
        milestone_id=milestone_id,
        title=payload.title,
        description=payload.description,
        estimated_minutes=payload.estimated_minutes,
        priority=payload.priority,
        position=position,
        status=payload.status.value,
        start_date=payload.start_date,
        due_date=payload.due_date,
        completed_at=datetime.now(UTC) if payload.status == TaskStatus.completed else None,
    )
    return build_task_response(db, task)


def list_tasks(
    db: Session,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
    *,
    milestone_id: uuid.UUID | None = None,
    unassigned: bool = False,
    status: TaskStatus | None = None,
) -> TaskListResponse:
    """List a goal's tasks with dependency context and progress, using a constant number of queries."""
    if unassigned and milestone_id is not None:
        raise _validation_error("Use either milestone_id or unassigned=true, not both")
    goal = goal_service.get_goal(db, user_id, goal_id)

    tasks = TaskRepository(db).list_by_goal(goal.id)
    edges = TaskDependencyRepository(db).list_edges_for_goal(goal.id)
    responses = _assemble_responses(tasks, edges)

    # Progress always describes the whole goal; filters only narrow ``items``.
    goal_progress = TaskProgress(**_progress_schema(summarize_progress(task.status for task in tasks)))
    buckets: dict[uuid.UUID | None, list[str]] = defaultdict(list)
    for task in tasks:
        buckets[task.milestone_id].append(task.status)
    milestone_progress = [
        MilestoneTaskProgress(milestone_id=bucket_id, **_progress_schema(summarize_progress(statuses)))
        for bucket_id, statuses in sorted(buckets.items(), key=lambda item: (item[0] is not None, str(item[0])))
    ]

    items = responses
    if milestone_id is not None:
        items = [item for item in items if item.milestone_id == milestone_id]
    if unassigned:
        items = [item for item in items if item.milestone_id is None]
    if status is not None:
        items = [item for item in items if item.status == status]

    return TaskListResponse(
        items=items,
        total=len(items),
        progress=goal_progress,
        milestone_progress=milestone_progress,
    )


def get_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> TaskResponse:
    """Fetch one task and enforce ownership via its goal."""
    authorize_task(db, user_id, task_id)
    task = TaskRepository(db).get_by_id(task_id)
    if task is None:
        raise NotFoundError("Task not found")
    return build_task_response(db, task)


def _enforce_status_transition(db: Session, task: Task, old_status: str, new_status: str) -> None:
    """Reject status changes that would break dependency consistency.

    Invariant: a completed task never has a predecessor that is still unresolved.
      * completing needs every predecessor resolved (completed or cancelled);
      * moving a resolved task back to an active status is refused while completed tasks
        depend on it, otherwise they would silently become inconsistent.
    """
    dependencies = TaskDependencyRepository(db)

    if new_status == TaskStatus.completed.value:
        blockers = [ref for ref in dependencies.list_predecessors(task.id) if not is_resolved(ref.status)]
        if blockers:
            raise _conflict(
                f"Cannot complete this task while its predecessors are unfinished: {describe_tasks(blockers)}",
                code="task_blocked",
                details={"blocking_tasks": task_details(blockers)},
            )

    if is_resolved(old_status) and not is_resolved(new_status):
        completed_successors = [ref for ref in dependencies.list_successors(task.id) if ref.status == "completed"]
        if completed_successors:
            raise _conflict(
                "Cannot reopen this task because tasks that depend on it are already completed: "
                f"{describe_tasks(completed_successors)}",
                code="task_has_completed_successors",
                details={"completed_successors": task_details(completed_successors)},
            )


def _apply_update(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
    updates: dict[str, Any],
    *,
    commit: bool = True,
) -> TaskResponse:
    repo = TaskRepository(db)
    task = repo.get_by_id(task_id)
    if task is None:  # deleted while we were waiting for the goal lock
        raise NotFoundError("Task not found")

    if "milestone_id" in updates:
        new_milestone_id = _resolve_milestone(db, user_id, task.goal_id, updates["milestone_id"])
        if new_milestone_id != task.milestone_id and "position" not in updates:
            # Moving between buckets without an explicit position appends to the destination
            updates["position"] = repo.get_next_position(task.goal_id, new_milestone_id)
        updates["milestone_id"] = new_milestone_id

    start_date = updates["start_date"] if "start_date" in updates else task.start_date
    due_date = updates["due_date"] if "due_date" in updates else task.due_date
    if start_date and due_date and start_date > due_date:
        raise _validation_error("due_date must be on or after start_date")

    if "status" in updates:
        new_status = updates["status"].value
        if new_status == task.status:
            del updates["status"]  # no transition: completed_at stays as it is
        else:
            _enforce_status_transition(db, task, task.status, new_status)
            updates["status"] = new_status
            updates["completed_at"] = datetime.now(UTC) if new_status == TaskStatus.completed.value else None

    updated = repo.update(task, updates, commit=commit)
    return build_task_response(db, updated)


def update_task(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: TaskUpdateRequest,
    *,
    commit: bool = True,
) -> TaskResponse:
    """Update a task. Status changes read the dependency graph, so they run under the goal lock."""
    goal_id = authorize_task(db, user_id, task_id)
    updates = payload.model_dump(exclude_unset=True)

    if "status" in updates:
        with graph_lock(db, goal_id):
            return _apply_update(db, user_id, task_id, updates, commit=commit)
    return _apply_update(db, user_id, task_id, updates, commit=commit)


def delete_task(db: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> None:
    """Delete a task (its dependency edges are removed by the database cascade)."""
    goal_id = authorize_task(db, user_id, task_id)
    with graph_lock(db, goal_id):
        task = TaskRepository(db).get_by_id(task_id)
        if task is None:
            raise NotFoundError("Task not found")
        TaskRepository(db).delete(task)
