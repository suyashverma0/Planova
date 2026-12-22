import uuid

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Availability Tester",
            "timezone": "Asia/Kolkata",
            "daily_max_minutes": 240,
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def test_availability_crud_and_adjacent_slots(client: TestClient) -> None:
    headers = _auth_headers(client, "avail_crud@planova.dev")

    res1 = client.post(
        "/api/v1/availability",
        json={
            "day_of_week": 0,
            "start_time": "09:00:00",
            "end_time": "11:00:00",
            "is_recurring": True,
            "is_blocked": False,
            "label": "Morning Study",
        },
        headers=headers,
    )
    assert res1.status_code == 201
    slot1 = res1.json()
    assert slot1["label"] == "Morning Study"

    # Adjacent slot is allowed
    res2 = client.post(
        "/api/v1/availability",
        json={
            "day_of_week": 0,
            "start_time": "11:00:00",
            "end_time": "13:00:00",
            "is_recurring": True,
            "is_blocked": False,
            "label": "Midday Study",
        },
        headers=headers,
    )
    assert res2.status_code == 201

    # One-off blocked slot
    res3 = client.post(
        "/api/v1/availability",
        json={
            "specific_date": "2026-12-21",
            "start_time": "10:00:00",
            "end_time": "12:00:00",
            "is_recurring": False,
            "is_blocked": True,
            "label": "College Exam",
        },
        headers=headers,
    )
    assert res3.status_code == 201

    list_res = client.get("/api/v1/availability", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 3

    patch_res = client.patch(
        f"/api/v1/availability/{slot1['id']}",
        json={"label": "Deep Work", "end_time": "10:30:00"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["label"] == "Deep Work"
    assert patch_res.json()["end_time"] == "10:30:00"

    assert client.delete(f"/api/v1/availability/{slot1['id']}", headers=headers).status_code == 204
    assert client.get("/api/v1/availability", headers=headers).json()["total"] == 2


def test_overlapping_slots_rejected(client: TestClient) -> None:
    headers = _auth_headers(client, "avail_overlap@planova.dev")

    s1 = client.post(
        "/api/v1/availability",
        json={
            "day_of_week": 2,
            "start_time": "18:00:00",
            "end_time": "20:00:00",
            "is_recurring": True,
            "is_blocked": False,
        },
        headers=headers,
    )
    assert s1.status_code == 201

    overlap = client.post(
        "/api/v1/availability",
        json={
            "day_of_week": 2,
            "start_time": "19:00:00",
            "end_time": "21:00:00",
            "is_recurring": True,
            "is_blocked": False,
        },
        headers=headers,
    )
    assert overlap.status_code == 409
    assert overlap.json()["code"] == "conflict"

    # Blocked commitment on the same weekday/time IS allowed
    blocked = client.post(
        "/api/v1/availability",
        json={
            "day_of_week": 2,
            "start_time": "18:30:00",
            "end_time": "19:30:00",
            "is_recurring": True,
            "is_blocked": True,
            "label": "Team Call",
        },
        headers=headers,
    )
    assert blocked.status_code == 201


def test_invalid_availability_configs_rejected(client: TestClient) -> None:
    headers = _auth_headers(client, "avail_invalid@planova.dev")

    assert (
        client.post(
            "/api/v1/availability",
            json={"day_of_week": 1, "start_time": "18:00:00", "end_time": "17:00:00"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/availability",
            json={"day_of_week": 7, "start_time": "09:00:00", "end_time": "10:00:00"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/availability",
            json={"is_recurring": True, "start_time": "09:00:00", "end_time": "10:00:00"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/availability",
            json={"is_recurring": False, "start_time": "09:00:00", "end_time": "10:00:00"},
            headers=headers,
        ).status_code
        == 422
    )


def test_availability_auth_and_cross_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "avail_a@planova.dev")
    user_b = _auth_headers(client, "avail_b@planova.dev")

    slot_a = client.post(
        "/api/v1/availability",
        json={"day_of_week": 4, "start_time": "08:00:00", "end_time": "10:00:00"},
        headers=user_a,
    ).json()

    assert client.get("/api/v1/availability").status_code == 401
    assert (
        client.post(
            "/api/v1/availability",
            json={"day_of_week": 0, "start_time": "08:00:00", "end_time": "10:00:00"},
        ).status_code
        == 401
    )

    assert client.get("/api/v1/availability", headers=user_b).json()["total"] == 0
    assert (
        client.patch(
            f"/api/v1/availability/{slot_a['id']}",
            json={"label": "Hacked"},
            headers=user_b,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/availability/{slot_a['id']}", headers=user_b).status_code == 403

    missing_id = str(uuid.uuid4())
    assert client.delete(f"/api/v1/availability/{missing_id}", headers=user_a).status_code == 404
