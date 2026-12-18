from datetime import timedelta

import pytest

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    plain = "StrongPass123!"
    hashed = hash_password(plain)

    assert hashed != plain
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_jwt_create_and_decode() -> None:
    token = create_access_token(subject="user-123")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"


def test_jwt_expired_token_rejected() -> None:
    expired_token = create_access_token(
        subject="user-123",
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(UnauthorizedError, match="expired"):
        decode_access_token(expired_token)


def test_jwt_invalid_token_rejected() -> None:
    with pytest.raises(UnauthorizedError, match="Invalid"):
        decode_access_token("not.a.valid.jwt.token")
