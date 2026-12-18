from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest


def register_user(db: Session, payload: UserRegisterRequest) -> User:
    """Register a new user after ensuring email uniqueness and hashing the password."""
    repo = UserRepository(db)
    existing = repo.get_by_email(payload.email)
    if existing is not None:
        raise ConflictError("An account with this email already exists")

    password_hash = hash_password(payload.password)
    return repo.create(
        email=payload.email,
        password_hash=password_hash,
        full_name=payload.full_name,
        timezone=payload.timezone,
        daily_max_minutes=payload.daily_max_minutes,
    )


def authenticate_user(db: Session, payload: UserLoginRequest) -> TokenResponse:
    """Authenticate a user and return a signed JWT access token."""
    repo = UserRepository(db)
    user = repo.get_by_email(payload.email)

    # Use a single generic error message to prevent email enumeration
    if user is None or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise UnauthorizedError("Invalid email or password")

    access_token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=access_token)
