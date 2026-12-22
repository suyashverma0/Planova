from datetime import date
from typing import Any

import networkx as nx

from app.schemas.ai_planner import (
    ParsedGoalDraft,
    ParsedMilestoneDraft,
    ParsedTaskDraft,
)
from app.schemas.goal import GoalPriority


def _clean_str(value: Any, *, default: str = "", max_len: int = 200) -> str:
    if not isinstance(value, str):
        return default
    cleaned = value.strip()
    if not cleaned:
        return default
    return cleaned[:max_len]


def _clean_optional_str(value: Any, *, max_len: int = 2000) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned[:max_len] if cleaned else None


def _parse_date(value: Any, warnings: list[str], field_label: str) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            warnings.append(f"Ignored invalid date '{value}' for {field_label}.")
            return None
    warnings.append(f"Ignored non-string date for {field_label}.")
    return None


def _parse_goal_priority(value: Any) -> GoalPriority:
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("low", "medium", "high"):
            return GoalPriority(normalized)
    return GoalPriority.medium


def _clamp_int(value: Any, *, default: int, low: int, high: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, parsed))


def normalize_parsed_plan(
    raw: dict[str, Any],
) -> tuple[
    ParsedGoalDraft,
    list[ParsedMilestoneDraft],
    list[ParsedTaskDraft],
    list[str],
    list[str],
]:
    """Validate and normalize raw LLM JSON into safe drafts without writing to the DB."""
    warnings: list[str] = []

    raw_missing = raw.get("missing_info")
    missing_info: list[str] = []
    if isinstance(raw_missing, list):
        for item in raw_missing:
            if isinstance(item, str) and item.strip():
                missing_info.append(item.strip()[:300])

    raw_goal = raw.get("goal")
    if not isinstance(raw_goal, dict):
        raise ValueError("Missing 'goal' object in parsed output")

    goal_title = _clean_str(raw_goal.get("title"), default="Untitled Goal", max_len=200)
    goal_start = _parse_date(raw_goal.get("start_date"), warnings, "goal.start_date")
    goal_deadline = _parse_date(raw_goal.get("target_deadline"), warnings, "goal.target_deadline")
    if goal_start and goal_deadline and goal_start > goal_deadline:
        warnings.append("Goal start_date was after target_deadline; cleared target_deadline.")
        goal_deadline = None

    goal = ParsedGoalDraft(
        title=goal_title,
        description=_clean_optional_str(raw_goal.get("description"), max_len=2000),
        category=_clean_str(raw_goal.get("category"), default="general", max_len=64),
        priority=_parse_goal_priority(raw_goal.get("priority")),
        start_date=goal_start,
        target_deadline=goal_deadline,
    )

    milestones: list[ParsedMilestoneDraft] = []
    milestone_ids: set[str] = set()
    raw_milestones = raw.get("milestones")
    if isinstance(raw_milestones, list):
        for idx, item in enumerate(raw_milestones):
            if not isinstance(item, dict):
                continue
            cid = _clean_str(item.get("client_id"), default=f"m{idx + 1}", max_len=64)
            if cid in milestone_ids:
                cid = f"{cid}_{idx + 1}"
            milestone_ids.add(cid)

            m_start = _parse_date(item.get("start_date"), warnings, f"milestone.{cid}.start_date")
            m_target = _parse_date(item.get("target_date"), warnings, f"milestone.{cid}.target_date")
            if m_start and m_target and m_start > m_target:
                warnings.append(f"Milestone '{cid}' start_date was after target_date; cleared target_date.")
                m_target = None

            milestones.append(
                ParsedMilestoneDraft(
                    client_id=cid,
                    title=_clean_str(item.get("title"), default=f"Milestone {idx + 1}", max_len=200),
                    description=_clean_optional_str(item.get("description"), max_len=2000),
                    position=_clamp_int(item.get("position"), default=idx, low=0, high=1000),
                    start_date=m_start,
                    target_date=m_target,
                )
            )

    tasks: list[ParsedTaskDraft] = []
    task_ids: set[str] = set()
    raw_tasks = raw.get("tasks")
    if isinstance(raw_tasks, list):
        for idx, item in enumerate(raw_tasks):
            if not isinstance(item, dict):
                continue
            cid = _clean_str(item.get("client_id"), default=f"t{idx + 1}", max_len=64)
            if cid in task_ids:
                cid = f"{cid}_{idx + 1}"
            task_ids.add(cid)

            m_cid = item.get("milestone_client_id")
            if isinstance(m_cid, str) and m_cid.strip() in milestone_ids:
                resolved_m_cid: str | None = m_cid.strip()
            else:
                if m_cid is not None and str(m_cid).strip():
                    warnings.append(f"Task '{cid}' referenced unknown milestone '{m_cid}'; set unassigned.")
                resolved_m_cid = None

            t_start = _parse_date(item.get("start_date"), warnings, f"task.{cid}.start_date")
            t_due = _parse_date(item.get("due_date"), warnings, f"task.{cid}.due_date")
            if t_start and t_due and t_start > t_due:
                warnings.append(f"Task '{cid}' start_date was after due_date; cleared due_date.")
                t_due = None

            raw_deps = item.get("depends_on_client_ids")
            deps: list[str] = []
            if isinstance(raw_deps, list):
                deps = [str(d).strip() for d in raw_deps if isinstance(d, str) and d.strip()]

            tasks.append(
                ParsedTaskDraft(
                    client_id=cid,
                    milestone_client_id=resolved_m_cid,
                    title=_clean_str(item.get("title"), default=f"Task {idx + 1}", max_len=200),
                    description=_clean_optional_str(item.get("description"), max_len=2000),
                    estimated_minutes=_clamp_int(item.get("estimated_minutes"), default=60, low=1, high=1440),
                    priority=_clamp_int(item.get("priority"), default=3, low=1, high=5),
                    position=_clamp_int(item.get("position"), default=idx, low=0, high=1000),
                    start_date=t_start,
                    due_date=t_due,
                    depends_on_client_ids=deps,
                )
            )

    if not tasks:
        raise ValueError("Parsed plan must include at least one task")

    # Enforce valid DAG on draft dependency edges
    dag = nx.DiGraph()
    for task in tasks:
        dag.add_node(task.client_id)

    for task in tasks:
        cleaned_deps: list[str] = []
        for pred_id in task.depends_on_client_ids:
            if pred_id == task.client_id or pred_id not in task_ids:
                continue
            if pred_id in cleaned_deps:
                continue
            dag.add_edge(pred_id, task.client_id)
            if nx.is_directed_acyclic_graph(dag):
                cleaned_deps.append(pred_id)
            else:
                dag.remove_edge(pred_id, task.client_id)
                warnings.append(
                    f"Removed cyclic dependency {pred_id} -> {task.client_id}."
                )
        task.depends_on_client_ids = cleaned_deps

    return goal, milestones, tasks, missing_info, warnings
