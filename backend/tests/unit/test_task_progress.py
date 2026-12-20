import pytest

from app.services.task_progress import summarize_progress


def test_empty_group_has_zero_progress() -> None:
    summary = summarize_progress([])
    assert (summary.total_count, summary.active_count, summary.completed_count, summary.progress_percentage) == (0, 0, 0, 0)


def test_only_cancelled_tasks_count_as_zero_progress_not_a_division_error() -> None:
    summary = summarize_progress(["cancelled", "cancelled"])
    assert (summary.total_count, summary.active_count, summary.progress_percentage) == (2, 0, 0)


def test_cancelled_tasks_are_excluded_from_the_denominator() -> None:
    summary = summarize_progress(["completed", "cancelled"])
    assert (summary.active_count, summary.completed_count, summary.progress_percentage) == (1, 1, 100)


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        (["not_started"], 0),
        (["completed"], 100),
        (["completed", "not_started", "in_progress"], 33),
        (["completed", "completed", "not_started"], 67),
        (["completed"] + ["not_started"] * 7, 12),  # 12.5% -> half-to-even, same rule as milestones
        (["completed"] * 3 + ["not_started"] * 5, 38),  # 37.5% -> 38
    ],
)
def test_percentage_matches_the_milestone_rounding_rule(statuses: list[str], expected: int) -> None:
    assert summarize_progress(statuses).progress_percentage == expected


def test_accepts_any_iterable() -> None:
    assert summarize_progress(status for status in ["completed", "not_started"]).progress_percentage == 50
