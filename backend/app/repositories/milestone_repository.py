import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.goal import Milestone


class MilestoneRepository:
    """Encapsulates all database queries for Milestone entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_next_position(self, goal_id: uuid.UUID) -> int:
        max_pos = self.db.scalar(
            select(func.max(Milestone.position)).where(Milestone.goal_id == goal_id)
        )
        return 0 if max_pos is None else int(max_pos) + 1

    def create(
        self,
        *,
        goal_id: uuid.UUID,
        title: str,
        description: str | None,
        position: int,
        status: str,
        start_date: date | None,
        target_date: date | None,
        completed_at: datetime | None,
        commit: bool = True,
    ) -> Milestone:
        milestone = Milestone(
            goal_id=goal_id,
            title=title,
            description=description,
            position=position,
            status=status,
            start_date=start_date,
            target_date=target_date,
            completed_at=completed_at,
        )
        self.db.add(milestone)
        if commit:
            self.db.commit()
            self.db.refresh(milestone)
        else:
            self.db.flush()
        return milestone

    def list_by_goal(self, goal_id: uuid.UUID) -> list[Milestone]:
        stmt = (
            select(Milestone)
            .where(Milestone.goal_id == goal_id)
            .order_by(Milestone.position.asc(), Milestone.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_by_id(self, milestone_id: uuid.UUID) -> Milestone | None:
        stmt = (
            select(Milestone)
            .options(joinedload(Milestone.goal))
            .where(Milestone.id == milestone_id)
        )
        return self.db.scalar(stmt)

    def update(self, milestone: Milestone, updates: dict[str, Any]) -> Milestone:
        for field, value in updates.items():
            setattr(milestone, field, value)
        self.db.add(milestone)
        self.db.commit()
        self.db.refresh(milestone)
        return milestone

    def delete(self, milestone: Milestone) -> None:
        self.db.delete(milestone)
        self.db.commit()
