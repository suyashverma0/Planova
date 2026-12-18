from datetime import date, time

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.base import Base
from app.models import Availability, Goal, Milestone, Task, TaskDependency, User


def test_all_core_tables_registered() -> None:
    expected_tables = {
        "users",
        "goals",
        "milestones",
        "tasks",
        "task_dependencies",
        "availabilities",
        "schedules",
        "schedule_versions",
        "schedule_items",
        "progress_records",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_create_user_goal_milestone_and_task(db_session: Session) -> None:
    user = User(
        email="student@planova.dev",
        password_hash="hashed_pw",
        full_name="Test Student",
        timezone="Asia/Kolkata",
        daily_max_minutes=240,
    )
    db_session.add(user)
    db_session.flush()

    goal = Goal(
        user_id=user.id,
        title="Prepare for NIMCET",
        category="academic",
        target_deadline=date(2027, 5, 1),
        priority="high",
    )
    db_session.add(goal)
    db_session.flush()

    milestone = Milestone(goal_id=goal.id, title="Mathematics Foundations", position=1)
    db_session.add(milestone)
    db_session.flush()

    task = Task(
        goal_id=goal.id,
        milestone_id=milestone.id,
        title="Revise Calculus Limits",
        estimated_minutes=90,
        priority=5,
    )
    db_session.add(task)
    db_session.commit()

    assert task.id is not None
    assert task.goal.title == "Prepare for NIMCET"


def test_self_dependency_is_rejected(db_session: Session) -> None:
    user = User(email="dep@planova.dev", password_hash="hashed_pw", full_name="Dep User")
    db_session.add(user)
    db_session.flush()

    goal = Goal(user_id=user.id, title="Learn Python")
    db_session.add(goal)
    db_session.flush()

    task = Task(goal_id=goal.id, title="Basics")
    db_session.add(task)
    db_session.flush()

    bad_dep = TaskDependency(predecessor_task_id=task.id, successor_task_id=task.id)
    db_session.add(bad_dep)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_milestone_invalid_date_range_and_negative_position_rejected(db_session: Session) -> None:
    user = User(email="ms@planova.dev", password_hash="hashed_pw", full_name="MS User")
    db_session.add(user)
    db_session.flush()

    goal = Goal(user_id=user.id, title="Test Goal")
    db_session.add(goal)
    db_session.flush()

    bad_dates = Milestone(
        goal_id=goal.id,
        title="Bad Dates",
        start_date=date(2027, 4, 1),
        target_date=date(2027, 3, 1),
    )
    db_session.add(bad_dates)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_pos = Milestone(goal_id=goal.id, title="Neg Pos", position=-1)
    db_session.add(bad_pos)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_goal_invalid_date_range_rejected(db_session: Session) -> None:
    user = User(email="goaldate@planova.dev", password_hash="hashed_pw", full_name="Date User")
    db_session.add(user)
    db_session.flush()

    bad_goal = Goal(
        user_id=user.id,
        title="Invalid Dates",
        start_date=date(2027, 6, 1),
        target_deadline=date(2027, 5, 1),
    )
    db_session.add(bad_goal)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_milestone_invalid_date_range_and_negative_position_rejected(db_session: Session) -> None:
    user = User(email="ms@planova.dev", password_hash="hashed_pw", full_name="MS User")
    db_session.add(user)
    db_session.flush()

    goal = Goal(user_id=user.id, title="Test Goal")
    db_session.add(goal)
    db_session.flush()

    bad_dates = Milestone(
        goal_id=goal.id,
        title="Bad Dates",
        start_date=date(2027, 4, 1),
        target_date=date(2027, 3, 1),
    )
    db_session.add(bad_dates)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_pos = Milestone(goal_id=goal.id, title="Neg Pos", position=-1)
    db_session.add(bad_pos)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_availability_invalid_time_range_rejected(db_session: Session) -> None:
    user = User(email="avail@planova.dev", password_hash="hashed_pw", full_name="Avail User")
    db_session.add(user)
    db_session.flush()

    bad_slot = Availability(
        user_id=user.id,
        day_of_week=0,
        start_time=time(18, 0),
        end_time=time(17, 0),
    )
    db_session.add(bad_slot)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_milestone_invalid_date_range_and_negative_position_rejected(db_session: Session) -> None:
    user = User(email="ms@planova.dev", password_hash="hashed_pw", full_name="MS User")
    db_session.add(user)
    db_session.flush()

    goal = Goal(user_id=user.id, title="Test Goal")
    db_session.add(goal)
    db_session.flush()

    bad_dates = Milestone(
        goal_id=goal.id,
        title="Bad Dates",
        start_date=date(2027, 4, 1),
        target_date=date(2027, 3, 1),
    )
    db_session.add(bad_dates)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_pos = Milestone(goal_id=goal.id, title="Neg Pos", position=-1)
    db_session.add(bad_pos)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_goal_invalid_date_range_rejected(db_session: Session) -> None:
    user = User(email="goaldate@planova.dev", password_hash="hashed_pw", full_name="Date User")
    db_session.add(user)
    db_session.flush()

    bad_goal = Goal(
        user_id=user.id,
        title="Invalid Dates",
        start_date=date(2027, 6, 1),
        target_deadline=date(2027, 5, 1),
    )
    db_session.add(bad_goal)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_milestone_invalid_date_range_and_negative_position_rejected(db_session: Session) -> None:
    user = User(email="ms@planova.dev", password_hash="hashed_pw", full_name="MS User")
    db_session.add(user)
    db_session.flush()

    goal = Goal(user_id=user.id, title="Test Goal")
    db_session.add(goal)
    db_session.flush()

    bad_dates = Milestone(
        goal_id=goal.id,
        title="Bad Dates",
        start_date=date(2027, 4, 1),
        target_date=date(2027, 3, 1),
    )
    db_session.add(bad_dates)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_pos = Milestone(goal_id=goal.id, title="Neg Pos", position=-1)
    db_session.add(bad_pos)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
