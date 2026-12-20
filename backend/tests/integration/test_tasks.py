import uuid

import pytest

# --- create ---------------------------------------------------------------------------------


def test_create_unassigned_task_with_defaults(api) -> None:
    headers = api.user("task_create@planova.dev")
    goal = api.goal(headers)

    res = api.client.post(f"/api/v1/goals/{goal['id']}/tasks", json={"title": "  Draft outline  "}, headers=headers)

    assert res.status_code == 201
    task = res.json()
    assert task["title"] == "Draft outline"
    assert task["goal_id"] == goal["id"]
    assert task["milestone_id"] is None
    assert (task["status"], task["priority"], task["estimated_minutes"], task["position"]) == ("not_started", 3, 60, 0)
    assert task["completed_at"] is None and task["start_date"] is None and task["due_date"] is None
    assert (task["predecessor_ids"], task["successor_ids"], task["is_blocked"]) == ([], [], False)
    assert set(task) == {
        "id", "goal_id", "milestone_id", "title", "description", "estimated_minutes", "priority", "position",
        "status", "start_date", "due_date", "completed_at", "created_at", "updated_at",
        "predecessor_ids", "successor_ids", "is_blocked",
    }


def test_create_task_inside_a_milestone(api) -> None:
    headers = api.user("task_create_ms@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])

    task = api.task(headers, goal["id"], "In milestone", milestone_id=milestone["id"], priority=5, estimated_minutes=90)

    assert task["milestone_id"] == milestone["id"]
    assert (task["priority"], task["estimated_minutes"]) == (5, 90)


def test_create_task_with_explicit_null_milestone_is_unassigned(api) -> None:
    headers = api.user("task_create_null@planova.dev")
    goal = api.goal(headers)
    assert api.task(headers, goal["id"], milestone_id=None)["milestone_id"] is None


def test_create_completed_task_records_completed_at(api) -> None:
    headers = api.user("task_create_done@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"], status="completed")
    assert task["status"] == "completed" and task["completed_at"] is not None


def test_positions_are_assigned_per_bucket_including_unassigned(api) -> None:
    headers = api.user("task_positions@planova.dev")
    goal = api.goal(headers)
    first, second = api.milestone(headers, goal["id"]), api.milestone(headers, goal["id"], title="Second")

    unassigned = [api.task(headers, goal["id"], f"u{i}")["position"] for i in range(3)]
    in_first = [api.task(headers, goal["id"], f"a{i}", milestone_id=first["id"])["position"] for i in range(2)]
    in_second = api.task(headers, goal["id"], "b0", milestone_id=second["id"])["position"]

    assert unassigned == [0, 1, 2]
    assert in_first == [0, 1]
    assert in_second == 0  # each bucket counts independently
    assert api.task(headers, goal["id"], "explicit", position=10)["position"] == 10
    assert api.task(headers, goal["id"], "after explicit")["position"] == 11  # continues after the maximum


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "t", "priority": 0},
        {"title": "t", "priority": 6},
        {"title": "t", "estimated_minutes": 0},
        {"title": "t", "estimated_minutes": 1441},
        {"title": "t", "position": -1},
        {"title": "t", "status": "blocked"},
        {"title": "t", "milestone_id": "not-a-uuid"},
        {"title": "t", "start_date": "2027-02-01", "due_date": "2027-01-01"},
        {},
    ],
)
def test_create_rejects_invalid_payloads(api, payload: dict) -> None:
    headers = api.user("task_create_invalid@planova.dev")
    goal = api.goal(headers)
    assert api.client.post(f"/api/v1/goals/{goal['id']}/tasks", json=payload, headers=headers).status_code == 422


def test_create_rejects_a_milestone_of_a_different_goal(api) -> None:
    headers = api.user("task_create_other_goal@planova.dev")
    goal, other_goal = api.goal(headers), api.goal(headers, title="Other")
    foreign = api.milestone(headers, other_goal["id"])

    res = api.client.post(
        f"/api/v1/goals/{goal['id']}/tasks", json={"title": "t", "milestone_id": foreign["id"]}, headers=headers
    )

    assert res.status_code == 422 and res.json()["code"] == "validation_error"


