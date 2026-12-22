from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str, timezone: str = "UTC") -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Analytics Tester",
            "timezone": timezone,
            "daily_max_minutes": 240,
        },
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_analytics_zero_data_and_overview_rules(client: TestClient) -> None:
    headers = _auth_headers(client, "analytics_main@planova.dev")

    # Zero-data baseline without division errors
    empty_ov = client.get("/api/v1/analytics/overview", headers=headers)
    assert empty_ov.status_code == 200
    assert empty_ov.json()["tasks"]["completion_percentage"] == 0
    assert empty_ov.json()["schedule_adherence_percentage"] == 0

    empty_prod = client.get("/api/v1/analytics/productivity?days=7", headers=headers)
    assert empty_prod.status_code == 200
    assert len(empty_prod.json()["series"]) == 7

    # Create active goal + completed goal
    active_goal = client.post("/api/v1/goals", json={"title": "Active Goal"}, headers=headers).json()
    completed_goal = client.post(
        "/api/v1/goals",
        json={"title": "Done Goal", "status": "completed"},
        headers=headers,
    ).json()

    yesterday = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()

    # Overdue active task
    t_overdue = client.post(
        f"/api/v1/goals/{active_goal['id']}/tasks",
        json={"title": "Overdue Task", "due_date": yesterday, "priority": 5},
        headers=headers,
    ).json()
    # Cancelled task with past due date (excluded from overdue & denominator)
    client.post(
        f"/api/v1/goals/{active_goal['id']}/tasks",
        json={"title": "Cancelled Task", "due_date": yesterday, "status": "cancelled"},
        headers=headers,
    )
    # Task inside completed goal with past due date (must NOT be counted overdue)
    client.post(
        f"/api/v1/goals/{completed_goal['id']}/tasks",
        json={"title": "Old Done Goal Task", "due_date": yesterday, "status": "not_started"},
        headers=headers,
    )
    # Completed task via progress API
    t_done = client.post(
        f"/api/v1/goals/{active_goal['id']}/tasks",
        json={"title": "Finished Task", "estimated_minutes": 60},
        headers=headers,
    ).json()
    client.post(
        "/api/v1/progress",
        json={"task_id": t_done["id"], "event_type": "completed", "actual_minutes": 45},
        headers=headers,
    )

    ov = client.get("/api/v1/analytics/overview", headers=headers).json()
    assert ov["goals"]["total"] == 2
    assert ov["goals"]["completed"] == 1
    assert ov["tasks"]["total"] == 4
    assert ov["tasks"]["cancelled"] == 1
    assert ov["tasks"]["active"] == 3
    assert ov["tasks"]["completed"] == 1
    assert ov["tasks"]["overdue"] == 1
    assert ov["overdue_tasks"][0]["id"] == t_overdue["id"]
    assert ov["total_actual_minutes"] == 45

    prod30 = client.get("/api/v1/analytics/productivity?days=30", headers=headers)
    assert prod30.status_code == 200
    assert len(prod30.json()["series"]) == 30
    assert prod30.json()["total_actual_minutes"] == 45


def test_analytics_auth_and_cross_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "analytics_a@planova.dev")
    user_b = _auth_headers(client, "analytics_b@planova.dev")

    assert client.get("/api/v1/analytics/overview").status_code == 401
    assert client.get("/api/v1/analytics/productivity").status_code == 401

    goal_a = client.post("/api/v1/goals", json={"title": "A Goal"}, headers=user_a).json()
    task_a = client.post(
        f"/api/v1/goals/{goal_a['id']}/tasks",
        json={"title": "A Task"},
        headers=user_a,
    ).json()
    client.post(
        "/api/v1/progress",
        json={"task_id": task_a["id"], "event_type": "completed", "actual_minutes": 90},
        headers=user_a,
    )

    # User B's analytics remain completely isolated
    ov_b = client.get("/api/v1/analytics/overview", headers=user_b).json()
    assert ov_b["goals"]["total"] == 0
    assert ov_b["tasks"]["total"] == 0
    assert ov_b["total_actual_minutes"] == 0

    # Invalid days query param rejected
    assert client.get("/api/v1/analytics/productivity?days=14", headers=user_a).status_code == 422
