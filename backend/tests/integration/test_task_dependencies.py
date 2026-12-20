import uuid

import pytest


def _tasks(api, headers, goal_id: str, *titles: str) -> list[dict]:
    return [api.task(headers, goal_id, title) for title in titles]


# --- adding dependencies --------------------------------------------------------------------


def test_add_dependency_returns_the_successor_with_its_context(api) -> None:
    headers = api.user("dep_add@planova.dev")
    goal = api.goal(headers)
    a, b = _tasks(api, headers, goal["id"], "A", "B")

    res = api.link(headers, b["id"], a["id"])

    assert res.status_code == 201
    successor = res.json()
    assert successor["id"] == b["id"]
    assert successor["predecessor_ids"] == [a["id"]]
    assert successor["is_blocked"] is True
    predecessor = api.get_task(headers, a["id"])
    assert predecessor["successor_ids"] == [b["id"]] and predecessor["is_blocked"] is False


def test_a_task_can_have_several_predecessors_and_successors(api) -> None:
    headers = api.user("dep_many@planova.dev")
    goal = api.goal(headers)
    a, b, c, d = _tasks(api, headers, goal["id"], "A", "B", "C", "D")

    for successor, predecessor in [(c, a), (c, b), (d, c), (b, a)]:
        assert api.link(headers, successor["id"], predecessor["id"]).status_code == 201

    assert sorted(api.get_task(headers, c["id"])["predecessor_ids"]) == sorted([a["id"], b["id"]])
    assert sorted(api.get_task(headers, a["id"])["successor_ids"]) == sorted([b["id"], c["id"]])


def test_duplicate_dependency_is_a_conflict(api) -> None:
    headers = api.user("dep_dup@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")
    assert api.link(headers, b["id"], a["id"]).status_code == 201

    res = api.link(headers, b["id"], a["id"])

    assert res.status_code == 409 and res.json()["code"] == "dependency_exists"


def test_self_dependency_is_rejected(api) -> None:
    headers = api.user("dep_self@planova.dev")
    (a,) = _tasks(api, headers, api.goal(headers)["id"], "A")

    res = api.link(headers, a["id"], a["id"])

    assert res.status_code == 422 and res.json()["code"] == "validation_error"


def test_dependencies_across_goals_are_rejected(api) -> None:
    headers = api.user("dep_cross_goal@planova.dev")
    first, second = api.goal(headers), api.goal(headers, title="Other")
    (a,) = _tasks(api, headers, first["id"], "A")
    (b,) = _tasks(api, headers, second["id"], "B")

    res = api.link(headers, b["id"], a["id"])

    assert res.status_code == 422 and res.json()["code"] == "validation_error"
    assert api.get_task(headers, b["id"])["predecessor_ids"] == []


def test_dependency_authorization(api) -> None:
    owner, intruder = api.user("dep_auth_owner@planova.dev"), api.user("dep_auth_intruder@planova.dev")
    a, b = _tasks(api, owner, api.goal(owner)["id"], "A", "B")
    (mine,) = _tasks(api, intruder, api.goal(intruder)["id"], "Mine")

    assert api.client.post(f"/api/v1/tasks/{b['id']}/dependencies", json={"predecessor_task_id": a["id"]}).status_code == 401
    assert api.link(intruder, b["id"], a["id"]).status_code == 403  # successor is not theirs
    assert api.link(intruder, mine["id"], a["id"]).status_code == 403  # predecessor is not theirs
    assert api.link(owner, b["id"], str(uuid.uuid4())).status_code == 404  # unknown predecessor
    assert api.link(owner, str(uuid.uuid4()), a["id"]).status_code == 404  # unknown successor
    assert api.get_task(owner, b["id"])["predecessor_ids"] == []


def test_dependency_request_body_is_validated(api) -> None:
    headers = api.user("dep_body@planova.dev")
    (a,) = _tasks(api, headers, api.goal(headers)["id"], "A")
    url = f"/api/v1/tasks/{a['id']}/dependencies"

    assert api.client.post(url, json={}, headers=headers).status_code == 422
    assert api.client.post(url, json={"predecessor_task_id": "nope"}, headers=headers).status_code == 422


# --- cycle detection ------------------------------------------------------------------------


