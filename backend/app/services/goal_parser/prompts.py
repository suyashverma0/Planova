from datetime import date


def build_goal_parse_prompts(
    prompt: str,
    *,
    today: date,
    timezone_name: str,
    availability_hint: str | None = None,
    preferred_start_date: date | None = None,
) -> tuple[str, str]:
    """Build concise system and user prompts instructing the LLM to return Planova JSON."""
    system_prompt = (
        "Return ONLY valid JSON for Planova with keys: missing_info, goal, milestones, tasks.\n"
        'Schema:\n'
        '{"missing_info":["question"],"goal":{"title":"str","description":"str|null",'
        '"category":"academic|career|learning|fitness|personal|general",'
        '"priority":"low|medium|high","start_date":"YYYY-MM-DD|null","target_deadline":"YYYY-MM-DD|null"},'
        '"milestones":[{"client_id":"m1","title":"str","description":"str|null","position":0,'
        '"start_date":"YYYY-MM-DD|null","target_date":"YYYY-MM-DD|null"}],'
        '"tasks":[{"client_id":"t1","milestone_client_id":"m1|null","title":"str","description":"str|null",'
        '"estimated_minutes":60,"priority":3,"position":0,"start_date":"YYYY-MM-DD|null",'
        '"due_date":"YYYY-MM-DD|null","depends_on_client_ids":[]}]}\n'
        "Rules: task priority 1-5; estimated_minutes 15-240; dependencies must be a DAG; "
        "omit unmentioned deadlines and note them in missing_info; keep 2-3 milestones, 3-5 tasks, "
        "and concise descriptions (under 12 words)."
    )

    user_lines = [f"Today ({timezone_name}): {today.isoformat()}"]
    if preferred_start_date is not None:
        user_lines.append(f"Start: {preferred_start_date.isoformat()}")
    if availability_hint:
        user_lines.append(f"Availability: {availability_hint}")
    user_lines.append(f"Goal: {prompt}")

    return system_prompt, "\n".join(user_lines)
