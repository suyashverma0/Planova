"""Database-level tests for the Phase 8 Task / TaskDependency schema.

These tests run against in-memory SQLite by default and against PostgreSQL when
TEST_DATABASE_URL is set (see tests/conftest.py), exercising the same assertions on both.
"""

import uuid
from datetime import date

import pytest
from sqlalchemy import delete, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Goal, Task, TaskDependency, User
from app.models.goal import Milestone
from app.models.task import TASK_STATUSES


@pytest.fixture()
def goal_id(db_session: Session) -> uuid.UUID:
    user = User(email="task-db@planova.dev", password_hash="hashed_pw", full_name="Task DB")
    db_session.add(user)
    db_session.flush()
    goal = Goal(user_id=user.id, title="Goal under test")
    db_session.add(goal)
    db_session.commit()
    return goal.id


def _commit(db_session: Session, *objects: object) -> None:
    db_session.add_all(objects)
    db_session.commit()


def _assert_rejected(db_session: Session, *objects: object) -> None:
    db_session.add_all(objects)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def _milestone(db_session: Session, goal_id: uuid.UUID, title: str, position: int = 0) -> Milestone:
    milestone = Milestone(goal_id=goal_id, title=title, position=position)
    _commit(db_session, milestone)
    return milestone


# --- defaults and unassigned tasks ---------------------------------------------------------


def test_task_defaults(db_session: Session, goal_id: uuid.UUID) -> None:
    task = Task(goal_id=goal_id, title="Defaults")
    _commit(db_session, task)
    db_session.refresh(task)

    assert task.status == "not_started"
    assert task.priority == 3
    assert task.estimated_minutes == 60
    assert task.position == 0
    assert task.milestone_id is None
    assert task.start_date is None
    assert task.due_date is None
    assert task.completed_at is None
    assert task.is_user_edited is False


def test_task_can_exist_directly_under_a_goal_without_a_milestone(db_session: Session, goal_id: uuid.UUID) -> None:
    task = Task(goal_id=goal_id, milestone_id=None, title="Unassigned")
    _commit(db_session, task)

    stored = db_session.get(Task, task.id)
    assert stored is not None and stored.milestone_id is None and stored.goal_id == goal_id


def test_task_requires_a_goal(db_session: Session) -> None:
    _assert_rejected(db_session, Task(goal_id=None, title="Orphan"))


def test_task_can_be_unassigned_and_reassigned(db_session: Session, goal_id: uuid.UUID) -> None:
    first = _milestone(db_session, goal_id, "First")
    second = _milestone(db_session, goal_id, "Second", position=1)
    task = Task(goal_id=goal_id, milestone_id=first.id, title="Movable")
    _commit(db_session, task)

    task.milestone_id = None  # unassign
    db_session.commit()
    assert db_session.get(Task, task.id).milestone_id is None

    task.milestone_id = second.id  # reassign
    db_session.commit()
    assert db_session.get(Task, task.id).milestone_id == second.id


# --- CHECK constraints ---------------------------------------------------------------------


@pytest.mark.parametrize("priority", [1, 2, 3, 4, 5])
def test_priority_in_range_is_accepted(db_session: Session, goal_id: uuid.UUID, priority: int) -> None:
    _commit(db_session, Task(goal_id=goal_id, title="p", priority=priority))


@pytest.mark.parametrize("priority", [-1, 0, 6, 99])
def test_priority_out_of_range_is_rejected(db_session: Session, goal_id: uuid.UUID, priority: int) -> None:
    _assert_rejected(db_session, Task(goal_id=goal_id, title="p", priority=priority))


@pytest.mark.parametrize("minutes", [1, 60, 1440])
def test_positive_estimated_minutes_are_accepted(db_session: Session, goal_id: uuid.UUID, minutes: int) -> None:
    _commit(db_session, Task(goal_id=goal_id, title="m", estimated_minutes=minutes))


@pytest.mark.parametrize("minutes", [0, -1, -60])
def test_non_positive_estimated_minutes_are_rejected(db_session: Session, goal_id: uuid.UUID, minutes: int) -> None:
    _assert_rejected(db_session, Task(goal_id=goal_id, title="m", estimated_minutes=minutes))


