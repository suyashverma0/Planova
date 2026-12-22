import json
from abc import ABC, abstractmethod

import httpx
from fastapi import status as http_status

from app.core.config import Settings, get_settings
from app.core.exceptions import PlanovaException


class LLMProvider(ABC):
    """Abstract interface for replaceable LLM providers."""

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        """Return (raw_json_string, model_name) for the given prompts."""


class OllamaProvider(LLMProvider):
    """Local Ollama HTTP client using /api/chat in JSON mode."""

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "llama3.2:latest",
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model or "llama3.2:latest"
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def generate_json(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
            "keep_alive": "10m",
            "options": {"temperature": 0.2, "num_ctx": 2048, "num_predict": 800},
        }
        try:
            with httpx.Client(
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                response = client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            raise PlanovaException(
                "Local Ollama service timed out while generating the goal plan.",
                status_code=http_status.HTTP_504_GATEWAY_TIMEOUT,
                code="llm_timeout",
            ) from exc
        except httpx.HTTPError as exc:
            raise PlanovaException(
                "Local Ollama service is unavailable. Ensure Ollama is running.",
                status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
                code="llm_unavailable",
            ) from exc

        if response.status_code >= 400:
            raise PlanovaException(
                f"Ollama returned HTTP {response.status_code} while generating the plan.",
                status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
                code="llm_unavailable",
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise PlanovaException(
                "Ollama returned a non-JSON response envelope.",
                status_code=http_status.HTTP_502_BAD_GATEWAY,
                code="llm_invalid_response",
            ) from exc

        content = (body.get("message") or {}).get("content") or body.get("response") or ""
        if not isinstance(content, str) or not content.strip():
            raise PlanovaException(
                "Ollama returned an empty completion.",
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="ai_parse_failed",
            )
        return content, str(body.get("model") or self.model)


class MockLLMProvider(LLMProvider):
    """Deterministic local mock provider for automated testing without network/Ollama."""

    def __init__(self, model: str = "mock-llama3.2") -> None:
        self.model = model

    def generate_json(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        data = {
            "missing_info": [],
            "goal": {
                "title": "Structured Study Plan",
                "description": user_prompt[:300],
                "category": "learning",
                "priority": "high",
                "start_date": None,
                "target_deadline": None,
            },
            "milestones": [
                {
                    "client_id": "m1",
                    "title": "Foundations",
                    "description": "Core concepts and setup",
                    "position": 0,
                    "start_date": None,
                    "target_date": None,
                },
                {
                    "client_id": "m2",
                    "title": "Practice & Review",
                    "description": "Applied exercises and revision",
                    "position": 1,
                    "start_date": None,
                    "target_date": None,
                },
            ],
            "tasks": [
                {
                    "client_id": "t1",
                    "milestone_client_id": "m1",
                    "title": "Review core fundamentals",
                    "description": "Study foundational material",
                    "estimated_minutes": 60,
                    "priority": 4,
                    "position": 0,
                    "start_date": None,
                    "due_date": None,
                    "depends_on_client_ids": [],
                },
                {
                    "client_id": "t2",
                    "milestone_client_id": "m2",
                    "title": "Complete practice set",
                    "description": "Apply concepts on timed problems",
                    "estimated_minutes": 90,
                    "priority": 5,
                    "position": 0,
                    "start_date": None,
                    "due_date": None,
                    "depends_on_client_ids": ["t1"],
                },
            ],
        }
        return json.dumps(data), self.model


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    """Instantiate the configured LLM provider."""
    cfg = settings or get_settings()
    provider_name = (cfg.LLM_PROVIDER or "mock").strip().lower()
    if provider_name == "ollama":
        return OllamaProvider(
            base_url=cfg.OLLAMA_BASE_URL,
            model=cfg.LLM_MODEL or "llama3.2:latest",
            timeout_seconds=cfg.OLLAMA_TIMEOUT_SECONDS,
        )
    return MockLLMProvider(model=cfg.LLM_MODEL or "mock-llama3.2")
