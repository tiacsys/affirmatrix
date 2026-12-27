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
from affirmatrix.records import ContentAnchor, NodeRecord

from . import vanished_support as base
from .evidence_support import World, snapshot

NODES = {
    "Requirement": ["SYS-1", "SREQ-A", "SREQ-B", "SREQ-C", "SREQ-D", "SREQ-K", "SREQ-L"],
    "Implementation": ["pkg.one", "pkg.two", "pkg.kept"],
    "TestSpecification": ["TS-1", "TS-2", "TS-K"],
}
#: The vanishing edges, and whether each is affirmed.
GONE = {
    ("Refines", "SREQ-A", "SYS-1"): True,
    ("Refines", "SREQ-B", "SYS-1"): False,
    ("Refines", "SREQ-C", "SYS-1"): True,
    ("Refines", "SREQ-D", "SYS-GONE"): False,  # one of its ends is not there
    ("Verifies", "TS-1", "SREQ-A"): True,
    ("Verifies", "TS-2", "SREQ-A"): False,
    ("Implements", "pkg.one", "SREQ-A"): True,
    ("Implements", "pkg.two", "SREQ-A"): False,
}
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
    assert {edge: edge in base.affirmed_hashes(world) for edge in GONE} == GONE
    assert set(base.stored_edges(world)) == {*GONE, *KEPT}
    return world


def _without(nodes: dict[str, list[str]], *gone: str) -> dict[str, list[str]]:
    return {kind: [n for n in ids if n not in gone] for kind, ids in nodes.items()}


def test_case_sync_removes_the_vanished_strong_edges_and_names_them(tmp_path: Path, capsys) -> None:
    """Case sync removes every vanished strong edge and says whether it had been affirmed.

    Eight edges of the kinds Refines, Verifies and Implements leave the current
    stream. Four were affirmed. Four were never affirmed, and one of them
    ends at a node that is not there. :cmd:`case sync` exits with
    status 0. The case then holds none of the eight edges. The report names
    each by its two ends and its kind, and says whether it had been affirmed.
    The three edges that are still in the stream keep their record and their
    affirmation, and the report names none of them.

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
    assert set(AFFIRMED_KEPT) <= set(base.affirmed_hashes(world))
    for (kind, source, target), affirmed in GONE.items():
        lines = base.lines_naming(out, (source, target, kind))
        assert lines, f"{source} -> {target} ({kind}) is not named"
        said = {base.says_affirmed(line) for line in lines if "affirmed" in line.lower()}
        assert said == {affirmed}, lines
    for kind, source, target in KEPT:
        assert base.lines_naming(out, (source, target, kind)) == []


def test_case_sync_removes_the_vanished_nodes_and_names_them(tmp_path: Path, capsys) -> None:
    """Case sync removes every vanished node, of every kind a case holds but Waiver.

    The case holds one more node of the kinds Requirement, Implementation and
    TestSpecification than the current stream, and no edge touches these three
    nodes. :cmd:`case sync` exits with status 0. The case then holds none of the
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


def test_case_sync_removes_a_node_that_a_current_edge_still_names(tmp_path: Path, capsys) -> None:
    """A vanished node is removed also when an edge of the current stream still ends at it.

    A Refines edge is affirmed. The requirement it ends at leaves the current
    stream, and the edge stays in the stream. :cmd:`case sync` exits with status
    0. The case no longer holds the requirement. It still holds the edge and its
    affirmation, and :cmd:`graph status` gives the edge as broken.

    :verifies: SEG-SREQ-382
    :test-id: SEG-TS-465
    """
    edge = ("Refines", "SREQ-A", "SYS-1")
    nodes = {"Requirement": ["SYS-1", "SREQ-A"]}
    world = base.vanishing_world(tmp_path, nodes=nodes, edges=[edge])
    assert base.sync(capsys, world)[0] == 0
    base.affirm(capsys, world, edge)
    affirmed = base.affirmed_hashes(world)
    base.write_stream(world, nodes=_without(nodes, "SYS-1"), edges=[edge])

    assert base.sync(capsys, world)[0] == 0

    assert set(base.stored_nodes(world)) == {"SREQ-A"}
    assert set(base.stored_edges(world)) == {edge}
    assert base.affirmed_hashes(world) == affirmed != {}
    assert base.status_rows(capsys, world)[1][edge]["state"] == "broken"


