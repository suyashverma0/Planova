import uuid

import networkx as nx
from fastapi import status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import PlanovaException
from app.models.goal import Goal
from app.repositories.goal_repository import GoalRepository
from app.repositories.milestone_repository import MilestoneRepository
from app.schemas.ai_planner import GoalApproveRequest, GoalApproveResponse
from app.schemas.goal import GoalCreateRequest, GoalResponse
from app.schemas.milestone import MilestoneCreateRequest, MilestoneResponse
from app.schemas.task import TaskCreateRequest
from app.services import goal_service, milestone_service, task_dependency_service, task_service


def _validation_error(message: str) -> PlanovaException:
    return PlanovaException(
        message,
        status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
        code="validation_error",
    )


def _serialize_existing_approval(
    db: Session,
    user_id: uuid.UUID,
    goal: Goal,
) -> GoalApproveResponse:
    milestones = MilestoneRepository(db).list_by_goal(goal.id)
    tasks = task_service.list_tasks(db, user_id, goal.id).items
    dependency_count = sum(len(t.predecessor_ids) for t in tasks)
    return GoalApproveResponse(
        goal=GoalResponse.model_validate(goal),
        milestones=[MilestoneResponse.model_validate(m) for m in milestones],
        tasks=tasks,
        dependency_count=dependency_count,
        duplicate_prevented=True,
    )


def _validate_draft_structure(payload: GoalApproveRequest) -> tuple[set[str], set[str], list[tuple[str, str]]]:
    milestone_ids: set[str] = set()
    for milestone in payload.milestones:
        if milestone.client_id in milestone_ids:
            raise _validation_error(f"Duplicate milestone client_id '{milestone.client_id}'")
        milestone_ids.add(milestone.client_id)

    task_ids: set[str] = set()
    for task in payload.tasks:
        if task.client_id in task_ids:
            raise _validation_error(f"Duplicate task client_id '{task.client_id}'")
        task_ids.add(task.client_id)

    edges: list[tuple[str, str]] = []
    seen_edges: set[tuple[str, str]] = set()
    dag = nx.DiGraph()
    for tid in task_ids:
        dag.add_node(tid)

    for task in payload.tasks:
        if task.milestone_client_id is not None and task.milestone_client_id not in milestone_ids:
            raise _validation_error(
                f"Task '{task.title}' references unknown milestone '{task.milestone_client_id}'"
            )
        for pred_cid in task.depends_on_client_ids:
            if pred_cid == task.client_id:
                raise _validation_error(f"Task '{task.title}' cannot depend on itself")
            if pred_cid not in task_ids:
                raise _validation_error(
                    f"Task '{task.title}' references unknown predecessor '{pred_cid}'"
                )
            edge = (pred_cid, task.client_id)
            if edge in seen_edges:
                continue
            seen_edges.add(edge)
            edges.append(edge)
            dag.add_edge(pred_cid, task.client_id)

    if not nx.is_directed_acyclic_graph(dag):
        raise PlanovaException(
            "Task dependencies contain a circular dependency cycle",
            status_code=http_status.HTTP_409_CONFLICT,
            code="dependency_cycle",
        )

    return milestone_ids, task_ids, edges


def approve_and_save_plan(
    db: Session,
    user_id: uuid.UUID,
    payload: GoalApproveRequest,
    *,
    idempotency_key: str | None = None,
) -> GoalApproveResponse:
    """Atomically validate and persist an approved AI goal plan with DB-backed idempotency."""
    effective_key = (idempotency_key or payload.idempotency_key or "").strip() or None
    goal_repo = GoalRepository(db)

    if effective_key:
        existing = goal_repo.get_by_idempotency_key(user_id, effective_key)
        if existing is not None:
            return _serialize_existing_approval(db, user_id, existing)

    _validate_draft_structure(payload)

    try:
        goal = goal_service.create_goal(
            db,
            user_id,
            GoalCreateRequest(
                title=payload.goal.title,
                description=payload.goal.description,
                category=payload.goal.category,
                priority=payload.goal.priority,
                start_date=payload.goal.start_date,
                target_deadline=payload.goal.target_deadline,
            ),
            approval_idempotency_key=effective_key,
            commit=False,
        )

        milestone_id_by_client: dict[str, uuid.UUID] = {}
        created_milestones = []
        for milestone_draft in sorted(payload.milestones, key=lambda m: m.position):
            milestone = milestone_service.create_milestone(
                db,
                user_id,
                goal.id,
                MilestoneCreateRequest(
                    title=milestone_draft.title,
                    description=milestone_draft.description,
                    position=milestone_draft.position,
                    start_date=milestone_draft.start_date,
                    target_date=milestone_draft.target_date,
                ),
                commit=False,
            )
            milestone_id_by_client[milestone_draft.client_id] = milestone.id
            created_milestones.append(milestone)

        task_id_by_client: dict[str, uuid.UUID] = {}
        for task_draft in payload.tasks:
            resolved_milestone_id = (
                milestone_id_by_client[task_draft.milestone_client_id]
                if task_draft.milestone_client_id is not None
                else None
            )
            task_res = task_service.create_task(
                db,
                user_id,
                goal.id,
                TaskCreateRequest(
                    title=task_draft.title,
                    description=task_draft.description,
                    milestone_id=resolved_milestone_id,
                    estimated_minutes=task_draft.estimated_minutes,
                    priority=task_draft.priority,
                    position=task_draft.position,
                    start_date=task_draft.start_date,
                    due_date=task_draft.due_date,
                ),
                commit=False,
            )
            task_id_by_client[task_draft.client_id] = task_res.id

        dependency_count = 0
        for task_draft in payload.tasks:
            successor_id = task_id_by_client[task_draft.client_id]
            seen_preds: set[str] = set()
            for pred_cid in task_draft.depends_on_client_ids:
                if pred_cid in seen_preds:
                    continue
                seen_preds.add(pred_cid)
                predecessor_id = task_id_by_client[pred_cid]
                task_dependency_service.add_dependency(
                    db,
                    user_id,
                    successor_id,
                    predecessor_id,
                    commit=False,
                )
                dependency_count += 1

        db.commit()
        db.refresh(goal)
        for m in created_milestones:
            db.refresh(m)

        final_tasks = task_service.list_tasks(db, user_id, goal.id).items
        return GoalApproveResponse(
            goal=GoalResponse.model_validate(goal),
            milestones=[MilestoneResponse.model_validate(m) for m in created_milestones],
            tasks=final_tasks,
            dependency_count=dependency_count,
            duplicate_prevented=False,
        )
    except IntegrityError:
        db.rollback()
        if effective_key:
            existing = goal_repo.get_by_idempotency_key(user_id, effective_key)
            if existing is not None:
                return _serialize_existing_approval(db, user_id, existing)
        raise
    except Exception:
        db.rollback()
        raise
