import uuid
from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.task import TaskCreateRequest, TaskDependencyCreateRequest, TaskStatus, TaskUpdateRequest


# --- create ---------------------------------------------------------------------------------


def test_create_defaults() -> None:
    task = TaskCreateRequest(title="Write")
    assert (task.estimated_minutes, task.priority, task.status, task.milestone_id, task.position) == (
        60, 3, TaskStatus.not_started, None, None,
    )


def test_create_strips_title_and_blanks_description() -> None:
    task = TaskCreateRequest(title="  Write  ", description="   ")
    assert task.title == "Write" and task.description is None


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_create_rejects_bad_titles(title: str) -> None:
    with pytest.raises(ValidationError):
        TaskCreateRequest(title=title)


@pytest.mark.parametrize("field", ["priority", "estimated_minutes", "position"])
@pytest.mark.parametrize("value", [-5, 0, 6, 1441])
def test_create_rejects_out_of_range_numbers(field: str, value: int) -> None:
    bounds = {"priority": (1, 5), "estimated_minutes": (1, 1440), "position": (0, None)}[field]
    low, high = bounds
    invalid = value < low or (high is not None and value > high)
    if invalid:
        with pytest.raises(ValidationError):
            TaskCreateRequest(title="t", **{field: value})
    else:
        TaskCreateRequest(title="t", **{field: value})


def test_create_rejects_start_after_due() -> None:
    with pytest.raises(ValidationError, match="due_date must be on or after start_date"):
        TaskCreateRequest(title="t", start_date=date(2027, 1, 2), due_date=date(2027, 1, 1))


def test_create_rejects_unknown_status() -> None:
    with pytest.raises(ValidationError):
        TaskCreateRequest(title="t", status="blocked")  # blocked is derived, never stored


# --- update ---------------------------------------------------------------------------------


@pytest.mark.parametrize("field", ["title", "estimated_minutes", "priority", "position", "status"])
def test_update_rejects_explicit_null_on_required_fields(field: str) -> None:
    with pytest.raises(ValidationError, match=f"{field} cannot be null"):
        TaskUpdateRequest(**{field: None})


@pytest.mark.parametrize("field", ["description", "milestone_id", "start_date", "due_date"])
def test_update_allows_explicit_null_on_nullable_fields(field: str) -> None:
    update = TaskUpdateRequest(**{field: None})
    assert field in update.model_fields_set  # "set to null" is distinguishable from "omitted"
    assert update.model_dump(exclude_unset=True) == {field: None}


def test_update_omitted_fields_are_not_in_the_dump() -> None:
    assert TaskUpdateRequest().model_dump(exclude_unset=True) == {}
    assert TaskUpdateRequest(title="  New  ").model_dump(exclude_unset=True) == {"title": "New"}


def test_update_rejects_blank_title_and_bad_dates() -> None:
    with pytest.raises(ValidationError):
        TaskUpdateRequest(title="   ")
    with pytest.raises(ValidationError):
        TaskUpdateRequest(start_date=date(2027, 1, 2), due_date=date(2027, 1, 1))


def test_update_accepts_a_milestone_id() -> None:
    milestone_id = uuid.uuid4()
    assert TaskUpdateRequest(milestone_id=milestone_id).model_dump(exclude_unset=True) == {"milestone_id": milestone_id}


# --- dependency -----------------------------------------------------------------------------


def test_dependency_request_requires_a_valid_uuid() -> None:
    with pytest.raises(ValidationError):
        TaskDependencyCreateRequest(predecessor_task_id="not-a-uuid")
    assert TaskDependencyCreateRequest(predecessor_task_id=uuid.uuid4()).predecessor_task_id