def test_case_sync_keeps_a_waiver_node(tmp_path: Path, capsys) -> None:
    """Case sync keeps a waiver node that the current stream does not hold.

    The case holds a waiver node. The current stream holds no waiver.
    :cmd:`case sync` exits with status 0, the case still holds the waiver node
    as before, and the report does not name it.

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
    """Every act is byte for byte the same after a sync over vanished records.

    Affirmed edges and a requirement leave the current stream. :cmd:`case sync`
    exits with status 0. Every act of the case is byte for byte as before. The
    acts still hold the events of the edges that left the stream.

    :verifies: SEG-SREQ-383
    :test-id: SEG-TS-467
    """
    world = _world(capsys, tmp_path)
    acts = snapshot(world.case / "acts")
    assert len(acts) == sum(GONE.values()) + len(AFFIRMED_KEPT)
    base.write_stream(world, nodes=_without(NODES, "SREQ-B"), edges=KEPT)

    assert base.sync(capsys, world)[0] == 0

    assert snapshot(world.case / "acts") == acts


def test_a_sync_over_an_unbuildable_stream_removes_nothing(tmp_path: Path, capsys) -> None:
    """A case sync that cannot build the current stream removes no vanished record.

    Edges and a requirement leave the current stream, and the stream also gets a
    node of a kind that is not declared. :cmd:`case sync` exits with status 2.
    Every file of the case is byte for byte as before.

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
    still valid. :cmd:`case sync` exits with status 2. Every file of the case is
    byte for byte as before.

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


@pytest.mark.parametrize("changed", [False, True], ids=["unchanged", "changed"])
def test_a_removed_edge_that_returns_is_compared_with_its_last_act(
    tmp_path: Path, capsys, changed: bool
) -> None:
    """An edge that case sync removed has its last affirmation again when it returns.

    A Refines edge is affirmed. It leaves the current stream and
    :cmd:`case sync` runs. The edge then returns to the stream. In one variant
    the text of the requirement changed in between. :cmd:`graph status` gives
    the edge as active when nothing changed, and as directly outdated after the
    change, both before and after the next :cmd:`case sync`.

    :verifies: SEG-SREQ-469
    :test-id: SEG-TS-604
    """
    edge = ("Refines", "SREQ-A", "SYS-1")
    nodes = {"Requirement": ["SYS-1", "SREQ-A"]}
    world = base.vanishing_world(tmp_path, nodes=nodes, edges=[edge])
    assert base.sync(capsys, world)[0] == 0
    base.affirm(capsys, world, edge)
    base.write_stream(world, nodes=nodes, edges=[])
    assert base.sync(capsys, world)[0] == 0
    base.write_stream(world, nodes=nodes, edges=[edge])
    if changed:
        with (world.store / "content" / "req.txt").open("a", encoding="utf-8") as file:
            file.write("one more sentence\n")

    before = base.status_rows(capsys, world)[1][edge]["state"]
    assert base.sync(capsys, world)[0] == 0
    after = base.status_rows(capsys, world)[1][edge]["state"]

    assert before == after == ("directlyOutdated" if changed else "active")


def test_a_second_sync_has_no_vanished_record_left(tmp_path: Path, capsys) -> None:
    """A second case sync over the same stream removes and names nothing more.

    Edges and a requirement leave the current stream and :cmd:`case sync` runs.
    A second sync over the same stream exits with status 0. Every file of the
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
