"""Concurrency tests for the task dependency graph. PostgreSQL only.

SQLite ignores ``SELECT ... FOR UPDATE``, so these tests are skipped unless TEST_DATABASE_URL points
at a PostgreSQL test database (see tests/conftest.py). They call the services directly with separate
sessions, one per thread, the way separate HTTP requests would.

Interleaving is made deterministic instead of sleep-based: a hook keeps the FIRST request inside its
critical section (after it has taken the goal lock and performed its check, before it commits) until
the SECOND request has started. Without the goal lock the second request would sail through on stale
data and the graph invariants below would break.
"""

import random
import threading
import time
import uuid
from collections.abc import Callable
from typing import Any

import networkx as nx
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.exceptions import PlanovaException
from app.database.base import Base
from app.models import Goal, Task, TaskDependency, User
from app.schemas.task import TaskStatus, TaskUpdateRequest
from app.services import task_dependency_service, task_service
from app.services.task_graph import is_resolved


@pytest.fixture()
def engine(postgres_engine):
    Base.metadata.create_all(postgres_engine)
    return postgres_engine  # emptied again by the postgres_engine fixture afterwards


def seed(engine, statuses: dict[str, str], edges: list[tuple[str, str]] = ()) -> tuple[uuid.UUID, uuid.UUID, dict[str, uuid.UUID]]:
    """Create a user, a goal and named tasks; ``edges`` are (predecessor_name, successor_name)."""
    with Session(engine) as db:
        user = User(email=f"{uuid.uuid4()}@planova.dev", password_hash="x", full_name="Concurrency")
        db.add(user)
        db.flush()
        goal = Goal(user_id=user.id, title="Goal")
        db.add(goal)
        db.flush()
        tasks = {name: Task(goal_id=goal.id, title=name, status=status) for name, status in statuses.items()}
        db.add_all(tasks.values())
        db.flush()
        db.add_all(TaskDependency(predecessor_task_id=tasks[p].id, successor_task_id=tasks[s].id) for p, s in edges)
        db.commit()
        return user.id, goal.id, {name: task.id for name, task in tasks.items()}


class HoldFirstCall:
    """Wrap ``real`` so the first caller stays inside its critical section for ``hold`` seconds."""

    def __init__(self, real: Callable[..., Any], hold: float = 1.0) -> None:
        self.real, self.hold = real, hold
        self.entered = threading.Event()
        self._guard = threading.Lock()
        self._first = True

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        try:
            return self.real(*args, **kwargs)
        finally:
            # Also when the real function raises (a rejected request): the request is still inside
            # its critical section, holding the goal lock, until the exception unwinds.
            with self._guard:
                first, self._first = self._first, False
            if first:
                self.entered.set()
                time.sleep(self.hold)


