import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.progress import ProgressRecord
from app.models.task import Task


class ProgressRepository:
    """Encapsulates all database queries for ProgressRecord entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        user_id: uuid.UUID,
        task_id: uuid.UUID,
        schedule_item_id: uuid.UUID | None,
        event_type: str,
        actual_minutes: int,
        completion_percentage: int,
        notes: str | None,
        commit: bool = True,
    ) -> ProgressRecord:
        record = ProgressRecord(
            user_id=user_id,
            task_id=task_id,
            schedule_item_id=schedule_item_id,
            event_type=event_type,
            actual_minutes=actual_minutes,
            completion_percentage=completion_percentage,
            notes=notes,
        )
        self.db.add(record)
        if commit:
            self.db.commit()
            self.db.refresh(record)
        else:
            self.db.flush()
        return record

    def list_by_user(
        self,
        user_id: uuid.UUID,
        *,
        task_id: uuid.UUID | None = None,
        goal_id: uuid.UUID | None = None,
        limit: int = 50,
    ) -> list[ProgressRecord]:
        stmt = (
            select(ProgressRecord)
            .options(joinedload(ProgressRecord.task))
            .where(ProgressRecord.user_id == user_id)
        )
        if task_id is not None:
            stmt = stmt.where(ProgressRecord.task_id == task_id)
        if goal_id is not None:
            stmt = stmt.join(Task, Task.id == ProgressRecord.task_id).where(Task.goal_id == goal_id)
        stmt = stmt.order_by(ProgressRecord.recorded_at.desc(), ProgressRecord.id.desc()).limit(limit)
        return list(self.db.scalars(stmt).all())