def test_create_unknown_milestone_is_404_and_foreign_users_milestone_is_403(api) -> None:
    owner, intruder = api.user("task_owner@planova.dev"), api.user("task_intruder@planova.dev")
    goal, intruder_goal = api.goal(owner), api.goal(intruder)
    owners_milestone = api.milestone(owner, goal["id"])

    unknown = api.client.post(
        f"/api/v1/goals/{goal['id']}/tasks", json={"title": "t", "milestone_id": str(uuid.uuid4())}, headers=owner
    )
    foreign = api.client.post(
        f"/api/v1/goals/{intruder_goal['id']}/tasks",
        json={"title": "t", "milestone_id": owners_milestone["id"]},
        headers=intruder,
    )

    assert unknown.status_code == 404
    assert foreign.status_code == 403


def test_create_requires_authentication_and_goal_ownership(api) -> None:
    owner, intruder = api.user("task_auth_owner@planova.dev"), api.user("task_auth_intruder@planova.dev")
    goal = api.goal(owner)
    url = f"/api/v1/goals/{goal['id']}/tasks"

    assert api.client.post(url, json={"title": "t"}).status_code == 401
    assert api.client.post(url, json={"title": "t"}, headers=intruder).status_code == 403
    assert api.client.post(f"/api/v1/goals/{uuid.uuid4()}/tasks", json={"title": "t"}, headers=owner).status_code == 404


# --- list -----------------------------------------------------------------------------------


def test_list_for_an_empty_goal(api) -> None:
    headers = api.user("task_list_empty@planova.dev")
    goal = api.goal(headers)

    body = api.list(headers, goal["id"])

    assert body == {
        "items": [],
        "total": 0,
        "progress": {"total_count": 0, "active_count": 0, "completed_count": 0, "progress_percentage": 0},
        "milestone_progress": [],
    }


