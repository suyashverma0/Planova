import json
import uuid
from datetime import date

import httpx
import pytest

from app.core.exceptions import PlanovaException
from app.models.user import User
from app.schemas.ai_planner import GoalParseRequest
from app.services.goal_parser.llm_client import LLMProvider, MockLLMProvider, OllamaProvider
from app.services.goal_parser.parser import parse_natural_language_goal


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        email="planner@planova.dev",
        password_hash="hashed",
        full_name="Planner User",
        timezone="Asia/Kolkata",
        daily_max_minutes=240,
        is_active=True,
    )


class _StubProvider(LLMProvider):
    def __init__(self, raw_text: str, model: str = "stub-llama3.2") -> None:
        self.raw_text = raw_text
        self.model = model

    def generate_json(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        return self.raw_text, self.model


def test_parse_goal_with_mock_provider_returns_ready_preview():
    user = _make_user()
    req = GoalParseRequest(
        prompt="Prepare for NIMCET in 6 months studying 4 hours daily.",
        availability_hint="4 hours every evening",
        preferred_start_date=date(2026, 12, 22),
    )
    result = parse_natural_language_goal(user, req, provider=MockLLMProvider())

    assert result.status == "ready"
    assert result.model == "mock-llama3.2"
    assert len(result.milestones) == 2
    assert len(result.tasks) == 2
    assert result.tasks[1].depends_on_client_ids == ["t1"]


def test_parse_goal_extracts_fenced_json_and_marks_clarification():
    user = _make_user()
    payload = {
        "missing_info": ["When is your target exam date?"],
        "goal": {
            "title": "Learn Python",
            "category": "learning",
            "priority": "high",
            "start_date": "2026-12-22",
            "target_deadline": None,
        },
        "milestones": [
            {"client_id": "m1", "title": "Basics", "position": 0},
        ],
        "tasks": [
            {
                "client_id": "t1",
                "milestone_client_id": "m1",
                "title": "Variables and loops",
                "estimated_minutes": 45,
                "priority": 4,
                "depends_on_client_ids": [],
            }
        ],
    }
    fenced = f"Here is your plan:\n```json\n{json.dumps(payload)}\n```"
    req = GoalParseRequest(prompt="I want to learn Python in the evenings.")
    result = parse_natural_language_goal(user, req, provider=_StubProvider(fenced))

    assert result.status == "needs_clarification"
    assert result.missing_info == ["When is your target exam date?"]
    assert result.goal.title == "Learn Python"
    assert result.tasks[0].estimated_minutes == 45


def test_parse_goal_normalizes_bounds_dates_and_breaks_cycles():
    user = _make_user()
    payload = {
        "missing_info": [],
        "goal": {
            "title": "  Data Structures  ",
            "category": "academic",
            "priority": "INVALID",
            "start_date": "2027-02-01",
            "target_deadline": "2027-01-01",
        },
        "milestones": [
            {"client_id": "m1", "title": "Trees", "position": -3},
        ],
        "tasks": [
            {
                "client_id": "t1",
                "milestone_client_id": "unknown-m",
                "title": "Binary Trees",
                "estimated_minutes": 9999,
                "priority": 99,
                "start_date": "2027-01-10",
                "due_date": "2027-01-05",
                "depends_on_client_ids": ["t2", "t1"],
            },
            {
                "client_id": "t2",
                "milestone_client_id": "m1",
                "title": "BST",
                "estimated_minutes": 0,
                "priority": 0,
                "depends_on_client_ids": ["t1"],
            },
        ],
    }
    req = GoalParseRequest(prompt="Master data structures and algorithms.")
    result = parse_natural_language_goal(user, req, provider=_StubProvider(json.dumps(payload)))

    assert result.goal.priority.value == "medium"
    assert result.goal.target_deadline is None
    assert result.milestones[0].position == 0
    assert result.tasks[0].milestone_client_id is None
    assert result.tasks[0].estimated_minutes == 1440
    assert result.tasks[0].priority == 5
    assert result.tasks[0].due_date is None
    assert result.tasks[1].estimated_minutes == 1
    assert result.tasks[1].priority == 1
    # Cycle t1 <-> t2 must be broken cleanly
    assert not (
        "t2" in result.tasks[0].depends_on_client_ids
        and "t1" in result.tasks[1].depends_on_client_ids
    )
    assert any("cyclic dependency" in w.lower() for w in result.warnings)


def test_parse_goal_rejects_malformed_json():
    user = _make_user()
    req = GoalParseRequest(prompt="Prepare for an upcoming certification exam.")
    with pytest.raises(PlanovaException) as exc_info:
        parse_natural_language_goal(user, req, provider=_StubProvider("not valid json"))
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "ai_parse_failed"


def test_ollama_provider_success_timeout_and_unavailable():
    def ok_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"model": "llama3.2:latest", "message": {"content": '{"goal": {}}'}},
        )

    provider = OllamaProvider(transport=httpx.MockTransport(ok_handler))
    content, model = provider.generate_json("sys", "usr")
    assert content == '{"goal": {}}'
    assert model == "llama3.2:latest"

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    timeout_provider = OllamaProvider(transport=httpx.MockTransport(timeout_handler))
    with pytest.raises(PlanovaException) as timeout_exc:
        timeout_provider.generate_json("sys", "usr")
    assert timeout_exc.value.status_code == 504
    assert timeout_exc.value.code == "llm_timeout"

    def connect_err_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    down_provider = OllamaProvider(transport=httpx.MockTransport(connect_err_handler))
    with pytest.raises(PlanovaException) as down_exc:
        down_provider.generate_json("sys", "usr")
    assert down_exc.value.status_code == 503
    assert down_exc.value.code == "llm_unavailable"


def test_parse_endpoint_requires_auth_and_returns_preview(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.goal_parser.parser.get_llm_provider",
        lambda: MockLLMProvider(),
    )
    unauth = client.post(
        "/api/v1/ai/goals/parse",
        json={"prompt": "Learn FastAPI and PostgreSQL in 30 days."},
    )
    assert unauth.status_code == 401

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "aiparser@planova.dev",
            "password": "StrongPassword123!",
            "full_name": "AI Parser User",
        },
    )
    assert reg.status_code == 201
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "aiparser@planova.dev", "password": "StrongPassword123!"},
    ).json()["access_token"]

    res = client.post(
        "/api/v1/ai/goals/parse",
        headers={"Authorization": f"Bearer {token}"},
        json={"prompt": "Learn FastAPI and PostgreSQL in 30 days."},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ready"
    assert len(body["tasks"]) == 2
