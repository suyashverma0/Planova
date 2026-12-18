from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.security import create_access_token


def _register_sample_user(client: TestClient, email: str = "alex@planova.dev") -> dict:
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Alex Student",
            "timezone": "Asia/Kolkata",
            "daily_max_minutes": 240,
        },
    ).json()


def test_register_success(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Alex@Planova.dev",
            "password": "SecurePassword123!",
            "full_name": "Alex Student",
            "timezone": "Asia/Kolkata",
            "daily_max_minutes": 240,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "alex@planova.dev"
    assert data["full_name"] == "Alex Student"
    assert "password_hash" not in data
    assert "password" not in data


def test_register_duplicate_email_rejected(client: TestClient) -> None:
    _register_sample_user(client, "dup@planova.dev")
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "DUP@planova.dev",
            "password": "AnotherPassword123!",
            "full_name": "Duplicate User",
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


def test_register_invalid_email_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "SecurePassword123!",
            "full_name": "Bad Email",
        },
    )
    assert response.status_code == 422


def test_login_success(client: TestClient) -> None:
    _register_sample_user(client, "login@planova.dev")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "login@planova.dev", "password": "SecurePassword123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 20


def test_login_wrong_password_returns_generic_401(client: TestClient) -> None:
    _register_sample_user(client, "wrongpw@planova.dev")
    wrong_pw_res = client.post(
        "/api/v1/auth/login",
        json={"email": "wrongpw@planova.dev", "password": "WrongPassword!"},
    )
    unknown_email_res = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@planova.dev", "password": "WrongPassword!"},
    )
    assert wrong_pw_res.status_code == 401
    assert unknown_email_res.status_code == 401
    assert wrong_pw_res.json()["detail"] == unknown_email_res.json()["detail"]


def test_protected_users_me_success(client: TestClient) -> None:
    _register_sample_user(client, "me@planova.dev")
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "me@planova.dev", "password": "SecurePassword123!"},
    )
    token = login_res.json()["access_token"]

    me_res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    data = me_res.json()
    assert data["email"] == "me@planova.dev"
    assert "password_hash" not in data


def test_protected_users_me_missing_token_rejected(client: TestClient) -> None:
    res = client.get("/api/v1/users/me")
    assert res.status_code == 401


def test_protected_users_me_invalid_token_rejected(client: TestClient) -> None:
    res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert res.status_code == 401


def test_protected_users_me_expired_token_rejected(client: TestClient) -> None:
    user = _register_sample_user(client, "expired@planova.dev")
    expired_token = create_access_token(
        subject=user["id"],
        expires_delta=timedelta(seconds=-10),
    )
    res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res.status_code == 401
