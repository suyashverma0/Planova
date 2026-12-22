from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "AI Approver",
            "timezone": "Asia/Kolkata",
            "daily_max_minutes": 240,
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _valid_approve_payload() -> dict:
    return {
        "goal": {
            "title": "Master FastAPI & PostgreSQL",
            "description": "Build production backend services",
            "category": "learning",
            "priority": "high",
            "start_date": "2026-12-22",
            "target_deadline": "2027-02-01",
        },
        "milestones": [
            {
                "client_id": "m1",
                "title": "SQLAlchemy & Migrations",
                "description": "Models and Alembic",
                "position": 0,
                "start_date": "2026-12-22",
                "target_date": "2027-01-10",
            },
            {
                "client_id": "m2",
                "title": "API Routes & Testing",
                "description": "FastAPI endpoints and pytest",
                "position": 1,
                "start_date": "2027-01-11",
                "target_date": "2027-02-01",
            },
        ],
        "tasks": [
            {
                "client_id": "t1",
                "milestone_client_id": "m1",
                "title": "Design relational schema",
                "estimated_minutes": 90,
                "priority": 5,
                "position": 0,
                "start_date": "2026-12-22",
                "due_date": "2026-12-28",
                "depends_on_client_ids": [],
            },
            {
                "client_id": "t2",
                "milestone_client_id": "m2",
                "title": "Write integration test suite",
                "estimated_minutes": 120,
                "priority": 4,
                "position": 0,
                "start_date": "2027-01-12",
                "due_date": "2027-01-25",
                "depends_on_client_ids": ["t1"],
            },
        ],
    }


def test_approve_goal_persists_atomically_and_isolates_users(client: TestClient) -> None:
    unauth = client.post("/api/v1/ai/goals/approve", json=_valid_approve_payload())
    assert unauth.status_code == 401

    headers_a = _auth_headers(client, "ai_owner_a@planova.dev")
    headers_b = _auth_headers(client, "ai_owner_b@planova.dev")

    res = client.post("/api/v1/ai/goals/approve", headers=headers_a, json=_valid_approve_payload())
    assert res.status_code == 201
    body = res.json()
    assert body["duplicate_prevented"] is False
    assert body["dependency_count"] == 1
    assert body["goal"]["title"] == "Master FastAPI & PostgreSQL"
    assert len(body["milestones"]) == 2
    assert len(body["tasks"]) == 2

    t1, t2 = body["tasks"][0], body["tasks"][1]
    assert t2["predecessor_ids"] == [t1["id"]]
    assert t2["is_blocked"] is True

    goal_id = body["goal"]["id"]
    # Owner A can read goal and tasks; Owner B gets 403
    assert client.get(f"/api/v1/goals/{goal_id}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/goals/{goal_id}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/goals/{goal_id}/tasks", headers=headers_b).status_code == 403


def test_approve_goal_rejects_invalid_drafts_references_and_cycles(client: TestClient) -> None:
    headers = _auth_headers(client, "ai_invalid@planova.dev")

    # Empty tasks rejected
    empty_tasks = _valid_approve_payload()
    empty_tasks["tasks"] = []
    assert client.post("/api/v1/ai/goals/approve", headers=headers, json=empty_tasks).status_code == 422

    # Unknown milestone reference rejected
    bad_milestone = _valid_approve_payload()
    bad_milestone["tasks"][0]["milestone_client_id"] = "m999"
    assert client.post("/api/v1/ai/goals/approve", headers=headers, json=bad_milestone).status_code == 422

    # Unknown predecessor reference rejected
    bad_dep = _valid_approve_payload()
    bad_dep["tasks"][1]["depends_on_client_ids"] = ["t999"]
    assert client.post("/api/v1/ai/goals/approve", headers=headers, json=bad_dep).status_code == 422

    # Circular dependency rejected with 409
    cyclic = _valid_approve_payload()
    cyclic["tasks"][0]["depends_on_client_ids"] = ["t2"]
    cycle_res = client.post("/api/v1/ai/goals/approve", headers=headers, json=cyclic)
    assert cycle_res.status_code == 409
    assert cycle_res.json()["code"] == "dependency_cycle"


def test_approve_goal_rolls_back_entire_transaction_on_mid_failure(client: TestClient) -> None:
    headers = _auth_headers(client, "ai_rollback@planova.dev")

    # Milestone 2 target_date is after parent goal target_deadline -> milestone_service raises 422
    bad_plan = _valid_approve_payload()
    bad_plan["milestones"][1]["target_date"] = "2027-03-15"

    res = client.post("/api/v1/ai/goals/approve", headers=headers, json=bad_plan)
    assert res.status_code == 422

    # Verify the Goal itself was rolled back (0 goals persisted)
    goals_list = client.get("/api/v1/goals", headers=headers)
    assert goals_list.status_code == 200
    assert goals_list.json()["total"] == 0


def test_approve_goal_prevents_duplicate_submission_per_user(client: TestClient) -> None:
    headers_a = _auth_headers(client, "ai_dup_a@planova.dev")
    headers_b = _auth_headers(client, "ai_dup_b@planova.dev")

    payload = _valid_approve_payload()
    first = client.post(
        "/api/v1/ai/goals/approve",
        headers={**headers_a, "Idempotency-Key": "approve-key-123"},
        json=payload,
    )
    assert first.status_code == 201
    assert first.json()["duplicate_prevented"] is False

    # Same user + same idempotency key returns cached response without creating a second goal
    second = client.post(
        "/api/v1/ai/goals/approve",
        headers={**headers_a, "Idempotency-Key": "approve-key-123"},
        json=payload,
    )
    assert second.status_code == 201
    assert second.json()["duplicate_prevented"] is True
    assert second.json()["goal"]["id"] == first.json()["goal"]["id"]
    assert client.get("/api/v1/goals", headers=headers_a).json()["total"] == 1

    # Different user with the same key still creates their own goal cleanly
    other = client.post(
        "/api/v1/ai/goals/approve",
        headers={**headers_b, "Idempotency-Key": "approve-key-123"},
        json=payload,
    )
    assert other.status_code == 201
    assert other.json()["duplicate_prevented"] is False
    assert other.json()["goal"]["id"] != first.json()["goal"]["id"]
