from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Adaptive Tester",
            "timezone": "UTC",
            "daily_max_minutes": 240,
        },
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_adaptive_replan_detects_missed_preserves_completed_and_logs_versions(client: TestClient) -> None:
    headers = _auth_headers(client, "adapt_main@planova.dev")
    for d in range(7):
        client.post(
            "/api/v1/availability",
            json={"day_of_week": d, "start_time": "09:00:00", "end_time": "12:00:00"},
            headers=headers,
        )

    goal = client.post("/api/v1/goals", json={"title": "Adaptive Goal"}, headers=headers).json()
    t1 = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Past Done Task", "estimated_minutes": 60, "priority": 5},
        headers=headers,
    ).json()
    t2 = client.post(
        f"/api/v1/goals/{goal['id']}/tasks",
        json={"title": "Past Missed Task", "estimated_minutes": 60, "priority": 4},
        headers=headers,
    ).json()

    # Generate v1 starting 2 days ago so both sessions are in the past relative to now
    two_days_ago = (datetime.now(UTC).date() - timedelta(days=2)).isoformat()
    v1 = client.post(
        "/api/v1/schedules/generate",
        json={"horizon_days": 5, "start_date": two_days_ago},
        headers=headers,
    ).json()
    assert v1["active_version"]["version_number"] == 1
    by_task = {i["task_id"]: i for i in v1["items"]}

    # Mark t1 completed via progress API; leave t2 scheduled in the past (missed!)
    client.post(
        "/api/v1/progress",
        json={
            "task_id": t1["id"],
            "schedule_item_id": by_task[t1["id"]]["id"],
            "event_type": "completed",
            "actual_minutes": 55,
        },
        headers=headers,
    )

    # Trigger adaptive replan starting today
    today_str = datetime.now(UTC).date().isoformat()
    v2 = client.post(
        "/api/v1/schedules/adapt",
        json={"horizon_days": 5, "start_date": today_str},
        headers=headers,
    )
    assert v2.status_code == 200
    data = v2.json()
    assert data["active_version"]["version_number"] == 2
    assert data["active_version"]["trigger_reason"] == "adaptive_replan"
    assert data["active_version"]["diff_payload"]["missed_count"] == 1
    assert data["active_version"]["diff_payload"]["missed_tasks"][0]["task_id"] == t2["id"]
    assert "Adapted for 1 missed session(s)" in data["active_version"]["change_summary"]

    # Completed t1 session preserved, missed t2 moved to >= today
    v2_by_task = {i["task_id"]: i for i in data["items"]}
    assert v2_by_task[t1["id"]]["status"] == "completed"
    assert v2_by_task[t1["id"]]["start_datetime"] == by_task[t1["id"]]["start_datetime"]
    assert v2_by_task[t2["id"]]["start_datetime"] >= today_str

    # Version history lists v2 then v1
    versions = client.get("/api/v1/schedules/versions", headers=headers)
    assert versions.status_code == 200
    assert versions.json()["total"] == 2
    assert [v["version_number"] for v in versions.json()["items"]] == [2, 1]


def test_adaptive_endpoints_require_auth_and_isolate_users(client: TestClient) -> None:
    assert client.get("/api/v1/schedules/versions").status_code == 401
    assert client.post("/api/v1/schedules/adapt", json={"horizon_days": 7}).status_code == 401

    user_b = _auth_headers(client, "adapt_b@planova.dev")
    versions_b = client.get("/api/v1/schedules/versions", headers=user_b)
    assert versions_b.status_code == 200
    assert versions_b.json()["total"] == 0
