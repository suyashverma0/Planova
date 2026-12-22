import uuid

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Progress Tester",
            "timezone": "UTC",
            "daily_max_minutes": 240,
        },
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_goal_and_task(client: TestClient, headers: dict[str, str], title: str = "Task 1") -> tuple[dict, dict]:
    goal = client.post("/api/v1/goals", json={"title": "Goal 1"}, headers=headers).json()
    task = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": title, "estimated_minutes": 60, "priority": 4},
        headers=headers,
    ).json()
    return goal, task


def test_partial_completed_skipped_and_history_preservation(client: TestClient) -> None:
    headers = _auth_headers(client, "prog_flow@planova.dev")
    goal, task = _create_goal_and_task(client, headers, "Study Calculus")

    # 1. Partial progress moves not_started -> in_progress
    p1 = client.post(
        "/api/v1/progress",
        json={
            "task_id": task["id"],
            "event_type": "partial",
            "actual_minutes": 30,
            "completion_percentage": 50,
            "notes": "Finished limits",
        },
        headers=headers,
    )
    assert p1.status_code == 201
    assert p1.json()["task_status"] == "in_progress"

    # 2. Skipped progress leaves task as in_progress (never marks completed/cancelled)
    p2 = client.post(
        "/api/v1/progress",
        json={
            "task_id": task["id"],
            "event_type": "skipped",
            "actual_minutes": 0,
            "notes": "Tired today",
        },
        headers=headers,
    )
    assert p2.status_code == 201
    assert p2.json()["task_status"] == "in_progress"

    # 3. Completed progress marks task completed
    p3 = client.post(
        "/api/v1/progress",
        json={
            "task_id": task["id"],
            "event_type": "completed",
            "actual_minutes": 45,
        },
        headers=headers,
    )
    assert p3.status_code == 201
    assert p3.json()["task_status"] == "completed"
    assert p3.json()["completion_percentage"] == 100

    # 4. Repeated completed request preserves all historical records
    p4 = client.post(
        "/api/v1/progress",
        json={
            "task_id": task["id"],
            "event_type": "completed",
            "actual_minutes": 15,
            "notes": "Extra review",
        },
        headers=headers,
    )
    assert p4.status_code == 201

    history = client.get(f"/api/v1/progress?goal_id={goal['id']}", headers=headers)
    assert history.status_code == 200
    assert history.json()["total"] == 4


def test_progress_atomic_rollback_on_blocked_task(client: TestClient) -> None:
    headers = _auth_headers(client, "prog_block@planova.dev")
    goal = client.post("/api/v1/goals", json={"title": "Dep Goal"}, headers=headers).json()
    pred = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Predecessor"},
        headers=headers,
    ).json()
    succ = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Successor"},
        headers=headers,
    ).json()
    client.post(
        f"/api/v1/tasks/{succ['id']}/dependencies",
        json={"predecessor_task_id": pred["id"]},
        headers=headers,
    )

    # Attempting to complete blocked successor must fail with 409 task_blocked and save 0 records
    res = client.post(
        "/api/v1/progress",
        json={
            "task_id": succ["id"],
            "event_type": "completed",
            "actual_minutes": 60,
        },
        headers=headers,
    )
    assert res.status_code == 409
    assert res.json()["code"] == "task_blocked"

    history = client.get(f"/api/v1/progress?task_id={succ['id']}", headers=headers)
    assert history.json()["total"] == 0


def test_progress_syncs_locked_and_rejects_cancelled_schedule_item(client: TestClient) -> None:
    headers = _auth_headers(client, "prog_sched@planova.dev")
    for d in range(7):
        client.post(
            "/api/v1/availability",
            json={"day_of_week": d, "start_time": "09:00:00", "end_time": "12:00:00"},
            headers=headers,
        )
    goal, task = _create_goal_and_task(client, headers, "Scheduled Task")
    gen = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 2, "start_date": "2026-12-21"},
        headers=headers,
    ).json()
    item_id = gen["items"][0]["id"]

    # Lock item -> progress still allowed
    client.patch(f"/api/v1/schedules/items/{item_id}", json={"is_locked": True}, headers=headers)
    ok_res = client.post(
        "/api/v1/progress",
        json={
            "task_id": task["id"],
            "schedule_item_id": item_id,
            "event_type": "completed",
            "actual_minutes": 55,
        },
        headers=headers,
    )
    assert ok_res.status_code == 201
    active = client.get("/api/v1/schedules/active", headers=headers).json()
    assert active["items"][0]["status"] == "completed"
    assert active["items"][0]["is_locked"] is True

    # Cancel schedule item -> progress rejected with 409
    client.patch(f"/api/v1/schedules/items/{item_id}", json={"status": "cancelled"}, headers=headers)
    bad_res = client.post(
        "/api/v1/progress",
        json={
            "task_id": task["id"],
            "schedule_item_id": item_id,
            "event_type": "partial",
            "actual_minutes": 10,
        },
        headers=headers,
    )
    assert bad_res.status_code == 409
    assert bad_res.json()["code"] == "schedule_item_cancelled"


def test_progress_auth_and_cross_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "prog_a@planova.dev")
    user_b = _auth_headers(client, "prog_b@planova.dev")

    _, task_a = _create_goal_and_task(client, user_a)

    assert client.get("/api/v1/progress").status_code == 401
    assert (
        client.post(
            "/api/v1/progress",
            json={"task_id": task_a["id"], "event_type": "completed", "actual_minutes": 30},
        ).status_code
        == 401
    )

    assert (
        client.post(
            "/api/v1/progress",
            json={"task_id": task_a["id"], "event_type": "completed", "actual_minutes": 30},
            headers=user_b,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/progress",
            json={"task_id": str(uuid.uuid4()), "event_type": "completed", "actual_minutes": 30},
            headers=user_a,
        ).status_code
        == 404
    )