def test_two_task_cycle_is_rejected_with_the_cycle_in_the_error(api) -> None:
    headers = api.user("dep_cycle2@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")
    assert api.link(headers, b["id"], a["id"]).status_code == 201  # B depends on A

    res = api.link(headers, a["id"], b["id"])  # A depends on B -> cycle

    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "dependency_cycle"
    assert "'A' -> 'B' -> 'A'" in body["detail"]
    assert [step["title"] for step in body["details"]["cycle"]] == ["A", "B"]
    assert {step["id"] for step in body["details"]["cycle"]} == {a["id"], b["id"]}
    assert api.get_task(headers, a["id"])["predecessor_ids"] == []  # nothing was stored


def test_long_cycle_is_detected_through_the_whole_chain(api) -> None:
    headers = api.user("dep_cycle_chain@planova.dev")
    goal = api.goal(headers)
    chain = _tasks(api, headers, goal["id"], *[f"T{i}" for i in range(6)])
    for earlier, later in zip(chain, chain[1:]):
        assert api.link(headers, later["id"], earlier["id"]).status_code == 201

    res = api.link(headers, chain[0]["id"], chain[-1]["id"])  # first depends on last

    assert res.status_code == 409 and res.json()["code"] == "dependency_cycle"
    assert [s["title"] for s in res.json()["details"]["cycle"]] == [f"T{i}" for i in range(6)]


def test_diamond_dependencies_are_allowed(api) -> None:
    headers = api.user("dep_diamond@planova.dev")
    a, b, c, d = _tasks(api, headers, api.goal(headers)["id"], "A", "B", "C", "D")

    for successor, predecessor in [(b, a), (c, a), (d, b), (d, c), (d, a)]:
        assert api.link(headers, successor["id"], predecessor["id"]).status_code == 201


def test_a_rejected_cycle_does_not_leave_the_goal_locked_or_changed(api) -> None:
    headers = api.user("dep_cycle_after@planova.dev")
    a, b, c = _tasks(api, headers, api.goal(headers)["id"], "A", "B", "C")
    assert api.link(headers, b["id"], a["id"]).status_code == 201
    assert api.link(headers, a["id"], b["id"]).status_code == 409

    assert api.link(headers, c["id"], b["id"]).status_code == 201  # the next request works normally
    assert api.set_status(headers, a["id"], "completed").status_code == 200


# --- completion blocking --------------------------------------------------------------------


def test_completion_is_blocked_until_every_predecessor_is_finished(api) -> None:
    headers = api.user("dep_block@planova.dev")
    a, b, c = _tasks(api, headers, api.goal(headers)["id"], "A", "B", "C")
    api.link(headers, c["id"], a["id"])
    api.link(headers, c["id"], b["id"])

    blocked = api.set_status(headers, c["id"], "completed")

    assert blocked.status_code == 409
    body = blocked.json()
    assert body["code"] == "task_blocked"
    assert {t["title"] for t in body["details"]["blocking_tasks"]} == {"A", "B"}
    assert all(t["status"] == "not_started" for t in body["details"]["blocking_tasks"])
    assert api.get_task(headers, c["id"])["status"] == "not_started"
    assert api.get_task(headers, c["id"])["completed_at"] is None

    assert api.set_status(headers, a["id"], "completed").status_code == 200
    partly = api.set_status(headers, c["id"], "completed")
    assert partly.status_code == 409
    assert [t["title"] for t in partly.json()["details"]["blocking_tasks"]] == ["B"]  # only the remaining one

    assert api.set_status(headers, b["id"], "completed").status_code == 200
    done = api.set_status(headers, c["id"], "completed")
    assert done.status_code == 200 and done.json()["is_blocked"] is False and done.json()["completed_at"]


def test_blocked_tasks_can_still_be_started_or_cancelled(api) -> None:
    headers = api.user("dep_start@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")
    api.link(headers, b["id"], a["id"])

    assert api.set_status(headers, b["id"], "in_progress").status_code == 200
    assert api.set_status(headers, b["id"], "cancelled").status_code == 200


def test_a_cancelled_predecessor_does_not_block(api) -> None:
    headers = api.user("dep_cancelled@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")
    api.link(headers, b["id"], a["id"])
    assert api.set_status(headers, a["id"], "cancelled").status_code == 200

    assert api.get_task(headers, b["id"])["is_blocked"] is False
    assert api.set_status(headers, b["id"], "completed").status_code == 200