def run_two(engine, first: Callable[[Session], Any], second: Callable[[Session], Any], hook: HoldFirstCall) -> dict[str, tuple]:
    """Run ``first``, then start ``second`` only once ``first`` is inside its critical section."""
    outcomes: dict[str, tuple] = {}

    def worker(name: str, operation: Callable[[Session], Any], wait_for: threading.Event | None) -> None:
        if wait_for is not None and not wait_for.wait(15):
            outcomes[name] = ("error", "the first request never reached its critical section")
            return
        with Session(engine) as db:
            try:
                operation(db)
                outcomes[name] = ("ok", None)
            except PlanovaException as rejection:
                outcomes[name] = ("rejected", rejection.code)
            except BaseException as error:  # noqa: BLE001 - any other failure is a test failure
                outcomes[name] = ("error", repr(error))

    threads = [
        threading.Thread(target=worker, args=("first", first, None)),
        threading.Thread(target=worker, args=("second", second, hook.entered)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not any(thread.is_alive() for thread in threads), "a request hung (deadlock or lost lock release)"
    return outcomes


def assert_graph_is_consistent(engine, goal_id: uuid.UUID) -> None:
    """The two invariants the goal lock protects."""
    with Session(engine) as db:
        tasks = {task.id: task for task in db.scalars(select(Task).where(Task.goal_id == goal_id))}
        edges = [
            (edge.predecessor_task_id, edge.successor_task_id)
            for edge in db.scalars(select(TaskDependency))
            if edge.predecessor_task_id in tasks
        ]
    graph = nx.DiGraph(edges)
    assert nx.is_directed_acyclic_graph(graph), "a dependency cycle was committed"
    for predecessor_id, successor_id in edges:
        if tasks[successor_id].status == "completed":
            assert is_resolved(tasks[predecessor_id].status), (
                f"completed task '{tasks[successor_id].title}' has an unfinished prerequisite "
                f"'{tasks[predecessor_id].title}'"
            )


def edge_count(engine) -> int:
    with Session(engine) as db:
        return len(db.scalars(select(TaskDependency)).all())


def test_the_database_uses_read_committed_isolation(engine) -> None:
    """The lock protocol relies on each statement seeing what the previous lock holder committed."""
    with engine.connect() as connection:
        assert connection.execute(text("SHOW transaction_isolation")).scalar_one() == "read committed"


# --- the races ----------------------------------------------------------------------------------


def test_opposite_dependencies_added_concurrently_cannot_form_a_cycle(engine, monkeypatch) -> None:
    user_id, goal_id, t = seed(engine, {"A": "not_started", "B": "not_started"})
    hook = HoldFirstCall(task_dependency_service.find_cycle_path)
    monkeypatch.setattr(task_dependency_service, "find_cycle_path", hook)

    outcomes = run_two(
        engine,
        first=lambda db: task_dependency_service.add_dependency(db, user_id, t["B"], t["A"]),  # B after A
        second=lambda db: task_dependency_service.add_dependency(db, user_id, t["A"], t["B"]),  # A after B
        hook=hook,
    )

    assert outcomes == {"first": ("ok", None), "second": ("rejected", "dependency_cycle")}
    assert edge_count(engine) == 1
    assert_graph_is_consistent(engine, goal_id)


def test_completing_a_task_while_an_unfinished_predecessor_is_added_stays_consistent(engine, monkeypatch) -> None:
    user_id, goal_id, t = seed(
        engine, {"P": "completed", "Q": "not_started", "S": "not_started"}, edges=[("P", "S")]
    )
    hook = HoldFirstCall(task_service._enforce_status_transition)
    monkeypatch.setattr(task_service, "_enforce_status_transition", hook)

    outcomes = run_two(
        engine,
        first=lambda db: task_service.update_task(db, user_id, t["S"], TaskUpdateRequest(status=TaskStatus.completed)),
        second=lambda db: task_dependency_service.add_dependency(db, user_id, t["S"], t["Q"]),  # Q -> S
        hook=hook,
    )

    assert outcomes == {"first": ("ok", None), "second": ("rejected", "successor_already_completed")}
    assert_graph_is_consistent(engine, goal_id)


def test_adding_an_unfinished_predecessor_while_the_task_is_being_completed_stays_consistent(engine, monkeypatch) -> None:
    user_id, goal_id, t = seed(
        engine, {"P": "completed", "Q": "not_started", "S": "not_started"}, edges=[("P", "S")]
    )
    hook = HoldFirstCall(task_dependency_service.find_cycle_path)
    monkeypatch.setattr(task_dependency_service, "find_cycle_path", hook)

    outcomes = run_two(
        engine,
        first=lambda db: task_dependency_service.add_dependency(db, user_id, t["S"], t["Q"]),  # Q -> S
        second=lambda db: task_service.update_task(db, user_id, t["S"], TaskUpdateRequest(status=TaskStatus.completed)),
        hook=hook,
    )

    assert outcomes == {"first": ("ok", None), "second": ("rejected", "task_blocked")}
    assert_graph_is_consistent(engine, goal_id)


def test_reopening_a_predecessor_while_its_successor_is_completed_stays_consistent(engine, monkeypatch) -> None:
    user_id, goal_id, t = seed(engine, {"P": "completed", "S": "not_started"}, edges=[("P", "S")])
    hook = HoldFirstCall(task_service._enforce_status_transition)
    monkeypatch.setattr(task_service, "_enforce_status_transition", hook)

    outcomes = run_two(
        engine,
        first=lambda db: task_service.update_task(db, user_id, t["P"], TaskUpdateRequest(status=TaskStatus.not_started)),
        second=lambda db: task_service.update_task(db, user_id, t["S"], TaskUpdateRequest(status=TaskStatus.completed)),
        hook=hook,
    )

    assert outcomes == {"first": ("ok", None), "second": ("rejected", "task_blocked")}
    assert_graph_is_consistent(engine, goal_id)


def test_deleting_a_task_while_its_successor_is_being_completed_stays_consistent(engine, monkeypatch) -> None:
    user_id, goal_id, t = seed(engine, {"P": "not_started", "S": "not_started"}, edges=[("P", "S")])
    hook = HoldFirstCall(task_service._enforce_status_transition)
    monkeypatch.setattr(task_service, "_enforce_status_transition", hook)

    # S's completion check sees P unfinished and rejects; the concurrent delete of P must not corrupt anything
    outcomes = run_two(
        engine,
        first=lambda db: task_service.update_task(db, user_id, t["S"], TaskUpdateRequest(status=TaskStatus.completed)),
        second=lambda db: task_service.delete_task(db, user_id, t["P"]),
        hook=hook,
    )

    assert outcomes["first"] == ("rejected", "task_blocked")
    assert outcomes["second"] == ("ok", None)
    assert_graph_is_consistent(engine, goal_id)


# --- lock hygiene ---------------------------------------------------------------------------------


def test_a_rejected_request_releases_the_goal_lock_immediately(engine) -> None:
    user_id, _goal_id, t = seed(engine, {"A": "not_started", "B": "not_started"}, edges=[("A", "B")])

    lingering = Session(engine)  # deliberately NOT closed while the second request runs
    try:
        with pytest.raises(PlanovaException) as rejection:
            task_dependency_service.add_dependency(lingering, user_id, t["A"], t["B"])  # would close a cycle
        assert rejection.value.code == "dependency_cycle"

        finished = threading.Event()

        def next_request() -> None:
            with Session(engine) as db:
                task_service.update_task(db, user_id, t["A"], TaskUpdateRequest(status=TaskStatus.in_progress))
            finished.set()

        worker = threading.Thread(target=next_request)
        worker.start()
        assert finished.wait(10), "the goal lock was still held after the first request was rejected"
        worker.join()
    finally:
        lingering.close()


def test_requests_for_different_goals_do_not_block_each_other(engine, monkeypatch) -> None:
    user_one, _g1, first_tasks = seed(engine, {"A": "not_started", "B": "not_started"})
    user_two, _g2, second_tasks = seed(engine, {"C": "not_started", "D": "not_started"})
    hook = HoldFirstCall(task_dependency_service.find_cycle_path, hold=3.0)
    monkeypatch.setattr(task_dependency_service, "find_cycle_path", hook)

    started = time.monotonic()
    outcomes = run_two(
        engine,
        first=lambda db: task_dependency_service.add_dependency(db, user_one, first_tasks["B"], first_tasks["A"]),
        second=lambda db: task_dependency_service.add_dependency(db, user_two, second_tasks["D"], second_tasks["C"]),
        hook=hook,
    )

    assert outcomes == {"first": ("ok", None), "second": ("ok", None)}
    # the second request finished while the first was still holding ITS goal; total time ~ one hold
    assert time.monotonic() - started < 6.0


# --- stress -----------------------------------------------------------------------------------------


def test_many_concurrent_mixed_operations_never_deadlock_or_break_the_graph(engine) -> None:
    names = [f"T{i}" for i in range(7)]
    user_id, goal_id, t = seed(engine, {name: "not_started" for name in names})
    statuses = list(TaskStatus)
    failures: list[str] = []

    def worker(seed_value: int) -> None:
        rng = random.Random(seed_value)
        with Session(engine) as db:
            for _ in range(14):
                try:
                    if rng.random() < 0.55:
                        successor, predecessor = rng.sample(names, 2)
                        task_dependency_service.add_dependency(db, user_id, t[successor], t[predecessor])
                    else:
                        task_service.update_task(
                            db, user_id, t[rng.choice(names)], TaskUpdateRequest(status=rng.choice(statuses))
                        )
                except PlanovaException:
                    pass  # a legitimate rejection (cycle, blocked, duplicate, ...)
                except BaseException as error:  # noqa: BLE001 - deadlocks and the like must fail the test
                    failures.append(repr(error))
                    return

    threads = [threading.Thread(target=worker, args=(seed_value,)) for seed_value in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert not any(thread.is_alive() for thread in threads), "a worker hung (deadlock)"
    assert failures == []
    assert_graph_is_consistent(engine, goal_id)
    assert edge_count(engine) > 0  # the workload actually built a graph
