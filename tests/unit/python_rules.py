"""The verdict on satisfaction in Python, for a comparison with ``verdict.lp``.

The rules in ``verdict.lp`` decide the verdict (ADR-0021). This module decides it a
second time without them: it walks the refines relation and asks the leaf and non-leaf
rules in Python. The developer tests compare the two answers. The module never asks the
rules engine, so an error in one of the two shows as a difference.
"""

from __future__ import annotations

from affirmatrix import satisfaction
from affirmatrix.graph import Graph


def evaluate(graph: Graph) -> satisfaction.Verdict:
    """The verdict for every requirement, and the outcomes that are not complete."""
    requirement_ids = frozenset(node.local_id for node in graph.nodes_of_kind("Requirement"))
    verdicts: dict[str, bool] = {}
    for root_id in sorted(requirement_ids):
        _judge_subtree(graph, root_id, requirement_ids, verdicts)
    return satisfaction.Verdict(satisfaction=verdicts, discarded_outcomes=_discarded(graph))


def _judge_subtree(
    graph: Graph, root_id: str, requirement_ids: frozenset[str], verdicts: dict[str, bool]
) -> None:
    """Judge one requirement and everything under it, children first, without recursion."""
    stack = [root_id]
    while stack:
        current = stack[-1]
        if current in verdicts:
            stack.pop()
            continue
        refiners = {edge.from_id for edge in graph.incoming(current, "Refines")}
        waiting = sorted((refiners & requirement_ids) - verdicts.keys())
        if waiting:
            stack.extend(waiting)
            continue
        stack.pop()
        if refiners:
            verdicts[current] = satisfaction.non_leaf_satisfied(graph, current, verdicts)
        else:
            verdicts[current] = satisfaction.leaf_satisfied(graph, current)


def _discarded(graph: Graph) -> frozenset[str]:
    """Every outcome that does not both confirm a test and witness an implementation."""
    return frozenset(
        node.local_id
        for node in graph.nodes_of_kind("TestOutcome")
        if not (
            graph.outgoing(node.local_id, "Confirms") and graph.outgoing(node.local_id, "Witnesses")
        )
    )
