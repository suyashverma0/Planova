import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import status as http_status

from app.core.exceptions import PlanovaException
from app.models.user import User
from app.schemas.ai_planner import GoalParseRequest, GoalParseResponse
from app.services.goal_parser.llm_client import LLMProvider, get_llm_provider
from app.services.goal_parser.prompts import build_goal_parse_prompts
from app.services.task_decomposer.decomposer import normalize_parsed_plan

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)


def _extract_json_dict(raw_text: str) -> dict:
    text = raw_text.strip()
    fence_match = _JSON_FENCE_RE.search(text)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]

    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Top-level JSON must be an object")
    return parsed


def _user_today(timezone_name: str):
    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
    return datetime.now(tz).date()


def parse_natural_language_goal(
    user: User,
    payload: GoalParseRequest,
    *,
    provider: LLMProvider | None = None,
) -> GoalParseResponse:
    """Parse a natural-language goal via the configured LLM without writing to the database."""
    active_provider = provider or get_llm_provider()
    today = _user_today(user.timezone)
    system_prompt, user_prompt = build_goal_parse_prompts(
        payload.prompt,
        today=today,
        timezone_name=user.timezone,
        availability_hint=payload.availability_hint,
        preferred_start_date=payload.preferred_start_date,
    )

    raw_text, model_name = active_provider.generate_json(system_prompt, user_prompt)
    try:
        raw_dict = _extract_json_dict(raw_text)
        goal, milestones, tasks, missing_info, warnings = normalize_parsed_plan(raw_dict)
    except (ValueError, json.JSONDecodeError) as exc:
        raise PlanovaException(
            f"Could not parse a valid structured plan from AI output: {exc}",
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="ai_parse_failed",
        ) from exc

    status_label = "needs_clarification" if missing_info else "ready"
    return GoalParseResponse(
        status=status_label,
        missing_info=missing_info,
        warnings=warnings,
        model=model_name,
        goal=goal,
        milestones=milestones,
        tasks=tasks,
    )
