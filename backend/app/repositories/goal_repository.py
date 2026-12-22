import uuid
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.goal import Goal
from app.schemas.goal import GoalCreateRequest


class GoalRepository:
    """Encapsulates all database operations for Goal entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        user_id: uuid.UUID,
        data: GoalCreateRequest,
        *,
        approval_idempotency_key: str | None = None,
        commit: bool = True,
    ) -> Goal:
        goal = Goal(
            user_id=user_id,
            title=data.title,
            description=data.description,
            category=data.category,
            priority=data.priority.value,
            status=data.status.value,
            start_date=data.start_date,
            target_deadline=data.target_deadline,
            approval_idempotency_key=approval_idempotency_key,
        )
        self.db.add(goal)
        if commit:
            self.db.commit()
            self.db.refresh(goal)
        else:
            self.db.flush()
        return goal

    def list_by_user(
        self,
        user_id: uuid.UUID,
        *,
        status: str | None = None,
        search: str | None = None,
    ) -> list[Goal]:
        # Goal.progress_percentage reads Goal.milestones for every goal. Load them with one
        # extra IN-query instead of one lazy SELECT per goal (N+1).
        stmt = select(Goal).options(selectinload(Goal.milestones)).where(Goal.user_id == user_id)
        if status:
            stmt = stmt.where(Goal.status == status)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Goal.title.ilike(pattern),
                    Goal.description.ilike(pattern),
                    Goal.category.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Goal.created_at.desc())
        return list(self.db.scalars(stmt).all())

    def get_by_id(self, goal_id: uuid.UUID) -> Goal | None:
        return self.db.scalar(select(Goal).where(Goal.id == goal_id))

    def get_by_idempotency_key(self, user_id: uuid.UUID, key: str) -> Goal | None:
        return self.db.scalar(
            select(Goal).where(
                Goal.user_id == user_id,
                Goal.approval_idempotency_key == key,
            )
        )

    def update(self, goal: Goal, updates: dict[str, Any]) -> Goal:
        for field, value in updates.items():
            setattr(goal, field, value)
        self.db.add(goal)
        self.db.commit()
        self.db.refresh(goal)
        return goal

    def delete(self, goal: Goal) -> None:
        self.db.delete(goal)
        self.db.commit()