@pytest.mark.parametrize("status", TASK_STATUSES)
def test_every_valid_status_is_accepted(db_session: Session, goal_id: uuid.UUID, status: str) -> None:
    _commit(db_session, Task(goal_id=goal_id, title="s", status=status))


@pytest.mark.parametrize("status", ["pending", "blocked", "garbage", "Completed", ""])
def test_invalid_status_is_rejected(db_session: Session, goal_id: uuid.UUID, status: str) -> None:
    # "pending" is the legacy pre-Phase-8 default and must no longer be storable.
    _assert_rejected(db_session, Task(goal_id=goal_id, title="s", status=status))


@pytest.mark.parametrize("position", [0, 1, 999])
def test_non_negative_position_is_accepted(db_session: Session, goal_id: uuid.UUID, position: int) -> None:
    _commit(db_session, Task(goal_id=goal_id, title="pos", position=position))


@pytest.mark.parametrize("position", [-1, -100])
def test_negative_position_is_rejected(db_session: Session, goal_id: uuid.UUID, position: int) -> None:
    _assert_rejected(db_session, Task(goal_id=goal_id, title="pos", position=position))


@pytest.mark.parametrize(
    ("start", "due"),
    [
        (date(2027, 1, 1), date(2027, 1, 2)),
        (date(2027, 1, 1), date(2027, 1, 1)),
        (date(2027, 1, 1), None),
        (None, date(2027, 1, 1)),
        (None, None),
    ],
)
def test_consistent_dates_are_accepted(
    db_session: Session, goal_id: uuid.UUID, start: date | None, due: date | None
) -> None:
    _commit(db_session, Task(goal_id=goal_id, title="d", start_date=start, due_date=due))


def test_start_date_after_due_date_is_rejected(db_session: Session, goal_id: uuid.UUID) -> None:
    _assert_rejected(
        db_session, Task(goal_id=goal_id, title="d", start_date=date(2027, 1, 2), due_date=date(2027, 1, 1))
    )


# --- ordering, including unassigned tasks --------------------------------------------------


def test_tasks_are_ordered_within_their_own_bucket_including_unassigned(
    db_session: Session, goal_id: uuid.UUID
) -> None:
    first = _milestone(db_session, goal_id, "First")
    second = _milestone(db_session, goal_id, "Second", position=1)
    rows = [
        ("u2", None, 2),
        ("u0", None, 0),
        ("u1", None, 1),
        ("a1", first.id, 1),
        ("a0", first.id, 0),
        ("b0", second.id, 0),  # same position value as a0/u0, but a different bucket
    ]
    _commit(db_session, *(Task(goal_id=goal_id, milestone_id=m, title=t, position=p) for t, m, p in rows))

    def titles(*conditions: object) -> list[str]:
        stmt = select(Task.title).where(Task.goal_id == goal_id, *conditions).order_by(Task.position)
        return list(db_session.scalars(stmt))

    assert titles(Task.milestone_id.is_(None)) == ["u0", "u1", "u2"]
    assert titles(Task.milestone_id == first.id) == ["a0", "a1"]
    assert titles(Task.milestone_id == second.id) == ["b0"]

    # The "next position" lookup works for the unassigned bucket exactly as for a milestone
    next_unassigned = db_session.scalar(
        select(func.max(Task.position)).where(Task.goal_id == goal_id, Task.milestone_id.is_(None))
    )
    assert next_unassigned == 2


def test_positions_are_not_unique_matching_milestone_behaviour(db_session: Session, goal_id: uuid.UUID) -> None:
    _commit(
        db_session,
        Task(goal_id=goal_id, title="one", position=0),
        Task(goal_id=goal_id, title="two", position=0),
    )
    assert db_session.scalar(select(func.count()).select_from(Task).where(Task.goal_id == goal_id)) == 2


# --- dependencies --------------------------------------------------------------------------


def _two_tasks(db_session: Session, goal_id: uuid.UUID) -> tuple[Task, Task]:
    a, b = Task(goal_id=goal_id, title="A"), Task(goal_id=goal_id, title="B")
    _commit(db_session, a, b)
    return a, b


