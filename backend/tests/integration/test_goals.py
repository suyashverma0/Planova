import uuid

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Goal Tester",
            "timezone": "Asia/Kolkata",
            "daily_max_minutes": 240,
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_goal(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    payload = {
        "title": "Master Python & Data Structures",
        "description": "Complete core Python and DSA practice problems.",
        "category": "learning",
        "priority": "high",
        "status": "not_started",
        "start_date": "2026-12-10",
        "target_deadline": "2027-02-10",
        **overrides,
    }
    res = client.post("/api/v1/goals", json=payload, headers=headers)
    assert res.status_code == 201
    return res.json()


def test_create_goal_success(client: TestClient) -> None:
    headers = _auth_headers(client, "create_goal@planova.dev")
    goal = _create_goal(client, headers)

    assert goal["title"] == "Master Python & Data Structures"
    assert goal["priority"] == "high"
    assert goal["status"] == "not_started"
    assert goal["start_date"] == "2026-12-10"
    assert goal["target_deadline"] == "2027-02-10"
    assert "id" in goal


def test_list_and_filter_goals(client: TestClient) -> None:
    headers = _auth_headers(client, "list_goal@planova.dev")
    _create_goal(client, headers, title="NIMCET Math Prep", status="in_progress", category="academic")
    _create_goal(client, headers, title="Build Portfolio", status="not_started", category="career")

    all_res = client.get("/api/v1/goals", headers=headers)
    assert all_res.status_code == 200
    assert all_res.json()["total"] == 2

    filtered_res = client.get("/api/v1/goals?status=in_progress", headers=headers)
    assert filtered_res.status_code == 200
    assert filtered_res.json()["total"] == 1
    assert filtered_res.json()["items"][0]["title"] == "NIMCET Math Prep"

    search_res = client.get("/api/v1/goals?search=portfolio", headers=headers)
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["title"] == "Build Portfolio"


def test_get_update_and_delete_goal(client: TestClient) -> None:
    headers = _auth_headers(client, "crud_goal@planova.dev")
    created = _create_goal(client, headers)
    goal_id = created["id"]

    get_res = client.get(f"/api/v1/goals/{goal_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == goal_id

    patch_res = client.patch(
        f"/api/v1/goals/{goal_id}",
        json={"status": "in_progress", "priority": "medium", "title": "Updated Goal Title"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "in_progress"
    assert patch_res.json()["priority"] == "medium"
    assert patch_res.json()["title"] == "Updated Goal Title"

    del_res = client.delete(f"/api/v1/goals/{goal_id}", headers=headers)
    assert del_res.status_code == 204

    after_del = client.get(f"/api/v1/goals/{goal_id}", headers=headers)
    assert after_del.status_code == 404


def test_goals_require_authentication(client: TestClient) -> None:
    fake_id = str(uuid.uuid4())
    assert client.post("/api/v1/goals", json={"title": "Unauth"}).status_code == 401
    assert client.get("/api/v1/goals").status_code == 401
    assert client.get(f"/api/v1/goals/{fake_id}").status_code == 401
    assert client.patch(f"/api/v1/goals/{fake_id}", json={"title": "X"}).status_code == 401
    assert client.delete(f"/api/v1/goals/{fake_id}").status_code == 401


def test_cross_user_goal_isolation(client: TestClient) -> None:
    user_a_headers = _auth_headers(client, "user_a@planova.dev")
    user_b_headers = _auth_headers(client, "user_b@planova.dev")

    goal_a = _create_goal(client, user_a_headers, title="User A Secret Goal")
    goal_id = goal_a["id"]

    # User B should not see User A's goal in list
    list_b = client.get("/api/v1/goals", headers=user_b_headers)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # User B cannot get, update, or delete User A's goal
    assert client.get(f"/api/v1/goals/{goal_id}", headers=user_b_headers).status_code == 403
    assert (
        client.patch(f"/api/v1/goals/{goal_id}", json={"title": "Hacked"}, headers=user_b_headers).status_code
        == 403
    )
    assert client.delete(f"/api/v1/goals/{goal_id}", headers=user_b_headers).status_code == 403


def test_nonexistent_goal_returns_404(client: TestClient) -> None:
    headers = _auth_headers(client, "missing_goal@planova.dev")
    missing_id = str(uuid.uuid4())
    assert client.get(f"/api/v1/goals/{missing_id}", headers=headers).status_code == 404
    assert client.patch(f"/api/v1/goals/{missing_id}", json={"title": "X"}, headers=headers).status_code == 404
    assert client.delete(f"/api/v1/goals/{missing_id}", headers=headers).status_code == 404


def test_invalid_goal_payload_and_dates_rejected(client: TestClient) -> None:
    headers = _auth_headers(client, "invalid_goal@planova.dev")

    # Blank title
    assert client.post("/api/v1/goals", json={"title": "   "}, headers=headers).status_code == 422

    # Invalid status and priority
    assert (
        client.post("/api/v1/goals", json={"title": "Valid", "status": "bogus"}, headers=headers).status_code
        == 422
    )
    assert (
        client.post("/api/v1/goals", json={"title": "Valid", "priority": "urgent"}, headers=headers).status_code
        == 422
    )

    # Start date after target deadline on create
    assert (
        client.post(
            "/api/v1/goals",
            json={
                "title": "Bad Dates",
                "start_date": "2027-03-01",
                "target_deadline": "2027-02-01",
            },
            headers=headers,
        ).status_code
        == 422
    )

    # Partial update making start_date > existing target_deadline
    created = _create_goal(client, headers, start_date="2027-01-01", target_deadline="2027-02-01")
    partial_bad = client.patch(
        f"/api/v1/goals/{created['id']}",
        json={"start_date": "2027-03-01"},
        headers=headers,
    )
    assert partial_bad.status_code == 422
