import uuid

from fastapi import status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError, PlanovaException
from app.repositories.task_dependency_repository import TaskDependencyRepository, TaskRef
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskResponse
from app.services.task_graph import find_cycle_path, is_resolved
from app.services.task_service import (
    authorize_task,
    build_task_response,
    describe_tasks,
    graph_lock,
    task_details,
)


def _validation_error(message: str) -> PlanovaException:
    return PlanovaException(
        message,
        status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
        code="validation_error",
    )


def _conflict(message: str, code: str, details: dict | None = None) -> PlanovaException:
    return PlanovaException(message, status_code=http_status.HTTP_409_CONFLICT, code=code, details=details)


def _authorize_predecessor(
    db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, predecessor_id: uuid.UUID
) -> None:
    """404 if unknown, 403 if someone else's, 422 if it is the caller's task in a different goal."""
    ref = TaskRepository(db).get_owner_ref(predecessor_id)
    if ref is None:
        raise NotFoundError("Predecessor task not found")
    predecessor_goal_id, owner_id = ref
    if owner_id != user_id:
        raise ForbiddenError("You do not have permission to access the predecessor task")
    if predecessor_goal_id != goal_id:
        raise _validation_error("Tasks can only depend on other tasks of the same goal")


def add_dependency(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
    predecessor_task_id: uuid.UUID,
    *,
    commit: bool = True,
) -> TaskResponse:
    """Make ``task_id`` (the successor) depend on ``predecessor_task_id``.

    Rejections, all decided under the goal lock so concurrent requests cannot slip past each other:
      * 422 the task depends on itself, or the tasks belong to different goals;
      * 409 ``dependency_exists``       the edge is already present;
      * 409 ``dependency_cycle``        the edge would close a cycle (the path is in ``details``);
      * 409 ``successor_already_completed`` the successor is completed but the new predecessor
        is not yet resolved, which would leave a completed task with unfinished prerequisites.
    """
    goal_id = authorize_task(db, user_id, task_id)
    if predecessor_task_id == task_id:
        raise _validation_error("A task cannot depend on itself")
    _authorize_predecessor(db, user_id, goal_id, predecessor_task_id)

    tasks = TaskRepository(db)
    dependencies = TaskDependencyRepository(db)

    with graph_lock(db, goal_id):
        successor = tasks.get_by_id(task_id)
        predecessor = tasks.get_by_id(predecessor_task_id)
        if successor is None or predecessor is None:  # deleted while we waited for the lock
            raise NotFoundError("Task not found")

        if dependencies.get_edge(predecessor.id, successor.id) is not None:
            raise _conflict("This dependency already exists", code="dependency_exists")

        cycle = find_cycle_path(dependencies.list_edges_for_goal(goal_id), predecessor.id, successor.id)
        if cycle is not None:
            titles = {successor.id: successor.title, predecessor.id: predecessor.title}
            missing = [task_id_ for task_id_ in cycle if task_id_ not in titles]
            for task_id_ in missing:
                found = tasks.get_by_id(task_id_)
                titles[task_id_] = found.title if found is not None else str(task_id_)
            route = " -> ".join(f"'{titles[t]}'" for t in [*cycle, cycle[0]])
            raise _conflict(
                f"This dependency would create a circular dependency: {route}",
                code="dependency_cycle",
                details={"cycle": [{"id": str(t), "title": titles[t]} for t in cycle]},
            )

        if successor.status == "completed" and not is_resolved(predecessor.status):
            blocker = TaskRef(predecessor.id, predecessor.title, predecessor.status)
            raise _conflict(
                f"'{successor.title}' is already completed, so it cannot depend on the unfinished "
                f"task {describe_tasks([blocker])}. Reopen it first or finish the predecessor.",
                code="successor_already_completed",
                details={"blocking_tasks": task_details([blocker])},
            )

        try:
            dependencies.add(predecessor.id, successor.id, commit=commit)
        except IntegrityError as error:  # unreachable under the lock; kept as a last line of defence
            db.rollback()
            raise _conflict("This dependency already exists", code="dependency_exists") from error

    refreshed = tasks.get_by_id(task_id)
    if refreshed is None:  # deleted right after our commit by a concurrent request
        raise NotFoundError("Task not found")
    return build_task_response(db, refreshed)


def remove_dependency(
    db: Session, user_id: uuid.UUID, task_id: uuid.UUID, predecessor_task_id: uuid.UUID
) -> None:
    """Remove the edge ``predecessor_task_id -> task_id``. Removing an edge can never break an invariant."""
    goal_id = authorize_task(db, user_id, task_id)
    dependencies = TaskDependencyRepository(db)

    with graph_lock(db, goal_id):
        edge = dependencies.get_edge(predecessor_task_id, task_id)
        if edge is None:
            raise NotFoundError("Dependency not found")
        dependencies.remove(edge)