def test_duplicate_dependency_pair_is_rejected(db_session: Session, goal_id: uuid.UUID) -> None:
    a, b = _two_tasks(db_session, goal_id)
    _commit(db_session, TaskDependency(predecessor_task_id=a.id, successor_task_id=b.id))
    _assert_rejected(db_session, TaskDependency(predecessor_task_id=a.id, successor_task_id=b.id))


def test_database_alone_does_not_prevent_cycles(db_session: Session, goal_id: uuid.UUID) -> None:
    """Documents a boundary: cycle prevention is a service-layer responsibility (with a goal lock),
    because a CHECK/UNIQUE constraint cannot express graph acyclicity."""
    a, b = _two_tasks(db_session, goal_id)
    _commit(
        db_session,
        TaskDependency(predecessor_task_id=a.id, successor_task_id=b.id),
        TaskDependency(predecessor_task_id=b.id, successor_task_id=a.id),
    )
    assert db_session.scalar(select(func.count()).select_from(TaskDependency)) == 2


# --- cascade behaviour ---------------------------------------------------------------------


def test_deleting_a_task_removes_its_dependencies(db_session: Session, goal_id: uuid.UUID) -> None:
    a, b = _two_tasks(db_session, goal_id)
    _commit(db_session, TaskDependency(predecessor_task_id=a.id, successor_task_id=b.id))

    db_session.delete(a)
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(TaskDependency)) == 0
    assert db_session.get(Task, b.id) is not None


def test_deleting_a_goal_removes_its_tasks_and_dependencies(db_session: Session, goal_id: uuid.UUID) -> None:
    a, b = _two_tasks(db_session, goal_id)
    _commit(db_session, TaskDependency(predecessor_task_id=a.id, successor_task_id=b.id))

    db_session.delete(db_session.get(Goal, goal_id))
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(Task)) == 0
    assert db_session.scalar(select(func.count()).select_from(TaskDependency)) == 0


def test_deleting_a_milestone_unassigns_its_tasks_via_the_orm(db_session: Session, goal_id: uuid.UUID) -> None:
    milestone = _milestone(db_session, goal_id, "Doomed")
    task = Task(goal_id=goal_id, milestone_id=milestone.id, title="Survivor")
    _commit(db_session, task)

    db_session.delete(milestone)
    db_session.commit()

    survivor = db_session.get(Task, task.id)
    assert survivor is not None and survivor.milestone_id is None


def test_deleting_a_milestone_unassigns_its_tasks_at_the_database_level(
    db_session: Session, goal_id: uuid.UUID
) -> None:
    """A Core DELETE bypasses ORM relationship handling, so this proves ON DELETE SET NULL itself."""
    milestone = _milestone(db_session, goal_id, "Doomed")
    task = Task(goal_id=goal_id, milestone_id=milestone.id, title="Survivor")
    _commit(db_session, task)

    db_session.execute(delete(Milestone).where(Milestone.id == milestone.id))
    db_session.commit()
    db_session.expire_all()

    survivor = db_session.get(Task, task.id)
    assert survivor is not None and survivor.milestone_id is None


# --- schema inventory (also guards the migration against drifting from the model) ----------


def test_schema_contains_phase8_columns_constraints_and_indexes(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())

    columns = {column["name"] for column in inspector.get_columns("tasks")}
    assert {"position", "start_date", "due_date", "completed_at"} <= columns
    assert "deadline" not in columns

    checks = {constraint["name"] for constraint in inspector.get_check_constraints("tasks")}
    assert checks >= {
        "ck_tasks_priority_range",
        "ck_tasks_estimated_minutes_positive",
        "ck_tasks_status_valid",
        "ck_tasks_position_non_negative",
        "ck_tasks_date_order",
    }

    indexes = {index["name"]: index["column_names"] for index in inspector.get_indexes("tasks")}
    assert indexes["ix_tasks_goal_status"] == ["goal_id", "status"]
    assert indexes["ix_tasks_milestone_position"] == ["milestone_id", "position"]
    assert indexes["ix_tasks_goal_milestone_position"] == ["goal_id", "milestone_id", "position"]

    dependency_indexes = {i["name"]: i["column_names"] for i in inspector.get_indexes("task_dependencies")}
    assert dependency_indexes["ix_task_dependencies_successor"] == ["successor_task_id"]
