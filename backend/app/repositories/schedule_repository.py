import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.schedule import Schedule, ScheduleItem, ScheduleVersion


class ScheduleRepository:
    """Encapsulates all database queries for Schedule, ScheduleVersion, and ScheduleItem."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_schedule(self, user_id: uuid.UUID) -> Schedule | None:
        stmt = select(Schedule).where(Schedule.user_id == user_id).order_by(Schedule.created_at.asc())
        return self.db.scalar(stmt)

    def get_or_create_user_schedule(self, user_id: uuid.UUID, title: str = "Primary Schedule") -> Schedule:
        schedule = self.get_user_schedule(user_id)
        if schedule is not None:
            return schedule
        schedule = Schedule(user_id=user_id, title=title)
        self.db.add(schedule)
        self.db.flush()
        return schedule

    def get_version_by_id(self, version_id: uuid.UUID) -> ScheduleVersion | None:
        return self.db.scalar(select(ScheduleVersion).where(ScheduleVersion.id == version_id))

    def list_versions(self, schedule_id: uuid.UUID) -> list[ScheduleVersion]:
        stmt = (
            select(ScheduleVersion)
            .where(ScheduleVersion.schedule_id == schedule_id)
            .order_by(ScheduleVersion.version_number.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_next_version_number(self, schedule_id: uuid.UUID) -> int:
        max_ver = self.db.scalar(
            select(func.max(ScheduleVersion.version_number)).where(
                ScheduleVersion.schedule_id == schedule_id
            )
        )
        return 1 if max_ver is None else int(max_ver) + 1

    def list_version_items(self, version_id: uuid.UUID) -> list[ScheduleItem]:
        stmt = (
            select(ScheduleItem)
            .options(joinedload(ScheduleItem.task))
            .where(ScheduleItem.version_id == version_id)
            .order_by(ScheduleItem.start_datetime.asc())
        )
        return list(self.db.scalars(stmt).all())

    def create_version_with_items(
        self,
        *,
        schedule: Schedule,
        trigger_reason: str,
        change_summary: str,
        diff_payload: dict[str, Any],
        items_data: list[dict[str, Any]],
    ) -> ScheduleVersion:
        version_number = self.get_next_version_number(schedule.id)
        version = ScheduleVersion(
            schedule_id=schedule.id,
            version_number=version_number,
            trigger_reason=trigger_reason,
            change_summary=change_summary,
            diff_payload=diff_payload,
        )
        self.db.add(version)
        self.db.flush()

        for item_dict in items_data:
            item = ScheduleItem(
                schedule_id=schedule.id,
                version_id=version.id,
                task_id=item_dict["task_id"],
                start_datetime=item_dict["start_datetime"],
                end_datetime=item_dict["end_datetime"],
                status=item_dict.get("status", "scheduled"),
                is_locked=item_dict.get("is_locked", False),
            )
            self.db.add(item)

        schedule.active_version_id = version.id
        self.db.add(schedule)
        self.db.commit()
        self.db.refresh(version)
        return version

    def get_item_by_id(self, item_id: uuid.UUID) -> ScheduleItem | None:
        stmt = (
            select(ScheduleItem)
            .options(joinedload(ScheduleItem.schedule), joinedload(ScheduleItem.task))
            .where(ScheduleItem.id == item_id)
        )
        return self.db.scalar(stmt)

    def update_item(self, item: ScheduleItem, updates: dict[str, Any], *, commit: bool = True) -> ScheduleItem:
        for field, value in updates.items():
            setattr(item, field, value)
        self.db.add(item)
        if commit:
            self.db.commit()
            self.db.refresh(item)
        else:
            self.db.flush()
        return item
