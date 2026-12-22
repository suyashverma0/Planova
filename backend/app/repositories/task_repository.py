import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Goal, Task


class TaskRepository:
    """Encapsulates all database queries for Task entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_owner_ref(self, task_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID] | None:
        """Return ``(goal_id, owner_user_id)`` for a task using column queries only.

        Deliberately loads no ORM entities: graph operations authorize first, then lock the goal,
        and must not have cached task state from before the lock.
        """
        row = self.db.execute(
            select(Task.goal_id, Goal.user_id).join(Goal, Goal.id == Task.goal_id).where(Task.id == task_id)
        ).first()
        return None if row is None else (row.goal_id, row.user_id)

    def lock_goal(self, goal_id: uuid.UUID) -> bool:
        """Take ``SELECT ... FOR UPDATE`` on the goal row; return False if the goal no longer exists.

        This is the first step of every graph-affecting operation (lock order: goal -> dependency
        -> task). It serializes those operations per goal so cycle and completion checks cannot
        interleave. SQLite ignores FOR UPDATE; the protection exists on PostgreSQL.
        """
        row = self.db.execute(select(Goal.id).where(Goal.id == goal_id).with_for_update()).first()
        return row is not None

    def get_by_id(self, task_id: uuid.UUID) -> Task | None:
        # populate_existing: never return a stale cached copy (e.g. after waiting on the goal lock)
        stmt = select(Task).where(Task.id == task_id).execution_options(populate_existing=True)
        return self.db.scalar(stmt)

    def list_by_goal(self, goal_id: uuid.UUID) -> list[Task]:
        stmt = select(Task).where(Task.goal_id == goal_id).order_by(Task.position.asc(), Task.created_at.asc(), Task.id.asc())
        return list(self.db.scalars(stmt).all())

    def get_next_position(self, goal_id: uuid.UUID, milestone_id: uuid.UUID | None) -> int:
        """Next free position in a bucket; ``milestone_id=None`` is the goal's unassigned bucket."""
        bucket = Task.milestone_id.is_(None) if milestone_id is None else Task.milestone_id == milestone_id
        max_position = self.db.scalar(select(func.max(Task.position)).where(Task.goal_id == goal_id, bucket))
        return 0 if max_position is None else int(max_position) + 1

    def create(self, *, commit: bool = True, **fields: Any) -> Task:
        task = Task(**fields)
        self.db.add(task)
        if commit:
            self.db.commit()
            self.db.refresh(task)
        else:
            self.db.flush()
        return task

    def update(self, task: Task, updates: dict[str, Any], *, commit: bool = True) -> Task:
        for field, value in updates.items():
            setattr(task, field, value)
        self.db.add(task)
        if commit:
            self.db.commit()
            self.db.refresh(task)
        else:
            self.db.flush()
        return task

    def delete(self, task: Task) -> None:
        self.db.delete(task)
        self.db.commit()
