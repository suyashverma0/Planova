import uuid

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Schedule Tester",
            "timezone": "UTC",
            "daily_max_minutes": 180,
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def _seed_availability(client: TestClient, headers: dict[str, str]) -> None:
    for day in range(7):
        res = client.post(
            "/api/v1/availability",
            json={
                "day_of_week": day,
                "start_time": "09:00:00",
                "end_time": "12:00:00",
                "is_recurring": True,
                "is_blocked": False,
                "label": "Morning Focus",
            },
            headers=headers,
        )
        assert res.status_code == 201


def test_generate_persist_active_and_versioning(client: TestClient) -> None:
    headers = _auth_headers(client, "sched_gen@planova.dev")

    # Initially empty
    empty_res = client.get("/api/v1/schedules/active", headers=headers)
    assert empty_res.status_code == 200
    assert empty_res.json()["items"] == []
    assert empty_res.json()["solver_status"] == "empty"

    _seed_availability(client, headers)

    goal = client.post(
        "/api/v1/goals",
        json={"title": "NIMCET Prep"},
        headers=headers,
    ).json()

    t1 = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Read Algebra", "estimated_minutes": 60, "priority": 5},
        headers=headers,
    ).json()
    t2 = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Practice Algebra", "estimated_minutes": 60, "priority": 4},
        headers=headers,
    ).json()
    client.post(
        f"/api/v1/tasks/{t2['id']}/dependencies",
        json={"predecessor_task_id": t1["id"]},
        headers=headers,
    )

    gen_res = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 3, "start_date": "2026-12-21", "require_all_tasks": True},
        headers=headers,
    )
    assert gen_res.status_code == 200
    data = gen_res.json()
    assert data["active_version"]["version_number"] == 1
    assert len(data["items"]) == 2
    assert data["unscheduled"] == []

    by_task = {item["task_id"]: item for item in data["items"]}
    assert by_task[t1["id"]]["end_datetime"] <= by_task[t2["id"]]["start_datetime"]

    # Persisted on GET /schedules/active
    active_res = client.get("/api/v1/schedules/active", headers=headers)
    assert active_res.status_code == 200
    assert len(active_res.json()["items"]) == 2

    # Regenerating creates version 2
    regen_res = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 3, "start_date": "2026-12-21"},
        headers=headers,
    )
    assert regen_res.status_code == 200
    assert regen_res.json()["active_version"]["version_number"] == 2


def test_reschedule_lock_and_overlap_rejection(client: TestClient) -> None:
    headers = _auth_headers(client, "sched_item@planova.dev")
    _seed_availability(client, headers)

    goal = client.post("/api/v1/goals", json={"title": "Study Plan"}, headers=headers).json()
    client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Task 1", "estimated_minutes": 60, "priority": 4},
        headers=headers,
    )
    client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Task 2", "estimated_minutes": 60, "priority": 3},
        headers=headers,
    )

    gen = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 2, "start_date": "2026-12-21"},
        headers=headers,
    ).json()
    item1, item2 = gen["items"][0], gen["items"][1]

    # Lock item1
    lock_res = client.patch(
        f"/api/v1/schedules/items/{item1['id']}",
        json={"is_locked": True},
        headers=headers,
    )
    assert lock_res.status_code == 200
    assert lock_res.json()["is_locked"] is True

    # Attempt to move item2 to overlap item1 -> 409 conflict
    overlap_res = client.patch(
        f"/api/v1/schedules/items/{item2['id']}",
        json={
            "start_datetime": item1["start_datetime"],
            "end_datetime": item1["end_datetime"],
        },
        headers=headers,
    )
    assert overlap_res.status_code == 409
    assert overlap_res.json()["code"] == "conflict"

    # Regenerating preserves locked item1 slot
    regen = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 2, "start_date": "2026-12-21"},
        headers=headers,
    ).json()
    locked_after = [i for i in regen["items"] if i["task_id"] == item1["task_id"]][0]
    assert locked_after["is_locked"] is True
    assert locked_after["start_datetime"] == item1["start_datetime"]


def test_infeasible_schedule_returns_422_without_saving(client: TestClient) -> None:
    headers = _auth_headers(client, "sched_inf@planova.dev")
    goal = client.post("/api/v1/goals", json={"title": "No Avail"}, headers=headers).json()
    client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Task A", "estimated_minutes": 60},
        headers=headers,
    )

    res = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 3, "start_date": "2026-12-21"},
        headers=headers,
    )
    assert res.status_code == 422
    body = res.json()
    assert body["code"] == "schedule_infeasible"
    assert len(body["details"]["unscheduled"]) == 1


def test_schedule_auth_and_cross_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "sched_a@planova.dev")
    user_b = _auth_headers(client, "sched_b@planova.dev")

    assert client.get("/api/v1/schedules/active").status_code == 401
    assert client.post("/api/v1/schedules/generate", json={"horizon_days": 3}).status_code == 401

    _seed_availability(client, user_a)
    goal_a = client.post("/api/v1/goals", json={"title": "A Goal"}, headers=user_a).json()
    client.post(
        f"/api/v1/goals/{goal_a['id']}/tasks",
        json={"title": "A Task", "estimated_minutes": 60},
        headers=user_a,
    )
    gen_a = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 2, "start_date": "2026-12-21"},
        headers=user_a,
    ).json()
    item_a_id = gen_a["items"][0]["id"]

    # User B cannot see or mutate User A's schedule item
    assert client.get("/api/v1/schedules/active", headers=user_b).json()["items"] == []
    assert (
        client.patch(
            f"/api/v1/schedules/items/{item_a_id}",
            json={"is_locked": True},
            headers=user_b,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/schedules/items/{uuid.uuid4()}",
            json={"is_locked": True},
            headers=user_a,
        ).status_code
        == 404
    )
