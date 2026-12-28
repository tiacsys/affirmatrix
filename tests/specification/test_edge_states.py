"""Verification suite for the states that the suspect detector gives to edges.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The
tests build a recorded and a current record source from literal records and
derive the states of the edges from them. In the recorded source, each edge is
affirmed against the first content of its two nodes. Then a test changes the
content of some nodes in the current source, removes nodes, or leaves out
affirmations. It compares the state of every edge with an answer written here.

One test uses the command line, because it needs an affirmation that a person has
withdrawn. One test changes the file of the rules in a copy of the package.

An edge is written as its kind, its source and its target. The arrow points up:
``Refines A B`` is the edge from the requirement A to the requirement B above it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Collection, Iterable, Iterator
from importlib import resources
from pathlib import Path

import pytest

from affirmatrix import commitment, drift, records
from affirmatrix.records import LinkState, TestResult

from . import vanished_support as base
from .evidence_support import run
from .rules_support import ask_a_copy

ACTIVE = LinkState.ACTIVE
PENDING = LinkState.PENDING
BROKEN = LinkState.BROKEN
DIRECT = LinkState.DIRECTLY_OUTDATED
SUSPECT = LinkState.TRANSITIVELY_SUSPECT
DOUBLE = LinkState.DOUBLY_OUTDATED

Edge = tuple[str, str, str]

#: The kind of node and the names of its content hashes, for each start of an identifier.
NODE_KINDS = {
    "TS": ("TestSpecification", ("specHash", "implHash")),
    "code": ("Implementation", ("apiHash", "bodyHash")),
    "run": ("TestOutcome", ("contentHash",)),
    "waiver": ("Waiver", ("contentHash",)),
}
REQUIREMENT = ("Requirement", ("contentHash",))

#: One strong edge of each kind to the requirement SREQ, from a node without edges below it.
STRONG = [("Refines", "LOW", "SREQ"), ("Verifies", "TS-1", "SREQ"), ("Implements", "code", "SREQ")]
each_strong_kind = pytest.mark.parametrize("edge", STRONG, ids=[kind for kind, _, _ in STRONG])


class _Source:
    def __init__(
        self, nodes: Iterable[records.NodeRecord], edges: Iterable[records.EdgeRecord]
    ) -> None:
        self._nodes, self._edges = tuple(nodes), tuple(edges)

    def nodes(self) -> Iterator[records.NodeRecord]:
        return iter(self._nodes)

    def edges(self) -> Iterator[records.EdgeRecord]:
        return iter(self._edges)


def _node(local_id: str, content: str) -> records.NodeRecord:
    kind, names = NODE_KINDS.get(local_id.split("-")[0], REQUIREMENT)
    anchors = {
        name: records.ContentAnchor(
            digest=hashlib.sha256(f"{local_id}:{name}:{content}".encode()).digest(),
            repository="the-source-repo",
            path="pkg/module.py",
            locator="file",
        )
        for name in names
    }
    evidence = {"result": TestResult.PASSED, "revision": "r1"} if kind == "TestOutcome" else {}
    waiver = {"expiry": "2099-01-01", "approver": "A. Reviewer"} if kind == "Waiver" else {}
    return records.NodeRecord(local_id, kind, anchors, **evidence, **waiver)


def _affirmed(edge: Edge) -> records.EdgeRecord:
    """The recorded edge, affirmed against the first content of its two nodes."""
    kind, start, end = edge
    hashes = [
        commitment.node_hash(node.kind, node.content_hashes)
        for node in (_node(start, "first"), _node(end, "first"))
    ]
    return records.EdgeRecord(
        start, end, kind, ACTIVE, commitment.edge_hash(start, end, kind, *hashes)
    )


def states(
    edges: Collection[Edge],
    *,
    changed: Collection[str] = (),
    absent: Collection[str] = (),
    not_affirmed: Collection[Edge] = (),
) -> dict[Edge, LinkState]:
    """The derived state of each edge.

    ``changed`` are the nodes with other content than at the affirmation, and
    ``absent`` are the nodes that the current source does not hold. The recorded
    source has no edge for the ones in ``not_affirmed``.
    """
    names = sorted({name for _, start, end in edges for name in (start, end)})
    recorded = _Source(
        [_node(name, "first") for name in names],
        [_affirmed(edge) for edge in edges if edge not in not_affirmed],
    )
    current = _Source(
        [
            _node(name, "second" if name in changed else "first")
            for name in names
            if name not in absent
        ],
        [records.EdgeRecord(start, end, kind, PENDING) for kind, start, end in edges],
    )
    derivation = drift.derive(recorded=recorded, current=current)
    return {(edge.kind, edge.from_id, edge.to_id): edge.state for edge in derivation.edges()}


# ── Affirmed edges: active and directly outdated ────────────────────────────


def test_affirmed_edges_over_unchanged_content_are_active() -> None:
    """An affirmed edge is active if no content changed and all edges below it are active.

    A graph has three levels of requirements. The lowest requirement has a test
    and an implementation. Each edge is affirmed, and no node has changed since
    then. The suspect detector reports every edge as active.

    :verifies: SEG-SREQ-014
    :test-id: SEG-TS-679
    """
    edges = [*STRONG, ("Refines", "SREQ", "SYS"), ("Refines", "SYS", "US")]

    assert states(edges) == dict.fromkeys(edges, ACTIVE)


def test_an_edge_stays_active_if_only_an_edge_beside_it_changes() -> None:
    """An edge stays active if the only change is below another child of the same parent.

    A parent has two children, and each child has a test. Each edge is affirmed.
    Then the content of the test of the first child changes. The suspect detector
    reports the edge from this test as directly outdated, and the edge from the
    first child to the parent as transitively suspect. The two edges on the side of
    the second child stay active.

    :verifies: SEG-SREQ-014
    :test-id: SEG-TS-680
    """
    first = [("Verifies", "TS-1", "SREQ-1"), ("Refines", "SREQ-1", "SYS")]
    second = [("Verifies", "TS-2", "SREQ-2"), ("Refines", "SREQ-2", "SYS")]

    derived = states([*first, *second], changed=["TS-1"])

    assert derived == dict(zip([*first, *second], [DIRECT, SUSPECT, ACTIVE, ACTIVE], strict=True))


@each_strong_kind
@pytest.mark.parametrize("ends", ["source", "target", "both"])
def test_an_edge_is_directly_outdated_if_the_content_of_an_end_changed(
    edge: Edge, ends: str
) -> None:
    """An affirmed edge is directly outdated if the content of one of its ends changed.

    A graph has one affirmed edge, and no edge points at its source node. Then the
    content of the source node changes, or the content of the target node, or both.
    In each case, the suspect detector reports the edge as directly outdated. This
    holds for Refines, Verifies and Implements.

    :verifies: SEG-SREQ-011
    :test-id: SEG-TS-681
    """
    _, source, target = edge
    changed = {"source": [source], "target": [target], "both": [source, target]}[ends]

    assert states([edge], changed=changed) == {edge: DIRECT}


# ── Suspicion from the edges below ──────────────────────────────────────────


def test_a_change_makes_each_edge_above_it_suspect_on_every_level() -> None:
    """A change at the bottom makes each edge farther up transitively suspect.

    Six requirements form a chain of five Refines edges, and the lowest one has a
    test. Each edge is affirmed. Then the content of the test changes. The suspect
    detector reports the edge from the test as directly outdated. It reports each of
    the five Refines edges as transitively suspect, also the highest one.

    :verifies: SEG-SREQ-012
    :test-id: SEG-TS-682
    """
    verifies = ("Verifies", "TS-1", "R-0")
    chain = [("Refines", f"R-{level}", f"R-{level + 1}") for level in range(5)]

    derived = states([*chain, verifies], changed=["TS-1"])

    assert derived == {verifies: DIRECT, **dict.fromkeys(chain, SUSPECT)}


def test_a_change_makes_the_edges_to_each_parent_suspect() -> None:
    """A change below a requirement with two parents makes the edges to both parents suspect.

    A requirement refines two parents, and each parent refines a requirement of its
    own. The lowest requirement has a test. Each edge is affirmed. Then the content
    of the test changes. The suspect detector reports the four Refines edges as
    transitively suspect.

    :verifies: SEG-SREQ-012
    :test-id: SEG-TS-683
    """
    verifies = ("Verifies", "TS-1", "SREQ")
    above = [
        ("Refines", "SREQ", "SYS-1"),
        ("Refines", "SREQ", "SYS-2"),
        ("Refines", "SYS-1", "US-1"),
        ("Refines", "SYS-2", "US-2"),
    ]

    derived = states([verifies, *above], changed=["TS-1"])

    assert derived == {verifies: DIRECT, **dict.fromkeys(above, SUSPECT)}


@each_strong_kind
@pytest.mark.parametrize("cause", ["changed", "never-affirmed"])
def test_each_strong_kind_makes_the_edge_above_it_suspect(edge: Edge, cause: str) -> None:
    """One edge that is not active makes the edge above it suspect, for each strong kind.

    A requirement refines a parent, and three edges point at the requirement: a
    Refines edge, a Verifies edge and an Implements edge. In one case, all edges are
    affirmed, and the content of the source node of one of the three edges changes.
    In the other case, nobody has affirmed one of the three edges, and nothing
    changes. In each case, the suspect detector reports the edge to the parent as
    transitively suspect. The other two edges are active. This holds for each of the
    three kinds.

    :verifies: SEG-SREQ-012
    :test-id: SEG-TS-684
    """
    above = ("Refines", "SREQ", "SYS")
    if cause == "changed":
        derived, own = states([*STRONG, above], changed=[edge[1]]), DIRECT
    else:
        derived, own = states([*STRONG, above], not_affirmed=[edge]), PENDING

    assert derived == {**dict.fromkeys(STRONG, ACTIVE), edge: own, above: SUSPECT}


@pytest.mark.parametrize(
    ("evidence", "above"),
    [
        (("Confirms", "run-1", "TS-1"), ("Verifies", "TS-1", "SREQ")),
        (("Witnesses", "run-1", "code"), ("Implements", "code", "SREQ")),
        (("Excuses", "waiver-1", "run-1"), ("Confirms", "run-1", "TS-1")),
    ],
    ids=["Confirms", "Witnesses", "Excuses"],
)
@pytest.mark.parametrize("own", [DIRECT, PENDING, BROKEN])
def test_an_evidence_edge_does_not_make_the_edge_above_it_suspect(
    evidence: Edge, above: Edge, own: LinkState
) -> None:
    """An edge stays active if only an evidence edge below it is not active.

    An affirmed edge starts at a node, and one evidence edge points at this node.
    The evidence edge is a Confirms, a Witnesses or an Excuses edge. It is directly
    outdated because its source node changed, or pending, or broken because its
    source node is absent. In each case, the suspect detector reports the affirmed
    edge as active.

    :verifies: SEG-SREQ-014
    :test-id: SEG-TS-685
    """
    source = evidence[1]
    derived = states(
        [evidence, above],
        changed=[source] if own is DIRECT else [],
        absent=[source] if own is BROKEN else [],
        not_affirmed=[evidence] if own is PENDING else [],
    )

    assert derived == {evidence: own, above: ACTIVE}


@pytest.mark.parametrize("changed", ["SREQ", "SYS"])
def test_an_edge_is_doubly_outdated_if_its_end_and_an_edge_below_it_changed(changed: str) -> None:
    """An edge is doubly outdated if one of its ends changed and an edge below it is not active.

    A requirement refines a parent, and a second requirement refines the first one.
    The second requirement has a test. Each edge is affirmed. Then the content of
    the test changes, and also the content of one end of the edge to the parent. The
    suspect detector reports the edge to the parent as doubly outdated. This holds
    for the source and for the target of this edge.

    :verifies: SEG-SREQ-013
    :test-id: SEG-TS-686
    """
    above = ("Refines", "SREQ", "SYS")
    edges = [("Verifies", "TS-1", "LOW"), ("Refines", "LOW", "SREQ"), above]

    assert states(edges, changed=["TS-1"])[above] is SUSPECT
    assert states(edges, changed=["TS-1", changed])[above] is DOUBLE


def test_a_change_in_the_middle_goes_up_and_never_down() -> None:
    """A change in the middle of a chain reaches the edges above it and not the edges below it.

    Four requirements form a chain, and the lowest one has a test and an
    implementation. Each edge is affirmed. Then the content of the second highest
    requirement changes. The suspect detector gives these states, from the top to
    the bottom:

    - The edge from the changed requirement to the highest one is doubly outdated:
      its source changed, and the edge below it is not active.
    - The edge to the changed requirement is directly outdated.
    - The edge below that one, and the edges from the test and the implementation,
      are active.

    With a fifth requirement above the chain, the new highest edge is transitively
    suspect, and the other states are the same.

    :verifies: SEG-SREQ-011
    :verifies: SEG-SREQ-012
    :verifies: SEG-SREQ-013
    :verifies: SEG-SREQ-014
    :test-id: SEG-TS-687
    """
    chain = {
        ("Refines", "SYS", "UN"): DOUBLE,
        ("Refines", "SREQ", "SYS"): DIRECT,
        ("Refines", "LOW", "SREQ"): ACTIVE,
        ("Verifies", "TS-1", "LOW"): ACTIVE,
        ("Implements", "code", "LOW"): ACTIVE,
    }
    assert states(chain, changed=["SYS"]) == chain

    higher = {("Refines", "UN", "US"): SUSPECT, **chain}
    assert states(higher, changed=["SYS"]) == higher


# ── Edges without a comparison: broken and pending ──────────────────────────


@pytest.mark.parametrize("absent", ["SREQ", "SYS"], ids=["source", "target"])
@pytest.mark.parametrize("before", ["unchanged", "changed", "never-affirmed", "suspect"])
def test_an_edge_with_an_absent_end_is_broken_whatever_else_is_true(
    absent: str, before: str
) -> None:
    """An edge with an absent end is broken, whatever state it has with both ends.

    A requirement refines a parent, and it has a test. With both nodes, the edge to
    the parent is active, directly outdated, pending or transitively suspect,
    because nothing changed, the parent changed, nobody affirmed the edge, or the
    test changed. Then the current records lose one end of the edge. The suspect
    detector reports the edge as broken in each case. This holds for the source and
    for the target.

    :verifies: SEG-SREQ-017
    :test-id: SEG-TS-688
    """
    edge = ("Refines", "SREQ", "SYS")
    edges = [("Verifies", "TS-1", "SREQ"), edge]
    changed = {"changed": ["SYS"], "suspect": ["TS-1"]}.get(before, [])
    not_affirmed = [edge] if before == "never-affirmed" else []
    expected = {"unchanged": ACTIVE, "changed": DIRECT, "never-affirmed": PENDING}

    whole = states(edges, changed=changed, not_affirmed=not_affirmed)
    assert whole[edge] is expected.get(before, SUSPECT)

    derived = states(edges, changed=changed, not_affirmed=not_affirmed, absent=[absent])
    assert derived[edge] is BROKEN


def test_an_absent_node_makes_the_edges_above_it_suspect() -> None:
    """An absent node breaks its own edges and makes each edge above them suspect.

    Five requirements form a chain, and each edge is affirmed. Then the current
    records lose the second lowest requirement. The suspect detector reports the two
    edges that touch this requirement as broken. It reports the two edges above them
    as transitively suspect.

    :verifies: SEG-SREQ-012
    :verifies: SEG-SREQ-017
    :test-id: SEG-TS-689
    """
    edges = {
        ("Refines", "UN", "US"): SUSPECT,
        ("Refines", "SYS", "UN"): SUSPECT,
        ("Refines", "SREQ", "SYS"): BROKEN,
        ("Refines", "LOW", "SREQ"): BROKEN,
    }

    assert states(edges, absent=["SREQ"]) == edges


@pytest.mark.parametrize("changed", [[], ["SYS"], ["TS-1"]], ids=["nothing", "end", "below"])
def test_an_edge_that_nobody_affirmed_is_pending(changed: list[str]) -> None:
    """An edge that nobody has affirmed is pending, whatever changes.

    A requirement refines a parent, and it has a test. The edge from the test is
    affirmed, and nobody has affirmed the edge to the parent. The suspect detector
    reports the edge to the parent as pending. The state stays pending if the content
    of the parent changes, and if the content of the test changes.

    :verifies: SEG-SREQ-507
    :test-id: SEG-TS-690
    """
    edge = ("Refines", "SREQ", "SYS")
    edges = [("Verifies", "TS-1", "SREQ"), edge]

    assert states(edges, changed=changed, not_affirmed=[edge])[edge] is PENDING


def test_an_edge_is_pending_after_its_affirmation_is_withdrawn(tmp_path: Path, capsys) -> None:
    """An edge is pending again after a person withdraws its affirmation.

    A case has a requirement that refines another requirement. A person affirms the
    edge between them, and :cmd:`graph status` reports it as active. Then the person
    withdraws the affirmation with :cmd:`edge withdraw`. The content does not change.
    :cmd:`graph status` reports the edge as pending.

    :verifies: SEG-SREQ-507
    :test-id: SEG-TS-691
    """
    edge = ("Refines", "SREQ-1", "SYS-1")
    world = base.vanishing_world(tmp_path, nodes={"Requirement": ["SREQ-1", "SYS-1"]}, edges=[edge])
    assert base.sync(capsys, world)[0] == 0
    base.affirm(capsys, world, edge)
    assert base.status_rows(capsys, world)[1][edge]["state"] == "active"

    withdraw = ["edge", "withdraw", "--case", str(world.case), "--kind", "Refines"]
    ends = ["--from", "SREQ-1", "--to", "SYS-1"]
    grounds = ["--role", "fixture-reviewer", "--reason", "The edge is wrong."]
    assert run(capsys, *withdraw, *ends, *grounds)[0] == 0

    assert base.status_rows(capsys, world)[1][edge]["state"] == "pending"


# ── The rules in the file ───────────────────────────────────────────────────

#: An outdated edge, and a suspect edge above it.
OUTDATED_AND_SUSPECT = [("Verifies", "TS-1", "SREQ"), ("Refines", "SREQ", "SYS")]

ASK_THE_DETECTOR = """
import json
from specification.test_edge_states import OUTDATED_AND_SUSPECT, states
derived = states(OUTDATED_AND_SUSPECT, changed=["TS-1"])
print(json.dumps([derived[edge] for edge in OUTDATED_AND_SUSPECT]))
"""


@pytest.mark.xfail(
    strict=True, raises=FileNotFoundError, reason="The package has no file core.lp yet."
)
def test_the_file_of_the_package_holds_the_rules_for_the_states_of_edges(tmp_path: Path) -> None:
    """The file core.lp of the package holds the rules that decide the states of edges.

    A requirement refines a parent, and it has a test. Both edges are affirmed, and
    then the content of the test changes. The suspect detector reports the edge from
    the test as directly outdated, and the edge to the parent as transitively
    suspect. The test reads the file ``core.lp`` from the installed package
    ``affirmatrix.drift``. It makes a copy of the package. In the ``core.lp`` of the
    copy, the names of these two states change places. The suspect detector of the
    copy reports the edge from the test as transitively suspect, and the edge to the
    parent as directly outdated.

    :verifies: SEG-SREQ-505
    :test-id: SEG-TS-692
    """
    rules = resources.files("affirmatrix.drift").joinpath("core.lp").read_text("utf-8")
    derived = states(OUTDATED_AND_SUSPECT, changed=["TS-1"])
    assert [derived[edge] for edge in OUTDATED_AND_SUSPECT] == [DIRECT, SUSPECT]

    assert DIRECT in rules and SUSPECT in rules
    exchanged = SUSPECT.join(part.replace(SUSPECT, DIRECT) for part in rules.split(DIRECT))
    answer = ask_a_copy(tmp_path, exchanged, ASK_THE_DETECTOR, file="drift/core.lp")
    assert answer == [SUSPECT, DIRECT]
