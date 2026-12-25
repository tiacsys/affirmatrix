"""Verification suite for ``graph status`` and a recorded edge that has vanished.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. A
recorded edge has vanished when the current stream does not hold it. An edge
was affirmed when its record carries an edge hash, whatever state the record
names.

The current stream is a small would-be store (see
``vanished_support.vanishing_world``). The case is made by ``case sync``, and
edges are affirmed with ``edge affirm``. An edge vanishes when the store is
rewritten without it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from affirmatrix.records import LinkState

from . import vanished_support as base
from .evidence_support import World, run

_STRICT_VERDICT = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-138: an affirmed edge that vanished does not turn the verdict"
)
_STRICT_STATEMENT = pytest.mark.xfail(
    strict=True,
    reason="SEG-SREQ-381: the listing does not say whether a vanished edge was affirmed",
)
_STRICT_REMOVAL = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-074: case sync keeps a vanished edge"
)

NODES = {
    "Requirement": ["SYS-1", "SREQ-1", "SREQ-2", "SREQ-3", "SREQ-4", "SREQ-5"],
    "Implementation": ["pkg.fn"],
    "TestSpecification": ["TS-1"],
}
FIRST = ("Refines", "SREQ-2", "SYS-1")
SECOND = ("Refines", "SREQ-3", "SYS-1")
THIRD = ("Refines", "SREQ-4", "SYS-1")
FOURTH = ("Refines", "SREQ-5", "SYS-1")
KEPT = [
    ("Refines", "SREQ-1", "SYS-1"),
    ("Verifies", "TS-1", "SREQ-1"),
    ("Implements", "pkg.fn", "SREQ-1"),
]


def _synced(
    capsys, tmp_path: Path, edges: list[base.Edge], affirmed: list[base.Edge] = ()
) -> World:
    world = base.vanishing_world(tmp_path, nodes=NODES, edges=edges)
    assert base.sync(capsys, world)[0] == 0
    for edge in affirmed:
        base.affirm(capsys, world, edge)
    return world


def _text_lines(capsys, world: World, edge: base.Edge) -> str:
    _, out = run(capsys, "graph", "status", *world.args())
    kind, source, target = edge
    (line,) = base.lines_naming(out, (source, target, kind))
    return line


@_STRICT_VERDICT
@pytest.mark.parametrize("others", ["active", "pending"])
def test_a_vanished_affirmed_edge_turns_the_verdict(tmp_path: Path, capsys, others: str) -> None:
    """An affirmed strong edge that has vanished gives exit status 1.

    One Refines edge is affirmed and then leaves the current stream. In one
    case every other strong edge is affirmed and active. In the other case no
    other edge was affirmed, so every other edge is pending. Graph status
    lists the vanished edge without a state and exits with status 1.

    :verifies: SEG-SREQ-138
    :test-id: SEG-TS-456
    """
    affirmed = [FIRST, *KEPT] if others == "active" else [FIRST]
    world = _synced(capsys, tmp_path, [FIRST, *KEPT], affirmed)
    base.write_stream(world, nodes=NODES, edges=KEPT)

    status, rows = base.status_rows(capsys, world)

    assert "state" not in rows[FIRST]
    assert {rows[edge]["state"] for edge in KEPT} == {others}
    assert status == 1


@_STRICT_VERDICT
@pytest.mark.parametrize(
    "state",
    [
        LinkState.DIRECTLY_OUTDATED,
        LinkState.TRANSITIVELY_SUSPECT,
        LinkState.DOUBLY_OUTDATED,
        LinkState.BROKEN,
    ],
    ids=lambda state: state.value,
)
def test_the_stored_state_of_an_affirmed_edge_does_not_matter(
    tmp_path: Path, capsys, state: LinkState
) -> None:
    """A vanished edge with a stored hash turns the verdict, whatever state the case stores.

    One Refines edge is affirmed. The case then stores it with its hash and
    with a state other than active: directly outdated, transitively suspect,
    doubly outdated or broken. The edge leaves the current stream. Graph status
    exits with status 1.

    :verifies: SEG-SREQ-138
    :test-id: SEG-TS-457
    """
    world = _synced(capsys, tmp_path, [FIRST, *KEPT], [FIRST])
    base.restate(world, FIRST, state)
    base.write_stream(world, nodes=NODES, edges=KEPT)

    status, rows = base.status_rows(capsys, world)

    assert "state" not in rows[FIRST]
    assert status == 1


@pytest.mark.parametrize("stored", ["pending", "broken"])
def test_a_vanished_edge_that_was_never_affirmed_does_not_turn_the_verdict(
    tmp_path: Path, capsys, stored: str
) -> None:
    """A vanished edge that was never affirmed gives exit status 0.

    A Refines edge is never affirmed. In one case both its ends are present,
    and the case stores it as pending. In the other case it ends at a
    requirement that the stream does not hold, and the case stores it as
    broken. The edge then leaves the current stream. Every other edge is
    pending. Graph status lists the vanished edge without a state and exits
    with status 0.

    :verifies: SEG-SREQ-380
    :test-id: SEG-TS-458
    """
    edge = FIRST if stored == "pending" else ("Refines", "SREQ-2", "SYS-GONE")
    world = _synced(capsys, tmp_path, [edge, *KEPT])
    assert base.stored_edges(world)[edge]["seg:linkState"] == stored
    base.write_stream(world, nodes=NODES, edges=KEPT)

    status, rows = base.status_rows(capsys, world)

    assert "state" not in rows[edge]
    assert status == 0


@_STRICT_VERDICT
def test_one_affirmed_vanished_edge_among_others_turns_the_verdict(tmp_path: Path, capsys) -> None:
    """An affirmed and a never-affirmed vanished edge together give exit status 1.

    Two Refines edges leave the current stream. One was affirmed and one was
    never affirmed. Graph status lists both without a state and exits with
    status 1.

    :verifies: SEG-SREQ-138
    :test-id: SEG-TS-459
    """
    world = _synced(capsys, tmp_path, [FIRST, SECOND, *KEPT], [FIRST])
    base.write_stream(world, nodes=NODES, edges=KEPT)

    status, rows = base.status_rows(capsys, world)

    assert "state" not in rows[FIRST] and "state" not in rows[SECOND]
    assert status == 1


def _four_vanished(capsys, tmp_path: Path) -> tuple[World, dict[base.Edge, bool]]:
    """Four vanished edges and, for each, whether it was affirmed.

    One was affirmed and is stored as active, one was affirmed and is stored as
    broken, one was never affirmed and is pending, and one was never affirmed
    and is stored as broken.
    """
    dangling = (FOURTH[0], FOURTH[1], "SYS-GONE")
    world = _synced(capsys, tmp_path, [FIRST, SECOND, THIRD, dangling, *KEPT], [FIRST, SECOND])
    base.restate(world, SECOND, LinkState.BROKEN)
    assert base.stored_edges(world)[THIRD]["seg:linkState"] == "pending"
    assert base.stored_edges(world)[dangling]["seg:linkState"] == "broken"
    base.write_stream(world, nodes=NODES, edges=KEPT)
    return world, {FIRST: True, SECOND: True, THIRD: False, dangling: False}


@_STRICT_STATEMENT
def test_the_text_listing_says_whether_each_vanished_edge_was_affirmed(
    tmp_path: Path, capsys
) -> None:
    """The text of graph status says for each vanished edge whether it was affirmed.

    Four Refines edges leave the current stream. Two were affirmed, and the
    case stores one of them as active and one as broken. Two were never
    affirmed, and the case stores one of them as pending and one as broken.
    The line of each affirmed edge says that it was affirmed. The line of each
    other edge says that it was not.

    :verifies: SEG-SREQ-381
    :test-id: SEG-TS-460
    """
    world, expected = _four_vanished(capsys, tmp_path)

    said = {edge: base.says_affirmed(_text_lines(capsys, world, edge)) for edge in expected}

    assert said == expected


@_STRICT_STATEMENT
def test_the_json_listing_says_whether_each_vanished_edge_was_affirmed(
    tmp_path: Path, capsys
) -> None:
    """The JSON of graph status says for each vanished edge whether it was affirmed.

    The stream and the case are as for the text listing: two vanished edges
    were affirmed and two were not, and a stored state of broken occurs on both
    sides. The row of each vanished edge has no state and a boolean field that
    says whether the edge was affirmed.

    :verifies: SEG-SREQ-381
    :test-id: SEG-TS-461
    """
    world, expected = _four_vanished(capsys, tmp_path)

    _, rows = base.status_rows(capsys, world)

    assert all("state" not in rows[edge] for edge in expected)
    assert {edge: base.json_affirmed(rows[edge]) for edge in expected} == expected


@_STRICT_REMOVAL
def test_graph_status_is_positive_again_after_case_sync(tmp_path: Path, capsys) -> None:
    """After case sync, graph status on the same stream exits with status 0.

    Every strong edge is affirmed. One Refines edge leaves the current stream,
    and graph status exits with status 1. Case sync runs on that stream. Graph
    status on the same stream then lists no vanished edge and exits with
    status 0.

    :verifies: SEG-SREQ-074
    :test-id: SEG-TS-462
    """
    world = _synced(capsys, tmp_path, [FIRST, *KEPT], [FIRST, *KEPT])
    base.write_stream(world, nodes=NODES, edges=KEPT)
    before, _ = base.status_rows(capsys, world)

    assert base.sync(capsys, world)[0] == 0
    after, rows = base.status_rows(capsys, world)

    assert set(rows) == set(KEPT)
    assert after == 0
    assert before == 1
