"""Pure task-dependency graph rules (no database, no HTTP).

An edge ``(predecessor, successor)`` means the successor cannot be completed before the
predecessor is resolved. Kept free of I/O so the same logic can be reused by the scheduler.
"""

import uuid
from collections.abc import Iterable

import networkx as nx

# A predecessor in one of these statuses no longer blocks its successors. A cancelled
# predecessor must not block forever, because it can never be completed.
RESOLVED_STATUSES = frozenset({"completed", "cancelled"})

Edge = tuple[uuid.UUID, uuid.UUID]


def is_resolved(status: str) -> bool:
    return status in RESOLVED_STATUSES


def find_cycle_path(edges: Iterable[Edge], predecessor: uuid.UUID, successor: uuid.UUID) -> list[uuid.UUID] | None:
    """Return the path that would close a cycle if ``predecessor -> successor`` were added, else None.

    Adding the edge creates a cycle exactly when ``successor`` can already reach ``predecessor``.
    The returned path runs ``successor -> ... -> predecessor``; the new edge would then close it
    back to ``successor``. A self-edge returns ``[successor]``. Diamonds (two routes to the same
    node) are NOT cycles.
    """
    if predecessor == successor:
        return [successor]
    graph = nx.DiGraph()
    graph.add_edges_from(edges)
    graph.add_nodes_from((predecessor, successor))
    if nx.has_path(graph, successor, predecessor):
        return list(nx.shortest_path(graph, successor, predecessor))
    return None