def test_blocked_error_message_is_capped_for_many_blockers(api) -> None:
    headers = api.user("dep_many_blockers@planova.dev")
    goal = api.goal(headers)
    target = api.task(headers, goal["id"], "Target")
    for index in range(7):
        api.link(headers, target["id"], api.task(headers, goal["id"], f"P{index}")["id"])

    res = api.set_status(headers, target["id"], "completed")

    assert res.status_code == 409
    assert "and 2 more" in res.json()["detail"]
    assert len(res.json()["details"]["blocking_tasks"]) == 7  # the structured list is complete


# --- reopening ------------------------------------------------------------------------------


def _completed_chain(api, headers) -> tuple[dict, dict]:
    goal = api.goal(headers)
    a, b = _tasks(api, headers, goal["id"], "A", "B")
    api.link(headers, b["id"], a["id"])
    assert api.set_status(headers, a["id"], "completed").status_code == 200
    assert api.set_status(headers, b["id"], "completed").status_code == 200
    return a, b


@pytest.mark.parametrize("target", ["not_started", "in_progress"])
def test_reopening_a_predecessor_is_refused_while_completed_tasks_depend_on_it(api, target: str) -> None:
    headers = api.user(f"dep_reopen_{target}@planova.dev")
    a, b = _completed_chain(api, headers)

    res = api.set_status(headers, a["id"], target)

    assert res.status_code == 409
    assert res.json()["code"] == "task_has_completed_successors"
    assert [t["title"] for t in res.json()["details"]["completed_successors"]] == ["B"]
    assert api.get_task(headers, a["id"])["status"] == "completed"


def test_reopening_works_after_the_successor_is_reopened_first(api) -> None:
    headers = api.user("dep_reopen_order@planova.dev")
    a, b = _completed_chain(api, headers)

    assert api.set_status(headers, b["id"], "in_progress").status_code == 200  # successors first
    assert api.set_status(headers, a["id"], "in_progress").status_code == 200
    assert api.get_task(headers, b["id"])["is_blocked"] is True


def test_completed_predecessor_can_be_cancelled_even_with_completed_successors(api) -> None:
    headers = api.user("dep_reopen_cancel@planova.dev")
    a, b = _completed_chain(api, headers)

    assert api.set_status(headers, a["id"], "cancelled").status_code == 200  # cancelled never blocks
    assert api.get_task(headers, b["id"])["status"] == "completed"


def test_reactivating_a_cancelled_predecessor_is_refused_while_completed_tasks_depend_on_it(api) -> None:
    headers = api.user("dep_reactivate@planova.dev")
    goal = api.goal(headers)
    a, b = _tasks(api, headers, goal["id"], "A", "B")
    api.link(headers, b["id"], a["id"])
    assert api.set_status(headers, a["id"], "cancelled").status_code == 200
    assert api.set_status(headers, b["id"], "completed").status_code == 200

    res = api.set_status(headers, a["id"], "not_started")

    assert res.status_code == 409 and res.json()["code"] == "task_has_completed_successors"


def test_reopening_is_fine_when_no_successor_is_completed(api) -> None:
    headers = api.user("dep_reopen_free@planova.dev")
    goal = api.goal(headers)
    a, b = _tasks(api, headers, goal["id"], "A", "B")
    api.link(headers, b["id"], a["id"])
    assert api.set_status(headers, a["id"], "completed").status_code == 200

    assert api.set_status(headers, a["id"], "not_started").status_code == 200
    assert api.get_task(headers, b["id"])["is_blocked"] is True


# --- decision 4: an incomplete predecessor cannot be added to a completed task --------------


def test_unfinished_predecessor_cannot_be_added_to_a_completed_task(api) -> None:
    headers = api.user("dep_completed_succ@planova.dev")
    goal = api.goal(headers)
    done = api.task(headers, goal["id"], "Done", status="completed")
    open_task = api.task(headers, goal["id"], "Open")

    res = api.link(headers, done["id"], open_task["id"])

    assert res.status_code == 409
    assert res.json()["code"] == "successor_already_completed"
    assert [t["title"] for t in res.json()["details"]["blocking_tasks"]] == ["Open"]
    assert api.get_task(headers, done["id"])["predecessor_ids"] == []


@pytest.mark.parametrize("predecessor_status", ["completed", "cancelled"])
def test_resolved_predecessor_can_be_added_to_a_completed_task(api, predecessor_status: str) -> None:
    headers = api.user(f"dep_completed_ok_{predecessor_status}@planova.dev")
    goal = api.goal(headers)
    done = api.task(headers, goal["id"], "Done", status="completed")
    resolved = api.task(headers, goal["id"], "Resolved", status=predecessor_status)

    assert api.link(headers, done["id"], resolved["id"]).status_code == 201


