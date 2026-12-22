import uuid
from datetime import date, time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.availability import Availability


class AvailabilityRepository:
    """Encapsulates all database queries for Availability entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_user(self, user_id: uuid.UUID) -> list[Availability]:
        stmt = (
            select(Availability)
            .where(Availability.user_id == user_id)
            .order_by(
                Availability.is_recurring.desc(),
                Availability.day_of_week.asc(),
                Availability.specific_date.asc(),
                Availability.start_time.asc(),
            )
        )
        return list(self.db.scalars(stmt).all())

    def get_by_id(self, availability_id: uuid.UUID) -> Availability | None:
        return self.db.scalar(select(Availability).where(Availability.id == availability_id))

    def create(
        self,
        *,
        user_id: uuid.UUID,
        day_of_week: int | None,
        specific_date: date | None,
        start_time: time,
        end_time: time,
        is_recurring: bool,
        is_blocked: bool,
        label: str | None,
    ) -> Availability:
        slot = Availability(
            user_id=user_id,
            day_of_week=day_of_week,
            specific_date=specific_date,
            start_time=start_time,
            end_time=end_time,
            is_recurring=is_recurring,
            is_blocked=is_blocked,
            label=label,
        )
        self.db.add(slot)
        self.db.commit()
        self.db.refresh(slot)
        return slot

    def update(self, slot: Availability, updates: dict[str, Any]) -> Availability:
        for field, value in updates.items():
            setattr(slot, field, value)
        self.db.add(slot)
        self.db.commit()
        self.db.refresh(slot)
        return slot

    def delete(self, slot: Availability) -> None:
        self.db.delete(slot)
        self.db.commit()