def test_list_progress_per_goal_and_per_bucket(api) -> None:
    headers = api.user("task_list_progress@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])
    for status in ("completed", "not_started", "in_progress", "cancelled"):
        api.task(headers, goal["id"], status, milestone_id=milestone["id"], status=status)
    api.task(headers, goal["id"], "free", status="completed")  # unassigned
    api.task(headers, goal["id"], "free2", status="completed")

    body = api.list(headers, goal["id"])

    assert body["total"] == 6
    # goal-wide: 3 completed of 5 active (1 cancelled excluded)
    assert body["progress"] == {"total_count": 6, "active_count": 5, "completed_count": 3, "progress_percentage": 60}
    buckets = {b["milestone_id"]: b for b in body["milestone_progress"]}
    assert buckets[milestone["id"]]["progress_percentage"] == 33  # 1 of 3 active
    assert buckets[None] == {
        "milestone_id": None, "total_count": 2, "active_count": 2, "completed_count": 2, "progress_percentage": 100,
    }
    assert body["milestone_progress"][0]["milestone_id"] is None  # the unassigned bucket is listed first


def test_list_filters_narrow_items_but_not_progress(api) -> None:
    headers = api.user("task_list_filters@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])
    api.task(headers, goal["id"], "in ms", milestone_id=milestone["id"], status="completed")
    api.task(headers, goal["id"], "free a")
    api.task(headers, goal["id"], "free b", status="in_progress")

    by_milestone = api.list(headers, goal["id"], milestone_id=milestone["id"])
    unassigned = api.list(headers, goal["id"], unassigned="true")
    by_status = api.list(headers, goal["id"], status="in_progress")

    assert [t["title"] for t in by_milestone["items"]] == ["in ms"]
    assert sorted(t["title"] for t in unassigned["items"]) == ["free a", "free b"]
    assert [t["title"] for t in by_status["items"]] == ["free b"]
    assert by_milestone["total"] == 1 and unassigned["total"] == 2 and by_status["total"] == 1
    whole_goal = {"total_count": 3, "active_count": 3, "completed_count": 1, "progress_percentage": 33}
    assert by_milestone["progress"] == unassigned["progress"] == by_status["progress"] == whole_goal


def test_list_rejects_conflicting_filters_and_bad_status(api) -> None:
    headers = api.user("task_list_bad_filters@planova.dev")
    goal = api.goal(headers)
    url = f"/api/v1/goals/{goal['id']}/tasks"

    assert api.client.get(url, params={"milestone_id": str(uuid.uuid4()), "unassigned": "true"}, headers=headers).status_code == 422
    assert api.client.get(url, params={"status": "blocked"}, headers=headers).status_code == 422


def test_list_is_ordered_by_position_and_reports_dependencies(api) -> None:
    headers = api.user("task_list_order@planova.dev")
    goal = api.goal(headers)
    late = api.task(headers, goal["id"], "late", position=5)
    early = api.task(headers, goal["id"], "early", position=1)
    assert api.link(headers, late["id"], early["id"]).status_code == 201

    items = {t["title"]: t for t in api.list(headers, goal["id"])["items"]}
    ordered = [t["title"] for t in api.list(headers, goal["id"])["items"]]

    assert ordered == ["early", "late"]
    assert items["late"]["predecessor_ids"] == [early["id"]] and items["late"]["is_blocked"] is True
    assert items["early"]["successor_ids"] == [late["id"]] and items["early"]["is_blocked"] is False


def test_list_requires_authentication_and_ownership(api) -> None:
    owner, intruder = api.user("task_list_owner@planova.dev"), api.user("task_list_intruder@planova.dev")
    goal = api.goal(owner)
    url = f"/api/v1/goals/{goal['id']}/tasks"

    assert api.client.get(url).status_code == 401
    assert api.client.get(url, headers=intruder).status_code == 403
    assert api.client.get(f"/api/v1/goals/{uuid.uuid4()}/tasks", headers=owner).status_code == 404


def test_list_query_count_does_not_grow_with_the_number_of_tasks(api, capture_sql, db_session) -> None:
    headers = api.user("task_list_queries@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])

    def populate(count: int, prefix: str) -> None:
        previous = None
        for index in range(count):
            task = api.task(headers, goal["id"], f"{prefix}{index}", milestone_id=milestone["id"] if index % 2 else None)
            if previous is not None:
                assert api.link(headers, task["id"], previous["id"]).status_code == 201
            previous = task

    def listing_sql() -> list[str]:
        db_session.expire_all()
        with capture_sql() as statements:
            assert api.client.get(f"/api/v1/goals/{goal['id']}/tasks", headers=headers).status_code == 200
        return list(statements)

    populate(2, "small")
    small = listing_sql()
    populate(10, "more")
    large = listing_sql()

    assert len(large) == len(small)
    assert len([s for s in large if "FROM tasks" in s and "task_dependencies" not in s]) == 1
    assert len([s for s in large if "FROM task_dependencies" in s]) == 1


# --- get ------------------------------------------------------------------------------------


def test_get_task_and_its_authorization(api) -> None:
    owner, intruder = api.user("task_get_owner@planova.dev"), api.user("task_get_intruder@planova.dev")
    goal = api.goal(owner)
    task = api.task(owner, goal["id"], "Mine")

    assert api.get_task(owner, task["id"])["title"] == "Mine"
    assert api.client.get(f"/api/v1/tasks/{task['id']}").status_code == 401
    assert api.client.get(f"/api/v1/tasks/{task['id']}", headers=intruder).status_code == 403
    assert api.client.get(f"/api/v1/tasks/{uuid.uuid4()}", headers=owner).status_code == 404


# --- patch ----------------------------------------------------------------------------------


def test_patch_updates_only_the_given_fields(api) -> None:
    headers = api.user("task_patch@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"], "Original", description="keep me", priority=2)

    res = api.patch(headers, task["id"], title="  Renamed  ", estimated_minutes=25, due_date="2027-03-01")

    assert res.status_code == 200
    body = res.json()
    assert (body["title"], body["estimated_minutes"], body["due_date"]) == ("Renamed", 25, "2027-03-01")
    assert (body["description"], body["priority"], body["position"], body["status"]) == ("keep me", 2, 0, "not_started")
    assert api.patch(headers, task["id"]).json()["title"] == "Renamed"  # an empty PATCH is a no-op


@pytest.mark.parametrize("field", ["title", "estimated_minutes", "priority", "position", "status"])
def test_patch_rejects_explicit_null_on_required_fields(api, field: str) -> None:
    headers = api.user(f"task_patch_null_{field}@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"])

    res = api.client.patch(f"/api/v1/tasks/{task['id']}", json={field: None}, headers=headers)

    assert res.status_code == 422
    assert field in res.json()["detail"][0]["loc"]
    assert api.get_task(headers, task["id"])[field] == task[field]


def test_patch_can_clear_nullable_fields(api) -> None:
    headers = api.user("task_patch_clear@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"], description="x", start_date="2027-01-01", due_date="2027-02-01")

    res = api.client.patch(
        f"/api/v1/tasks/{task['id']}", json={"description": None, "start_date": None, "due_date": None}, headers=headers
    )

    assert res.status_code == 200
    body = res.json()
    assert (body["description"], body["start_date"], body["due_date"]) == (None, None, None)


