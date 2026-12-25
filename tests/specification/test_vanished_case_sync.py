"""Verification suite for ``case sync`` and the records that have vanished.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. A
record has vanished when the case holds it and the current stream does not. An
edge was affirmed when its record carries an edge hash, whatever state the
record names.

The current stream is a small would-be store (see
``vanished_support.vanishing_world``). The case is made by ``case sync``, and
edges are affirmed with ``edge affirm``. A record vanishes when the store is
rewritten without it. The case documents are read as JSON, so a record is read
without the code under test.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from affirmatrix import taxonomy
from affirmatrix.case import AffirmationStore
from affirmatrix.records import ContentAnchor, LinkState, NodeRecord

from . import vanished_support as base
from .evidence_support import World, snapshot

_STRICT_EDGES = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-074: case sync keeps a vanished edge"
)
_STRICT_NODES = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-382: case sync keeps a vanished node"
)

EVENTS = "events/review_events.jsonld"

NODES = {
    "Requirement": ["SYS-1", "SREQ-A", "SREQ-B", "SREQ-C", "SREQ-D", "SREQ-K", "SREQ-L"],
    "Implementation": ["pkg.one", "pkg.two", "pkg.kept"],
    "TestSpecification": ["TS-1", "TS-2", "TS-K"],
}
#: The vanishing edges, and whether each is affirmed.
GONE = {
    ("Refines", "SREQ-A", "SYS-1"): True,
    ("Refines", "SREQ-B", "SYS-1"): False,
    ("Refines", "SREQ-C", "SYS-1"): True,  # stored as broken, with its hash
    ("Refines", "SREQ-D", "SYS-GONE"): False,  # stored as broken, without a hash
    ("Verifies", "TS-1", "SREQ-A"): True,
    ("Verifies", "TS-2", "SREQ-A"): False,
    ("Implements", "pkg.one", "SREQ-A"): True,
    ("Implements", "pkg.two", "SREQ-A"): False,
}
STORED_BROKEN = ("Refines", "SREQ-C", "SYS-1")
#: The edges that stay. No vanishing edge is below the source of any of them.
KEPT = [
    ("Refines", "SREQ-K", "SYS-1"),
    ("Verifies", "TS-K", "SREQ-L"),
    ("Implements", "pkg.kept", "SREQ-L"),
]
AFFIRMED_KEPT = KEPT[:2]


def _world(capsys, tmp_path: Path) -> World:
    """A synced case that holds every edge of ``GONE`` and ``KEPT``."""
    world = base.vanishing_world(tmp_path, nodes=NODES, edges=[*GONE, *KEPT])
    assert base.sync(capsys, world)[0] == 0
    for edge in [*[edge for edge, affirmed in GONE.items() if affirmed], *AFFIRMED_KEPT]:
        base.affirm(capsys, world, edge)
    base.restate(world, STORED_BROKEN, LinkState.BROKEN)
    stored = base.stored_edges(world)
    assert {edge: "seg:edgeHash" in stored[edge] for edge in GONE} == GONE
    return world


def _without(nodes: dict[str, list[str]], *gone: str) -> dict[str, list[str]]:
    return {kind: [n for n in ids if n not in gone] for kind, ids in nodes.items()}


@_STRICT_EDGES
def test_case_sync_removes_the_vanished_strong_edges_and_names_them(tmp_path: Path, capsys) -> None:
    """Case sync removes every vanished strong edge and says whether it had been affirmed.

    Eight edges of the kinds Refines, Verifies and Implements leave the current
    stream. Four were affirmed, and one of them is stored as broken. Four were
    never affirmed, and one of them is stored as broken. Case sync exits with
    status 0. The case then holds none of the eight edges. The report names
    each by its two ends and its kind, and says whether it had been affirmed.
    The three edges that are still in the stream keep their hash and their
    state, and the report names none of them.

    :verifies: SEG-SREQ-074
    :test-id: SEG-TS-463
    """
    world = _world(capsys, tmp_path)
    before = base.stored_edges(world)
    base.write_stream(world, nodes=NODES, edges=KEPT)

    status, out = base.sync(capsys, world)

    assert status == 0
    after = base.stored_edges(world)
    assert set(after) == set(KEPT)
    assert after == {edge: before[edge] for edge in KEPT}
    for (kind, source, target), affirmed in GONE.items():
        lines = base.lines_naming(out, (source, target, kind))
        assert lines, f"{source} -> {target} ({kind}) is not named"
        said = {base.says_affirmed(line) for line in lines if "affirmed" in line.lower()}
        assert said == {affirmed}, lines
    for kind, source, target in KEPT:
        assert base.lines_naming(out, (source, target, kind)) == []


@_STRICT_NODES
def test_case_sync_removes_the_vanished_nodes_and_names_them(tmp_path: Path, capsys) -> None:
    """Case sync removes every vanished node, of every kind a case holds but Waiver.

    The case holds one more node of the kinds Requirement, Implementation and
    TestSpecification than the current stream, and no edge touches these three
    nodes. Case sync exits with status 0. The case then holds none of the
    three, and the report names each. Every other node record is as before.
    Test outcome nodes and waiver nodes have their own rules.

    :verifies: SEG-SREQ-382
    :test-id: SEG-TS-464
    """
    assert set(base.MANIFESTS) == taxonomy.node_kinds() - {"TestOutcome", "Waiver"}
    gone = ["SREQ-GONE", "pkg.gone", "TS-GONE"]
    full = {
        "Requirement": ["SYS-1", "SREQ-GONE"],
        "Implementation": ["pkg.kept", "pkg.gone"],
        "TestSpecification": ["TS-K", "TS-GONE"],
    }
    world = base.vanishing_world(tmp_path, nodes=full, edges=[])
    assert base.sync(capsys, world)[0] == 0
    before = base.stored_nodes(world)
    assert set(gone) <= set(before)
    base.write_stream(world, nodes=_without(full, *gone), edges=[])

    status, out = base.sync(capsys, world)

    assert status == 0
    after = base.stored_nodes(world)
    assert after == {name: record for name, record in before.items() if name not in gone}
    assert all(base.names_record(out, name) for name in gone)


@_STRICT_NODES
def test_case_sync_removes_a_node_that_a_current_edge_still_names(tmp_path: Path, capsys) -> None:
    """A vanished node is removed also when an edge of the current stream still ends at it.

    A Refines edge is affirmed. The requirement it ends at leaves the current
    stream, and the edge stays in the stream. Case sync exits with status 0.
    The case no longer holds the requirement. It still holds the edge, as
    broken and with its hash.

    :verifies: SEG-SREQ-382
    :test-id: SEG-TS-465
    """
    edge = ("Refines", "SREQ-A", "SYS-1")
    nodes = {"Requirement": ["SYS-1", "SREQ-A"]}
    world = base.vanishing_world(tmp_path, nodes=nodes, edges=[edge])
    assert base.sync(capsys, world)[0] == 0
    base.affirm(capsys, world, edge)
    affirmed_hash = base.stored_edges(world)[edge]["seg:edgeHash"]
    base.write_stream(world, nodes=_without(nodes, "SYS-1"), edges=[edge])

    assert base.sync(capsys, world)[0] == 0

    assert set(base.stored_nodes(world)) == {"SREQ-A"}
    stored = base.stored_edges(world)[edge]
    assert stored["seg:linkState"] == "broken"
    assert stored["seg:edgeHash"] == affirmed_hash


def test_case_sync_keeps_a_waiver_node(tmp_path: Path, capsys) -> None:
    """Case sync keeps a waiver node that the current stream does not hold.

    The case holds a waiver node. The current stream holds no waiver. Case
    sync exits with status 0, the case still holds the waiver node as before,
    and the report does not name it.

    :verifies: SEG-SREQ-382
    :test-id: SEG-TS-466
    """
    world = base.vanishing_world(tmp_path, nodes={"Requirement": ["SYS-1"]}, edges=[])
    assert base.sync(capsys, world)[0] == 0
    anchor = ContentAnchor(digest=b"0" * 32, repository="r", path="p", locator="file")
    AffirmationStore(root=world.case).write_nodes(
        [
            NodeRecord(
                "WVR-1",
                "Waiver",
                {"contentHash": anchor},
                expiry=date(2099, 1, 1),
                approver="A. Reviewer",
            )
        ]
    )
    before = base.stored_nodes(world)["WVR-1"]

    status, out = base.sync(capsys, world)

    assert status == 0
    assert base.stored_nodes(world)["WVR-1"] == before
    assert not base.names_record(out, "WVR-1")


def test_case_sync_leaves_every_review_event_unchanged(tmp_path: Path, capsys) -> None:
    """The review event document is byte for byte the same after a sync over vanished records.

    Affirmed edges and a requirement leave the current stream. Case sync exits
    with status 0. The review event document of the case is byte for byte as
    before. It still holds the events of the edges that left the stream.

    :verifies: SEG-SREQ-383
    :test-id: SEG-TS-467
    """
    world = _world(capsys, tmp_path)
    events = (world.case / EVENTS).read_bytes()
    assert len(json.loads(events)["@graph"]) == sum(GONE.values()) + len(AFFIRMED_KEPT)
    base.write_stream(world, nodes=_without(NODES, "SREQ-B"), edges=KEPT)

    assert base.sync(capsys, world)[0] == 0

    assert (world.case / EVENTS).read_bytes() == events


def test_a_sync_over_an_unbuildable_stream_removes_nothing(tmp_path: Path, capsys) -> None:
    """A case sync that cannot build the current stream removes no vanished record.

    Edges and a requirement leave the current stream, and the stream also gets
    a node of a kind that is not declared. Case sync exits with status 2. Every
    file of the case is byte for byte as before.

    :verifies: SEG-SREQ-136
    :test-id: SEG-TS-468
    """
    world = _world(capsys, tmp_path)
    base.write_stream(world, nodes=_without(NODES, "SREQ-B"), edges=KEPT)
    (world.store / "nodes" / "bad.toml").write_text(
        'kind = "NotADeclaredKind"\n[nodes]\nX = { contentHash = "req.txt" }\n', encoding="utf-8"
    )
    before = snapshot(world.case)

    assert base.sync(capsys, world)[0] == 2

    assert snapshot(world.case) == before


def test_a_sync_the_case_schema_refuses_removes_nothing(tmp_path: Path, capsys) -> None:
    """A case sync with a record that the case refuses removes no vanished record.

    Edges and a requirement leave the current stream, and the stream gets one
    new Refines edge that ends at SREQ-K. The case's copy of the Refines schema
    does not allow an edge that ends there, and every record the case stores is
    still valid. Case sync exits with status 2. Every file of the case is byte
    for byte as before.

    :verifies: SEG-SREQ-212
    :test-id: SEG-TS-469
    """
    world = _world(capsys, tmp_path)
    added = ("Refines", "SREQ-L", "SREQ-K")
    base.write_stream(world, nodes=_without(NODES, "SREQ-B"), edges=[*KEPT, added])
    path = world.case / "schema" / "edge-refines.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    schema["not"] = {
        "properties": {"seg:to": {"const": "https://affirmatrix.dev/case/node/SREQ-K"}},
        "required": ["seg:to"],
    }
    path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    before = snapshot(world.case)

    assert base.sync(capsys, world)[0] == 2

    assert snapshot(world.case) == before


@_STRICT_EDGES
def test_a_removed_edge_that_returns_is_pending(tmp_path: Path, capsys) -> None:
    """An edge that case sync removed is pending when it returns to the stream.

    A Refines edge is affirmed. It leaves the current stream and case sync
    runs. The edge then returns to the stream unchanged, and case sync runs
    again. The case stores the edge as pending and without a hash.

    :verifies: SEG-SREQ-074
    :test-id: SEG-TS-470
    """
    edge = ("Refines", "SREQ-A", "SYS-1")
    nodes = {"Requirement": ["SYS-1", "SREQ-A"]}
    world = base.vanishing_world(tmp_path, nodes=nodes, edges=[edge])
    assert base.sync(capsys, world)[0] == 0
    base.affirm(capsys, world, edge)
    base.write_stream(world, nodes=nodes, edges=[])
    assert base.sync(capsys, world)[0] == 0
    base.write_stream(world, nodes=nodes, edges=[edge])

    assert base.sync(capsys, world)[0] == 0

    stored = base.stored_edges(world)[edge]
    assert stored["seg:linkState"] == "pending"
    assert "seg:edgeHash" not in stored


@_STRICT_EDGES
def test_a_second_sync_has_no_vanished_record_left(tmp_path: Path, capsys) -> None:
    """A second case sync over the same stream removes and names nothing more.

    Edges and a requirement leave the current stream and case sync runs. A
    second sync over the same stream exits with status 0. Every file of the
    case is byte for byte as after the first sync, and the report names none of
    the vanished edges and not the vanished requirement.

    :verifies: SEG-SREQ-074
    :test-id: SEG-TS-471
    """
    world = _world(capsys, tmp_path)
    base.write_stream(world, nodes=_without(NODES, "SREQ-B"), edges=KEPT)
    assert base.sync(capsys, world)[0] == 0
    after_first = snapshot(world.case)

    status, out = base.sync(capsys, world)

    assert status == 0
    assert snapshot(world.case) == after_first
    for kind, source, target in GONE:
        assert base.lines_naming(out, (source, target, kind)) == []
    assert not base.names_record(out, "SREQ-B")
