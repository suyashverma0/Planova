import uuid
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Task, TaskDependency


class TaskRef(NamedTuple):
    """Minimal task facts needed to evaluate dependency rules."""

    id: uuid.UUID
    title: str
    status: str


class TaskDependencyRepository:
    """Encapsulates all database queries for TaskDependency edges (predecessor -> successor)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_edges_for_goal(self, goal_id: uuid.UUID) -> list[tuple[uuid.UUID, uuid.UUID]]:
        """All ``(predecessor_id, successor_id)`` edges of a goal, in one query."""
        stmt = (
            select(TaskDependency.predecessor_task_id, TaskDependency.successor_task_id)
            .join(Task, Task.id == TaskDependency.predecessor_task_id)
            .where(Task.goal_id == goal_id)
            .order_by(TaskDependency.predecessor_task_id, TaskDependency.successor_task_id)
        )
        return [(row.predecessor_task_id, row.successor_task_id) for row in self.db.execute(stmt)]

    def get_edge(self, predecessor_id: uuid.UUID, successor_id: uuid.UUID) -> TaskDependency | None:
        stmt = select(TaskDependency).where(
            TaskDependency.predecessor_task_id == predecessor_id,
            TaskDependency.successor_task_id == successor_id,
        )
        return self.db.scalar(stmt)

    def list_predecessors(self, task_id: uuid.UUID) -> list[TaskRef]:
        stmt = (
            select(Task.id, Task.title, Task.status)
            .join(TaskDependency, TaskDependency.predecessor_task_id == Task.id)
            .where(TaskDependency.successor_task_id == task_id)
            .order_by(Task.id)
        )
        return [TaskRef(row.id, row.title, row.status) for row in self.db.execute(stmt)]

    def list_successors(self, task_id: uuid.UUID) -> list[TaskRef]:
        stmt = (
            select(Task.id, Task.title, Task.status)
            .join(TaskDependency, TaskDependency.successor_task_id == Task.id)
            .where(TaskDependency.predecessor_task_id == task_id)
            .order_by(Task.id)
        )
        return [TaskRef(row.id, row.title, row.status) for row in self.db.execute(stmt)]

    def add(self, predecessor_id: uuid.UUID, successor_id: uuid.UUID, *, commit: bool = True) -> TaskDependency:
        edge = TaskDependency(predecessor_task_id=predecessor_id, successor_task_id=successor_id)
        self.db.add(edge)
        if commit:
            self.db.commit()
            self.db.refresh(edge)
        else:
            self.db.flush()
        return edge

    def remove(self, edge: TaskDependency) -> None:
        self.db.delete(edge)
        self.db.commit()