def test_patch_validates_dates_against_the_stored_values(api) -> None:
    headers = api.user("task_patch_dates@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"], start_date="2027-03-01", due_date="2027-04-01")

    earlier_due = api.patch(headers, task["id"], due_date="2027-02-01")
    later_start = api.patch(headers, task["id"], start_date="2027-05-01")
    fine = api.patch(headers, task["id"], due_date="2027-03-01")

    assert earlier_due.status_code == 422 and earlier_due.json()["code"] == "validation_error"
    assert later_start.status_code == 422
    assert fine.status_code == 200


def test_patch_moves_a_task_between_milestones_and_appends_to_the_destination(api) -> None:
    headers = api.user("task_patch_move@planova.dev")
    goal = api.goal(headers)
    first, second = api.milestone(headers, goal["id"]), api.milestone(headers, goal["id"], title="Second")
    api.task(headers, goal["id"], "already there", milestone_id=second["id"])
    mover = api.task(headers, goal["id"], "mover", milestone_id=first["id"])

    moved = api.patch(headers, mover["id"], milestone_id=second["id"]).json()
    explicit = api.patch(headers, mover["id"], milestone_id=first["id"], position=7).json()
    same = api.patch(headers, mover["id"], milestone_id=first["id"]).json()

    assert (moved["milestone_id"], moved["position"]) == (second["id"], 1)  # appended after "already there"
    assert (explicit["milestone_id"], explicit["position"]) == (first["id"], 7)  # explicit position wins
    assert same["position"] == 7  # re-assigning the same milestone does not move it


def test_patch_null_milestone_unassigns_and_orders_within_the_unassigned_bucket(api) -> None:
    headers = api.user("task_patch_unassign@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])
    api.task(headers, goal["id"], "free0")
    api.task(headers, goal["id"], "free1")
    assigned = api.task(headers, goal["id"], "assigned", milestone_id=milestone["id"])

    unassigned = api.patch(headers, assigned["id"], milestone_id=None).json()

    assert unassigned["milestone_id"] is None
    assert unassigned["position"] == 2  # appended after the two existing unassigned tasks
    assert [t["title"] for t in api.list(headers, goal["id"], unassigned="true")["items"]] == ["free0", "free1", "assigned"]
    # ...and it can be assigned again
    assert api.patch(headers, assigned["id"], milestone_id=milestone["id"]).json()["milestone_id"] == milestone["id"]


def test_patch_milestone_validation(api) -> None:
    owner, intruder = api.user("task_move_owner@planova.dev"), api.user("task_move_intruder@planova.dev")
    goal, other_goal = api.goal(owner), api.goal(owner, title="Other")
    task = api.task(owner, goal["id"])
    foreign_goal_milestone = api.milestone(owner, other_goal["id"])
    intruder_milestone = api.milestone(intruder, api.goal(intruder)["id"])

    other_goal_res = api.patch(owner, task["id"], milestone_id=foreign_goal_milestone["id"])
    unknown_res = api.patch(owner, task["id"], milestone_id=str(uuid.uuid4()))
    foreign_res = api.patch(owner, task["id"], milestone_id=intruder_milestone["id"])

    assert other_goal_res.status_code == 422 and other_goal_res.json()["code"] == "validation_error"
    assert unknown_res.status_code == 404
    assert foreign_res.status_code == 403
    assert api.get_task(owner, task["id"])["milestone_id"] is None  # nothing moved


def test_patch_status_sets_and_clears_completed_at(api) -> None:
    headers = api.user("task_patch_status@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"])

    done = api.set_status(headers, task["id"], "completed").json()
    again = api.set_status(headers, task["id"], "completed").json()
    reopened = api.set_status(headers, task["id"], "in_progress").json()
    cancelled = api.set_status(headers, task["id"], "cancelled").json()

    assert done["completed_at"] is not None
    assert again["completed_at"] == done["completed_at"]  # idempotent: the timestamp is not renewed
    assert (reopened["status"], reopened["completed_at"]) == ("in_progress", None)
    assert (cancelled["status"], cancelled["completed_at"]) == ("cancelled", None)


