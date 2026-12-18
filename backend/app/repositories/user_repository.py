import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Encapsulates all database queries for the User model."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return self.db.scalar(select(User).where(User.email == normalized))

    def create(
        self,
        *,
        email: str,
        password_hash: str,
        full_name: str,
        timezone: str,
        daily_max_minutes: int,
    ) -> User:
        user = User(
            email=email.strip().lower(),
            password_hash=password_hash,
            full_name=full_name.strip(),
            timezone=timezone,
            daily_max_minutes=daily_max_minutes,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user
