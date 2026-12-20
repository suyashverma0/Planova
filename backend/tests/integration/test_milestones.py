import uuid

import pytest
from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Milestone Tester",
            "timezone": "Asia/Kolkata",
            "daily_max_minutes": 240,
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123!"},
    )
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def _create_goal(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    payload = {
        "title": "NIMCET Preparation",
        "category": "academic",
        "priority": "high",
        "start_date": "2026-12-10",
        "target_deadline": "2027-05-01",
        **overrides,
    }
    res = client.post("/api/v1/goals", json=payload, headers=headers)
    assert res.status_code == 201
    return res.json()


def _create_milestone(
    client: TestClient,
    headers: dict[str, str],
    goal_id: str,
    **overrides: object,
) -> dict:
    payload = {
        "title": "Algebra & Calculus",
        "description": "Core syllabus modules",
        "start_date": "2026-12-15",
        "target_date": "2027-02-01",
        **overrides,
    }
    res = client.post(f"/api/v1/goals/{goal_id}/milestones", json=payload, headers=headers)
    assert res.status_code == 201
    return res.json()


def test_create_list_and_order_milestones(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_order@planova.dev")
    goal = _create_goal(client, headers)

    m1 = _create_milestone(client, headers, goal["id"], title="First Milestone")
    m2 = _create_milestone(client, headers, goal["id"], title="Second Milestone")
    m3 = _create_milestone(client, headers, goal["id"], title="Inserted Early", position=0)

    assert m1["position"] == 0
    assert m2["position"] == 1
    assert m3["position"] == 0

    list_res = client.get(f"/api/v1/goals/{goal['id']}/milestones", headers=headers)
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 3
    assert data["progress_percentage"] == 0
    assert [item["position"] for item in data["items"]] == [0, 0, 1]


def test_get_update_delete_milestone_and_progress(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_crud@planova.dev")
    goal = _create_goal(client, headers)

    m1 = _create_milestone(client, headers, goal["id"], title="Phase 1")
    m2 = _create_milestone(client, headers, goal["id"], title="Phase 2")
    m3 = _create_milestone(client, headers, goal["id"], title="Phase 3", status="cancelled")

    # Retrieve single milestone
    get_res = client.get(f"/api/v1/milestones/{m1['id']}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "Phase 1"

    # Complete m1 -> 1 of 2 active milestones = 50%
    patch_res = client.patch(
        f"/api/v1/milestones/{m1['id']}",
        json={"status": "completed", "title": "Phase 1 Done"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["completed_at"] is not None

    list_res = client.get(f"/api/v1/goals/{goal['id']}/milestones", headers=headers)
    assert list_res.json()["active_count"] == 2
    assert list_res.json()["completed_count"] == 1
    assert list_res.json()["progress_percentage"] == 50

    # Mark parent goal completed, then reopen m1 -> parent goal reverts to in_progress & completed_at clears
    client.patch(f"/api/v1/goals/{goal['id']}", json={"status": "completed"}, headers=headers)
    reopen_res = client.patch(
        f"/api/v1/milestones/{m1['id']}",
        json={"status": "in_progress"},
        headers=headers,
    )
    assert reopen_res.status_code == 200
    assert reopen_res.json()["completed_at"] is None

    goal_after = client.get(f"/api/v1/goals/{goal['id']}", headers=headers).json()
    assert goal_after["status"] == "in_progress"

    # Delete m2 & m3
    assert client.delete(f"/api/v1/milestones/{m2['id']}", headers=headers).status_code == 204
    assert client.delete(f"/api/v1/milestones/{m3['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/milestones/{m2['id']}", headers=headers).status_code == 404


def test_milestone_invalid_data_and_date_ranges(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_invalid@planova.dev")
    goal = _create_goal(
        client,
        headers,
        start_date="2026-12-10",
        target_deadline="2027-02-01",
    )

    # Blank title
    assert (
        client.post(f"/api/v1/goals/{goal['id']}/milestones", json={"title": "  "}, headers=headers).status_code
        == 422
    )
    # Invalid status
    assert (
        client.post(
            f"/api/v1/goals/{goal['id']}/milestones",
            json={"title": "Bad", "status": "unknown"},
            headers=headers,
        ).status_code
        == 422
    )
    # Start date before parent goal start_date
    assert (
        client.post(
            f"/api/v1/goals/{goal['id']}/milestones",
            json={"title": "Too Early", "start_date": "2026-12-01"},
            headers=headers,
        ).status_code
        == 422
    )
    # Target date after parent goal target_deadline
    assert (
        client.post(
            f"/api/v1/goals/{goal['id']}/milestones",
            json={"title": "Too Late", "target_date": "2027-03-01"},
            headers=headers,
        ).status_code
        == 422
    )
    # Milestone start_date > target_date
    assert (
        client.post(
            f"/api/v1/goals/{goal['id']}/milestones",
            json={"title": "Inverted", "start_date": "2027-01-20", "target_date": "2027-01-10"},
            headers=headers,
        ).status_code
        == 422
    )


def test_milestone_auth_and_cross_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "ms_a@planova.dev")
    user_b = _auth_headers(client, "ms_b@planova.dev")

    goal_a = _create_goal(client, user_a)
    ms_a = _create_milestone(client, user_a, goal_a["id"])

    # Unauthenticated
    assert client.get(f"/api/v1/goals/{goal_a['id']}/milestones").status_code == 401
    assert client.post(f"/api/v1/goals/{goal_a['id']}/milestones", json={"title": "X"}).status_code == 401
    assert client.get(f"/api/v1/milestones/{ms_a['id']}").status_code == 401
    assert client.patch(f"/api/v1/milestones/{ms_a['id']}", json={"title": "X"}).status_code == 401
    assert client.delete(f"/api/v1/milestones/{ms_a['id']}").status_code == 401

    # Cross-user access
    assert client.get(f"/api/v1/goals/{goal_a['id']}/milestones", headers=user_b).status_code == 403
    assert (
        client.post(f"/api/v1/goals/{goal_a['id']}/milestones", json={"title": "Hack"}, headers=user_b).status_code
        == 403
    )
    assert client.get(f"/api/v1/milestones/{ms_a['id']}", headers=user_b).status_code == 403
    assert client.patch(f"/api/v1/milestones/{ms_a['id']}", json={"title": "Hack"}, headers=user_b).status_code == 403
    assert client.delete(f"/api/v1/milestones/{ms_a['id']}", headers=user_b).status_code == 403


def test_nonexistent_milestone_and_parent_goal_cascade_delete(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_cascade@planova.dev")
    missing_id = str(uuid.uuid4())
    assert client.get(f"/api/v1/milestones/{missing_id}", headers=headers).status_code == 404

    goal = _create_goal(client, headers)
    ms = _create_milestone(client, headers, goal["id"])

    assert client.delete(f"/api/v1/goals/{goal['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/milestones/{ms['id']}", headers=headers).status_code == 404


# --- PATCH null-handling (Fix 2) -------------------------------------------------


@pytest.mark.parametrize("field", ["title", "position", "status"])
def test_patch_milestone_rejects_explicit_null_for_non_nullable_fields(client: TestClient, field: str) -> None:
    headers = _auth_headers(client, f"ms_null_{field}@planova.dev")
    goal = _create_goal(client, headers)
    created = _create_milestone(client, headers, goal["id"])

    res = client.patch(f"/api/v1/milestones/{created['id']}", json={field: None}, headers=headers)

    assert res.status_code == 422
    assert field in res.json()["detail"][0]["loc"]
    # The milestone must be left completely untouched
    after = client.get(f"/api/v1/milestones/{created['id']}", headers=headers).json()
    assert after[field] == created[field]


def test_patch_milestone_rejects_null_atomically_when_mixed_with_valid_fields(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_null_mixed@planova.dev")
    goal = _create_goal(client, headers)
    created = _create_milestone(client, headers, goal["id"])

    res = client.patch(
        f"/api/v1/milestones/{created['id']}",
        json={"title": "Should Not Apply", "status": None},
        headers=headers,
    )

    assert res.status_code == 422
    after = client.get(f"/api/v1/milestones/{created['id']}", headers=headers).json()
    assert after["title"] == created["title"]
    assert after["status"] == created["status"]


def test_patch_milestone_omitted_fields_are_preserved(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_omitted@planova.dev")
    goal = _create_goal(client, headers)
    created = _create_milestone(client, headers, goal["id"], position=2)

    res = client.patch(f"/api/v1/milestones/{created['id']}", json={"title": "Only Title Changed"}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "Only Title Changed"
    for field in ("description", "position", "status", "start_date", "target_date", "completed_at"):
        assert body[field] == created[field]

    # An empty PATCH body is still a valid no-op
    noop = client.patch(f"/api/v1/milestones/{created['id']}", json={}, headers=headers)
    assert noop.status_code == 200
    assert noop.json()["position"] == 2


def test_patch_milestone_still_allows_null_for_nullable_fields(client: TestClient) -> None:
    headers = _auth_headers(client, "ms_nullable@planova.dev")
    goal = _create_goal(client, headers)
    created = _create_milestone(client, headers, goal["id"])
    assert created["description"] is not None

    res = client.patch(
        f"/api/v1/milestones/{created['id']}",
        json={"description": None, "start_date": None, "target_date": None},
        headers=headers,
    )

    assert res.status_code == 200
    body = res.json()
    assert body["description"] is None
    assert body["start_date"] is None
    assert body["target_date"] is None
    assert body["title"] == created["title"]