def test_completing_then_cancelling_clears_completed_at(api) -> None:
    headers = api.user("task_patch_complete_cancel@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"], status="completed")

    cancelled = api.set_status(headers, task["id"], "cancelled").json()

    assert (cancelled["status"], cancelled["completed_at"]) == ("cancelled", None)


def test_patch_authorization(api) -> None:
    owner, intruder = api.user("task_patch_owner@planova.dev"), api.user("task_patch_intruder@planova.dev")
    task = api.task(owner, api.goal(owner)["id"])

    assert api.client.patch(f"/api/v1/tasks/{task['id']}", json={"title": "x"}).status_code == 401
    assert api.patch(intruder, task["id"], title="Hijacked").status_code == 403
    assert api.patch(intruder, task["id"], status="completed").status_code == 403
    assert api.patch(owner, str(uuid.uuid4()), title="x").status_code == 404
    assert api.get_task(owner, task["id"])["title"] == "Task"


# --- delete ---------------------------------------------------------------------------------


def test_delete_task(api) -> None:
    headers = api.user("task_delete@planova.dev")
    goal = api.goal(headers)
    task = api.task(headers, goal["id"])

    assert api.client.delete(f"/api/v1/tasks/{task['id']}", headers=headers).status_code == 204

    assert api.client.get(f"/api/v1/tasks/{task['id']}", headers=headers).status_code == 404
    assert api.list(headers, goal["id"])["total"] == 0
    assert api.client.delete(f"/api/v1/tasks/{task['id']}", headers=headers).status_code == 404


def test_delete_authorization(api) -> None:
    owner, intruder = api.user("task_delete_owner@planova.dev"), api.user("task_delete_intruder@planova.dev")
    task = api.task(owner, api.goal(owner)["id"])

    assert api.client.delete(f"/api/v1/tasks/{task['id']}").status_code == 401
    assert api.client.delete(f"/api/v1/tasks/{task['id']}", headers=intruder).status_code == 403
    assert api.get_task(owner, task["id"])["id"] == task["id"]


# --- error body contract --------------------------------------------------------------------


def test_error_bodies_keep_their_shape_and_only_carry_details_when_there_is_context(api) -> None:
    headers = api.user("task_error_shape@planova.dev")
    goal = api.goal(headers)
    a, b = api.task(headers, goal["id"], "A"), api.task(headers, goal["id"], "B")
    api.link(headers, b["id"], a["id"])

    not_found = api.client.get(f"/api/v1/tasks/{uuid.uuid4()}", headers=headers).json()
    forbidden = api.client.get(f"/api/v1/tasks/{a['id']}", headers=api.user("task_error_shape_other@planova.dev")).json()
    blocked = api.set_status(headers, b["id"], "completed").json()

    assert set(not_found) == {"detail", "code"} and not_found["code"] == "not_found"
    assert set(forbidden) == {"detail", "code"} and forbidden["code"] == "forbidden"
    assert set(blocked) == {"detail", "code", "details"} and blocked["code"] == "task_blocked"


def test_openapi_documents_the_task_error_responses(api) -> None:
    spec = api.client.get("/openapi.json").json()
    patch = spec["paths"]["/api/v1/tasks/{task_id}"]["patch"]["responses"]
    link = spec["paths"]["/api/v1/tasks/{task_id}/dependencies"]["post"]["responses"]

    assert {"200", "401", "403", "404", "409", "422"} <= set(patch)
    assert {"201", "401", "403", "404", "409", "422"} <= set(link)
    assert "ErrorResponse" in spec["components"]["schemas"]
