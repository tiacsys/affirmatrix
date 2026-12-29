"""A graph as facts, with the names that ``verdict.lp`` describes."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

from affirmatrix._rules import Term
from affirmatrix.graph import Graph
from affirmatrix.records import LinkState


def facts_of(
    graph: Graph, *, current_revision: str | None = None, evaluation_date: date | None = None
) -> Iterator[Term]:
    """The whole graph as facts, with the names that ``verdict.lp`` describes.

    A link with an end that is absent from the graph is broken, also if its record says
    something else.
    """
    for local_id in sorted(graph.node_ids()):
        node = graph.node(local_id)
        yield Term("node", (local_id, node.kind))
        if node.result is not None:
            yield Term("result", (local_id, node.result.value))
        if node.revision is not None:
            yield Term("revision", (local_id, node.revision))
        if node.expiry is not None:
            yield Term("expiry", (local_id, _day(node.expiry)))
    for edge in graph.edges:
        state = LinkState.BROKEN if graph.has_absent_end(edge) else edge.state
        yield Term("link", (edge.from_id, edge.kind, edge.to_id, state.value))
    if current_revision is not None:
        yield Term("current_revision", (current_revision,))
    if evaluation_date is not None:
        yield Term("evaluation_date", (_day(evaluation_date),))


def _day(day: date) -> int:
    """The day as a number that grows with time: 28 December 2026 is 20261228.

    A number has an order that a reader of the rules knows. For two texts, the order is a
    choice of clingo.
    """
    return day.year * 10_000 + day.month * 100 + day.day


__all__ = ["facts_of"]