# --- removing dependencies ------------------------------------------------------------------


def test_removing_a_dependency_unblocks_the_successor(api) -> None:
    headers = api.user("dep_remove@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")
    api.link(headers, b["id"], a["id"])
    assert api.set_status(headers, b["id"], "completed").status_code == 409

    assert api.unlink(headers, b["id"], a["id"]).status_code == 204

    assert api.get_task(headers, b["id"])["predecessor_ids"] == []
    assert api.get_task(headers, a["id"])["successor_ids"] == []
    assert api.get_task(headers, b["id"])["is_blocked"] is False
    assert api.set_status(headers, b["id"], "completed").status_code == 200


def test_removing_a_missing_dependency_is_404(api) -> None:
    headers = api.user("dep_remove_missing@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")

    assert api.unlink(headers, b["id"], a["id"]).status_code == 404
    assert api.unlink(headers, b["id"], str(uuid.uuid4())).status_code == 404


def test_removing_a_dependency_allows_the_reverse_dependency(api) -> None:
    headers = api.user("dep_remove_reverse@planova.dev")
    a, b = _tasks(api, headers, api.goal(headers)["id"], "A", "B")
    api.link(headers, b["id"], a["id"])
    assert api.link(headers, a["id"], b["id"]).status_code == 409

    api.unlink(headers, b["id"], a["id"])

    assert api.link(headers, a["id"], b["id"]).status_code == 201


def test_remove_dependency_authorization(api) -> None:
    owner, intruder = api.user("dep_rm_owner@planova.dev"), api.user("dep_rm_intruder@planova.dev")
    a, b = _tasks(api, owner, api.goal(owner)["id"], "A", "B")
    api.link(owner, b["id"], a["id"])

    assert api.client.delete(f"/api/v1/tasks/{b['id']}/dependencies/{a['id']}").status_code == 401
    assert api.unlink(intruder, b["id"], a["id"]).status_code == 403
    assert api.get_task(owner, b["id"])["predecessor_ids"] == [a["id"]]


# --- deleting and moving tasks with dependencies --------------------------------------------


def test_deleting_a_predecessor_removes_its_edges_and_unblocks_successors(api) -> None:
    headers = api.user("dep_delete@planova.dev")
    goal = api.goal(headers)
    a, b, c = _tasks(api, headers, goal["id"], "A", "B", "C")
    api.link(headers, b["id"], a["id"])
    api.link(headers, c["id"], b["id"])

    assert api.client.delete(f"/api/v1/tasks/{a['id']}", headers=headers).status_code == 204

    b_after = api.get_task(headers, b["id"])
    assert b_after["predecessor_ids"] == [] and b_after["is_blocked"] is False
    assert api.get_task(headers, c["id"])["predecessor_ids"] == [b["id"]]  # unrelated edge untouched
    assert api.set_status(headers, b["id"], "completed").status_code == 200


def test_moving_a_task_between_milestones_keeps_its_dependencies(api) -> None:
    headers = api.user("dep_move@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])
    a, b = _tasks(api, headers, goal["id"], "A", "B")
    api.link(headers, b["id"], a["id"])

    moved = api.patch(headers, a["id"], milestone_id=milestone["id"]).json()
    unassigned_again = api.patch(headers, a["id"], milestone_id=None).json()

    assert moved["successor_ids"] == [b["id"]] and unassigned_again["successor_ids"] == [b["id"]]
    assert api.get_task(headers, b["id"])["is_blocked"] is True


def test_deleting_a_milestone_keeps_task_dependencies(api) -> None:
    headers = api.user("dep_milestone_delete@planova.dev")
    goal = api.goal(headers)
    milestone = api.milestone(headers, goal["id"])
    a = api.task(headers, goal["id"], "A", milestone_id=milestone["id"])
    b = api.task(headers, goal["id"], "B", milestone_id=milestone["id"])
    api.link(headers, b["id"], a["id"])

    assert api.client.delete(f"/api/v1/milestones/{milestone['id']}", headers=headers).status_code == 204

    survivor = api.get_task(headers, b["id"])
    assert survivor["milestone_id"] is None and survivor["predecessor_ids"] == [a["id"]]
