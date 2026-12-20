"""Shared helpers for the task API integration tests."""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

Headers = dict[str, str]


class Api:
    """Thin, assertion-bearing wrapper around the test client for readable test setup."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def user(self, email: str) -> Headers:
        self.client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "SecurePassword123!", "full_name": "Task Tester"},
        )
        login = self.client.post("/api/v1/auth/login", json={"email": email, "password": "SecurePassword123!"})
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    def goal(self, headers: Headers, **overrides: object) -> dict:
        res = self.client.post("/api/v1/goals", json={"title": "Goal", **overrides}, headers=headers)
        assert res.status_code == 201, res.text
        return res.json()

    def milestone(self, headers: Headers, goal_id: str, **overrides: object) -> dict:
        res = self.client.post(
            f"/api/v1/goals/{goal_id}/milestones", json={"title": "Milestone", **overrides}, headers=headers
        )
        assert res.status_code == 201, res.text
        return res.json()

    def task(self, headers: Headers, goal_id: str, title: str = "Task", **fields: object) -> dict:
        res = self.client.post(f"/api/v1/goals/{goal_id}/tasks", json={"title": title, **fields}, headers=headers)
        assert res.status_code == 201, res.text
        return res.json()

    def get_task(self, headers: Headers, task_id: str) -> dict:
        res = self.client.get(f"/api/v1/tasks/{task_id}", headers=headers)
        assert res.status_code == 200, res.text
        return res.json()

    def patch(self, headers: Headers, task_id: str, **fields: object):
        return self.client.patch(f"/api/v1/tasks/{task_id}", json=fields, headers=headers)

    def set_status(self, headers: Headers, task_id: str, status: str):
        return self.patch(headers, task_id, status=status)

    def link(self, headers: Headers, successor_id: str, predecessor_id: str):
        """Make ``successor_id`` depend on ``predecessor_id``."""
        return self.client.post(
            f"/api/v1/tasks/{successor_id}/dependencies",
            json={"predecessor_task_id": predecessor_id},
            headers=headers,
        )

    def unlink(self, headers: Headers, successor_id: str, predecessor_id: str):
        return self.client.delete(f"/api/v1/tasks/{successor_id}/dependencies/{predecessor_id}", headers=headers)

    def list(self, headers: Headers, goal_id: str, **params: object) -> dict:
        res = self.client.get(f"/api/v1/goals/{goal_id}/tasks", params=params, headers=headers)
        assert res.status_code == 200, res.text
        return res.json()


@pytest.fixture()
def api(client: TestClient) -> Api:
    return Api(client)


@pytest.fixture()
def capture_sql(db_session: Session) -> Callable[[], AbstractContextManager[list[str]]]:
    """Context manager factory recording every SQL statement sent to the test engine."""

    @contextmanager
    def _capture() -> Iterator[list[str]]:
        engine = db_session.get_bind()
        statements: list[str] = []

        def on_execute(_conn: object, _cursor: object, statement: str, *_args: object) -> None:
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", on_execute)
        try:
            yield statements
        finally:
            event.remove(engine, "before_cursor_execute", on_execute)

    return _capture
