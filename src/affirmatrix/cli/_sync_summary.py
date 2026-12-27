"""What ``case sync`` says it did: the counts, the edges to affirm and the configuration.

Every number is taken from the records the sync has read and written, so the
case is not read again. Which edge can be affirmed is the rule of
:func:`affirmatrix.affirmation.affirmable`, the same one that ``edge show
--needs-affirmation`` uses.
"""

from __future__ import annotations

import argparse
import shlex
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from affirmatrix import affirmation
from affirmatrix.config import LOCAL_FILE, PROJECT_FILE
from affirmatrix.records import EdgeRecord, EdgeReference, NodeRecord


@dataclass(frozen=True, slots=True)
class Summary:
    """The counts of one sync. ``*_held`` counts the case after the removals."""

    nodes_new: int
    nodes_changed: int
    nodes_removed: int
    nodes_held: int
    edges_new: int
    edges_removed: int
    edges_new_state: int
    edges_held: int
    affirmable: int


def summarize(
    *,
    recorded_nodes: Iterable[NodeRecord],
    recorded_edges: Iterable[EdgeRecord],
    written_nodes: Iterable[NodeRecord],
    written_edges: Iterable[EdgeRecord],
    removed_nodes: Iterable[NodeRecord],
    removed_edges: Iterable[EdgeRecord],
) -> Summary:
    """Count what a sync does to the records that the case held before it.

    :implements: SEG-SREQ-395
    :implements: SEG-SREQ-396
    :implements: SEG-SREQ-397

    A node is new when the case held no node of its identifier, and changed when
    a content hash differs from the recorded one. An anchor or an extraction
    revision alone does not change it. An edge has a new state when the written
    state differs from the recorded one; a new edge is not counted there.
    """
    recorded_nodes = list(recorded_nodes)
    hashes = {node.local_id: node.content_hashes for node in recorded_nodes}
    written_nodes = list(written_nodes)
    nodes_held = {(node.kind, node.local_id) for node in [*recorded_nodes, *written_nodes]}
    removed_nodes = {(node.kind, node.local_id) for node in removed_nodes}

    states = {_reference(edge): edge.state for edge in recorded_edges}
    written = {_reference(edge): edge for edge in written_edges}
    removed_edges = {_reference(edge) for edge in removed_edges}

    return Summary(
        nodes_new=sum(node.local_id not in hashes for node in written_nodes),
        nodes_changed=sum(
            node.local_id in hashes and node.content_hashes != hashes[node.local_id]
            for node in written_nodes
        ),
        nodes_removed=len(removed_nodes),
        nodes_held=len(nodes_held - removed_nodes),
        edges_new=len(written.keys() - states.keys()),
        edges_removed=len(removed_edges),
        edges_new_state=sum(
            reference in states and edge.state != states[reference]
            for reference, edge in written.items()
        ),
        edges_held=len((states.keys() | written.keys()) - removed_edges),
        affirmable=sum(affirmation.affirmable(edge.state, edge.kind) for edge in written.values()),
    )


def configuration(case: Path) -> str:
    """The files of the configuration that the sync used: the project layer, and the local one.

    :implements: SEG-SREQ-399
    """
    layers = [case / PROJECT_FILE, case / LOCAL_FILE]
    return " and ".join(str(layer) for layer in layers if layer.exists())


def listing_command(args: argparse.Namespace) -> str:
    """The command that lists the affirmable edges of the same case.

    :implements: SEG-SREQ-397

    It repeats ``--case``, ``--current``, every ``--input`` and every
    ``--accept-build`` with the values the
    operator gave, quoted for a shell, and none that the operator did not give.
    """
    words = ["affirmatrix"]
    words += _option("--case", getattr(args, "case", None))
    words += ["edge", "show", "--needs-affirmation"]
    words += _option("--current", args.current)
    for location in args.input:
        words += _option("--input", location)
    for build in args.accept_build:
        words += _option("--accept-build", build)
    return " ".join(words)


def text_lines(summary: Summary, args: argparse.Namespace, case: Path) -> list[str]:
    """The lines that end the output of a sync.

    :implements: SEG-SREQ-395
    :implements: SEG-SREQ-396
    :implements: SEG-SREQ-397
    :implements: SEG-SREQ-399
    """
    lines = [
        f"synced {case} with {configuration(case)}",
        f"  items: {summary.nodes_new} new, {summary.nodes_changed} changed, "
        f"{summary.nodes_removed} removed ({summary.nodes_held} in the case)",
        f"  links: {summary.edges_new} new, {summary.edges_removed} removed, "
        f"{summary.edges_new_state} with a new state ({summary.edges_held} in the case)",
    ]
    if not summary.affirmable:
        return [*lines, "  no link needs an affirmation"]
    needs = "link needs" if summary.affirmable == 1 else "links need"
    return [
        *lines,
        f"  {summary.affirmable} {needs} an affirmation. To list them:",
        f"    {listing_command(args)}",
    ]


def _option(name: str, value: str | None) -> list[str]:
    if value is None:
        return []
    # A value that starts with a hyphen is read as an option unless it is joined.
    if value.startswith("-"):
        return [f"{name}={shlex.quote(value)}"]
    return [name, shlex.quote(value)]


def _reference(edge: EdgeRecord) -> EdgeReference:
    return EdgeReference(kind=edge.kind, from_id=edge.from_id, to_id=edge.to_id)


__all__ = ["Summary", "configuration", "listing_command", "summarize", "text_lines"]
