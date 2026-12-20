import uuid

import pytest

from app.services.task_graph import find_cycle_path, is_resolved


def ids(count: int) -> list[uuid.UUID]:
    return [uuid.uuid4() for _ in range(count)]


def test_self_dependency_is_a_cycle() -> None:
    (a,) = ids(1)
    assert find_cycle_path([], a, a) == [a]


def test_two_node_cycle_returns_the_closing_path() -> None:
    a, b = ids(2)
    # existing: a -> b. Adding b -> a closes the loop; path runs successor(a) .. predecessor(b)
    assert find_cycle_path([(a, b)], predecessor=b, successor=a) == [a, b]


def test_three_node_chain_cycle() -> None:
    a, b, c = ids(3)
    assert find_cycle_path([(a, b), (b, c)], predecessor=c, successor=a) == [a, b, c]


def test_diamond_is_not_a_cycle() -> None:
    a, b, c, d = ids(4)
    assert find_cycle_path([(a, b), (a, c), (b, d), (c, d)], predecessor=a, successor=d) is None


def test_forward_edge_on_a_chain_is_not_a_cycle() -> None:
    a, b, c = ids(3)
    assert find_cycle_path([(a, b), (b, c)], predecessor=a, successor=c) is None


def test_disjoint_graphs_and_unknown_nodes_are_not_cycles() -> None:
    a, b, c, d, x, y = ids(6)
    assert find_cycle_path([(a, b), (c, d)], predecessor=x, successor=y) is None
    assert find_cycle_path([(a, b)], predecessor=c, successor=a) is None


def test_the_shortest_cycle_path_is_reported() -> None:
    a, b, c, d = ids(4)
    # a -> b -> d  and  a -> c -> b -> d are both routes to d; shortest wins
    path = find_cycle_path([(a, b), (b, d), (a, c), (c, b)], predecessor=d, successor=a)
    assert path == [a, b, d]


def test_a_long_chain_does_not_hit_recursion_limits() -> None:
    nodes = ids(2000)
    edges = list(zip(nodes, nodes[1:]))
    path = find_cycle_path(edges, predecessor=nodes[-1], successor=nodes[0])
    assert path is not None and len(path) == 2000
    assert path[0] == nodes[0] and path[-1] == nodes[-1]


@pytest.mark.parametrize(("status", "expected"), [("completed", True), ("cancelled", True), ("not_started", False), ("in_progress", False)])
def test_resolved_statuses(status: str, expected: bool) -> None:
    assert is_resolved(status) is expected
