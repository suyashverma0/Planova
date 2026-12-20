"""Existing Goal/Milestone endpoints must keep behaving the same now that tasks exist in the schema.

Phase 8A adds no task API, so tasks are inserted directly through the ORM here.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.models import Task, TaskDependency
from app.models.goal import Milestone


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/api/v1/auth/register", json={"email": email, "password": "SecurePassword123!", "full_name": "Compat"})
    token = client.post("/api/v1/auth/login", json={"email": email, "password": "SecurePassword123!"}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def _goal_with_milestone(client: TestClient, headers: dict[str, str], title: str = "Compat goal") -> tuple[dict, dict]:
    goal = client.post("/api/v1/goals", json={"title": title}, headers=headers).json()
    milestone = client.post(
        f"/api/v1/goals/{goal['id']}/milestones", json={"title": "Compat milestone"}, headers=headers
    ).json()
    return goal, milestone


def _count(db_session: Session, model: type) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


def test_deleting_a_milestone_via_the_api_unassigns_its_tasks(client: TestClient, db_session: Session) -> None:
    headers = _auth_headers(client, "compat_ms_delete@planova.dev")
    goal, milestone = _goal_with_milestone(client, headers)
    task = Task(goal_id=uuid.UUID(goal["id"]), milestone_id=uuid.UUID(milestone["id"]), title="Keep me")
    db_session.add(task)
    db_session.commit()

    assert client.delete(f"/api/v1/milestones/{milestone['id']}", headers=headers).status_code == 204

    db_session.expire_all()
    survivor = db_session.get(Task, task.id)
    assert survivor is not None
    assert survivor.milestone_id is None
    assert str(survivor.goal_id) == goal["id"]


def test_deleting_a_goal_via_the_api_removes_milestones_tasks_and_dependencies(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_headers(client, "compat_goal_delete@planova.dev")
    goal, milestone = _goal_with_milestone(client, headers)
    goal_id, milestone_id = uuid.UUID(goal["id"]), uuid.UUID(milestone["id"])
    assigned = Task(goal_id=goal_id, milestone_id=milestone_id, title="Assigned")
    unassigned = Task(goal_id=goal_id, milestone_id=None, title="Unassigned")
    db_session.add_all([assigned, unassigned])
    db_session.flush()
    db_session.add(TaskDependency(predecessor_task_id=assigned.id, successor_task_id=unassigned.id))
    db_session.commit()

    assert client.delete(f"/api/v1/goals/{goal['id']}", headers=headers).status_code == 204

    db_session.expire_all()
    assert _count(db_session, Task) == 0
    assert _count(db_session, TaskDependency) == 0
    assert _count(db_session, Milestone) == 0


def test_goal_progress_is_still_milestone_based_when_tasks_exist(client: TestClient, db_session: Session) -> None:
    """Decision D6: Phase 8 must not change how goal progress is calculated."""
    headers = _auth_headers(client, "compat_progress@planova.dev")
    goal, first = _goal_with_milestone(client, headers)
    second = client.post(f"/api/v1/goals/{goal['id']}/milestones", json={"title": "Second"}, headers=headers).json()
    client.patch(f"/api/v1/milestones/{first['id']}", json={"status": "completed"}, headers=headers)
    goal_id = uuid.UUID(goal["id"])
    db_session.add_all(
        Task(goal_id=goal_id, milestone_id=uuid.UUID(second["id"]), title=f"Done {i}", status="completed")
        for i in range(3)
    )
    db_session.commit()

    single = client.get(f"/api/v1/goals/{goal['id']}", headers=headers).json()
    listed = client.get("/api/v1/goals", headers=headers).json()["items"][0]

    assert single["progress_percentage"] == 50  # 1 of 2 milestones, NOT 3 of 3 tasks
    assert listed["progress_percentage"] == 50


def test_listing_goals_never_touches_the_tasks_table(client: TestClient, db_session: Session) -> None:
    """Fix 4 guard: new Task relationships must not leak lazy/eager loads into GET /goals."""
    headers = _auth_headers(client, "compat_listing@planova.dev")
    for index in range(4):
        goal, milestone = _goal_with_milestone(client, headers, title=f"Goal {index}")
        db_session.add(Task(goal_id=uuid.UUID(goal["id"]), milestone_id=uuid.UUID(milestone["id"]), title="T"))
    db_session.commit()
    db_session.expire_all()

    statements: list[str] = []
    engine = db_session.get_bind()

    def capture(_conn: object, _cursor: object, statement: str, *_args: object) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = client.get("/api/v1/goals", headers=headers)
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert response.status_code == 200 and response.json()["total"] == 4
    assert not [s for s in statements if "FROM tasks" in s]
    assert len([s for s in statements if "FROM milestones" in s]) == 1


def test_milestone_responses_are_unchanged_by_the_presence_of_tasks(client: TestClient, db_session: Session) -> None:
    headers = _auth_headers(client, "compat_ms_shape@planova.dev")
    goal, milestone = _goal_with_milestone(client, headers)
    db_session.add(Task(goal_id=uuid.UUID(goal["id"]), milestone_id=uuid.UUID(milestone["id"]), title="T"))
    db_session.commit()

    listed = client.get(f"/api/v1/goals/{goal['id']}/milestones", headers=headers)
    patched = client.patch(f"/api/v1/milestones/{milestone['id']}", json={"status": "in_progress"}, headers=headers)

    assert listed.status_code == 200 and patched.status_code == 200
    assert not [key for key in listed.json()["items"][0] if "task" in key]
    assert patched.json()["status"] == "in_progress"
