import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session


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


# --- PATCH null-handling (Fix 2) -------------------------------------------------


@pytest.mark.parametrize("field", ["title", "category", "priority", "status"])
def test_patch_goal_rejects_explicit_null_for_non_nullable_fields(client: TestClient, field: str) -> None:
    headers = _auth_headers(client, f"goal_null_{field}@planova.dev")
    created = _create_goal(client, headers)

    res = client.patch(f"/api/v1/goals/{created['id']}", json={field: None}, headers=headers)

    assert res.status_code == 422
    assert field in res.json()["detail"][0]["loc"]
    # The goal must be left completely untouched
    after = client.get(f"/api/v1/goals/{created['id']}", headers=headers).json()
    assert after[field] == created[field]


def test_patch_goal_rejects_null_atomically_when_mixed_with_valid_fields(client: TestClient) -> None:
    headers = _auth_headers(client, "goal_null_mixed@planova.dev")
    created = _create_goal(client, headers)

    res = client.patch(
        f"/api/v1/goals/{created['id']}",
        json={"title": "Should Not Apply", "status": None},
        headers=headers,
    )

    assert res.status_code == 422
    after = client.get(f"/api/v1/goals/{created['id']}", headers=headers).json()
    assert after["title"] == created["title"]
    assert after["status"] == created["status"]


def test_patch_goal_omitted_fields_are_preserved(client: TestClient) -> None:
    headers = _auth_headers(client, "goal_omitted@planova.dev")
    created = _create_goal(client, headers)

    res = client.patch(f"/api/v1/goals/{created['id']}", json={"title": "Only Title Changed"}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "Only Title Changed"
    for field in ("description", "category", "priority", "status", "start_date", "target_deadline"):
        assert body[field] == created[field]

    # An empty PATCH body is still a valid no-op
    noop = client.patch(f"/api/v1/goals/{created['id']}", json={}, headers=headers)
    assert noop.status_code == 200
    assert noop.json()["title"] == "Only Title Changed"


def test_patch_goal_still_allows_null_for_nullable_fields(client: TestClient) -> None:
    headers = _auth_headers(client, "goal_nullable@planova.dev")
    created = _create_goal(client, headers)
    assert created["description"] is not None

    res = client.patch(
        f"/api/v1/goals/{created['id']}",
        json={"description": None, "start_date": None, "target_deadline": None},
        headers=headers,
    )

    assert res.status_code == 200
    body = res.json()
    assert body["description"] is None
    assert body["start_date"] is None
    assert body["target_deadline"] is None
    assert body["title"] == created["title"]


# --- GET /goals query efficiency (Fix 4) -----------------------------------------


@contextmanager
def _capture_sql(db_session: Session) -> Iterator[list[str]]:
    """Record every SQL statement sent to the test engine while the block runs."""
    engine = db_session.get_bind()
    statements: list[str] = []

    def _on_execute(_conn: object, _cursor: object, statement: str, *_args: object) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", _on_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", _on_execute)


def _create_goal_with_milestones(
    client: TestClient,
    headers: dict[str, str],
    title: str,
    milestone_statuses: list[str],
) -> dict:
    goal = _create_goal(client, headers, title=title)
    for position, milestone_status in enumerate(milestone_statuses):
        res = client.post(
            f"/api/v1/goals/{goal['id']}/milestones",
            json={"title": f"{title} / M{position}", "position": position, "status": milestone_status},
            headers=headers,
        )
        assert res.status_code == 201
    return goal


def test_list_goals_query_count_does_not_grow_with_number_of_goals(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client, "goal_query_count@planova.dev")
    statuses = ["completed", "not_started", "cancelled"]

    def list_goals_and_capture_sql() -> tuple[int, list[str]]:
        # Drop cached ORM state so this request starts cold, like a real one.
        # Without this, goals created earlier in the test would already have their
        # milestones loaded and any N+1 would be hidden.
        db_session.expire_all()
        with _capture_sql(db_session) as statements:
            res = client.get("/api/v1/goals", headers=headers)
        assert res.status_code == 200
        return res.json()["total"], list(statements)

    for i in range(2):
        _create_goal_with_milestones(client, headers, f"Small set {i}", statuses)
    total_small, sql_small = list_goals_and_capture_sql()

    for i in range(10):
        _create_goal_with_milestones(client, headers, f"Extra {i}", statuses)
    total_large, sql_large = list_goals_and_capture_sql()

    assert (total_small, total_large) == (2, 12)
    # Milestones are fetched with ONE query regardless of how many goals are listed
    assert len([s for s in sql_large if "FROM milestones" in s]) == 1
    # ...so the overall statement count is identical for 2 goals and for 12 goals
    assert len(sql_large) == len(sql_small)


def test_list_goals_progress_is_correct_for_multiple_goals_and_milestones(client: TestClient) -> None:
    headers = _auth_headers(client, "goal_progress_list@planova.dev")
    scenarios = {
        "No Milestones": ([], 0),
        "One Third": (["completed", "not_started", "in_progress"], 33),
        "Done And Cancelled": (["completed", "cancelled"], 100),  # cancelled excluded from the denominator
        "Only Cancelled": (["cancelled", "cancelled"], 0),
        # 1/8 = 12.5%: Python's round() is half-to-even, so the existing calculation yields 12
        "Half Even Rounding": (["completed"] + ["not_started"] * 7, 12),
    }
    for title, (milestone_statuses, _expected) in scenarios.items():
        _create_goal_with_milestones(client, headers, title, milestone_statuses)

    res = client.get("/api/v1/goals", headers=headers)

    assert res.status_code == 200
    body = res.json()
    assert set(body.keys()) == {"items", "total"}
    assert body["total"] == len(scenarios)
    progress_by_title = {item["title"]: item["progress_percentage"] for item in body["items"]}
    assert progress_by_title == {title: expected for title, (_statuses, expected) in scenarios.items()}
    # Response contract is unchanged
    assert set(body["items"][0].keys()) == {
        "id", "user_id", "title", "description", "category", "priority", "status",
        "start_date", "target_deadline", "progress_percentage", "created_at", "updated_at",
    }

    # Filters still compose correctly with the progress calculation
    filtered = client.get("/api/v1/goals", params={"search": "One Third"}, headers=headers).json()
    assert [(g["title"], g["progress_percentage"]) for g in filtered["items"]] == [("One Third", 33)]
