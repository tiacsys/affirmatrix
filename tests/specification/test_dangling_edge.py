"""Verification suite for an edge that touches an absent node.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The
suspect detector decides that an edge whose endpoint is absent from the current
records is broken. The graph builder keeps that decision for an edge that was
never affirmed: it reports such an edge as broken, and every other edge that
was never affirmed as pending. ``graph status`` then lists a dangling strong
edge as broken and exits with status 1, and it counts a dangling evidence edge.

The library tests build graphs from literal records. The command-line tests use
a small would-be store, given with ``--current``, whose content directory is a
git repository (see ``evidence_support.make_world``). A dangling strong edge
there is an Implements edge from an implementation the store does not hold. A
dangling evidence edge is a Confirms edge to a specification the store does not
hold. No test reads a name the code does not have today, except inside a test
body, so this module collects before the code carries the change.

The last tests show what a dangling edge does to a proof. A strong edge that
touches a member of the scope blocks the proof if one of its ends is absent from
the whole graph. An end that exists outside the requested scope does not block it.
A dangling Witnesses edge makes its outcome incomplete, and does not count as
evidence.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

import affirmed_edges
from affirmatrix import drift, gates, graph, proof, records, satisfaction
from affirmatrix.records import LinkState

from . import rules_support as support
from .evidence_support import World, make_world, run
from .project_rules_support import bring_rules

ABSENT = "ABSENT"

#: Each strong kind, with the absent node at each of its two ends.
STRONG_ENDS = [
    ("Refines", ABSENT, "{requirement}"),
    ("Refines", "{requirement}", ABSENT),
    ("Verifies", ABSENT, "{requirement}"),
    ("Verifies", "{specification}", ABSENT),
    ("Implements", ABSENT, "{requirement}"),
    ("Implements", "{implementation}", ABSENT),
]
each_strong_end = pytest.mark.parametrize(
    ("kind", "from_end", "to_end"),
    STRONG_ENDS,
    ids=[f"{kind}-{'from' if start == ABSENT else 'to'}" for kind, start, _ in STRONG_ENDS],
)


class Source:
    """A record source built from literals."""

    def __init__(self, nodes=(), edges=()):
        self._nodes = list(nodes)
        self._edges = list(edges)

    def nodes(self):
        return iter(self._nodes)

    def edges(self):
        return iter(self._edges)


def _requirement(local_id: str) -> records.NodeRecord:
    anchor = records.ContentAnchor(
        digest=hashlib.sha256(local_id.encode()).digest(),
        repository="the-source-repo",
        path="pkg/module.py",
        locator="file",
    )
    return records.NodeRecord(local_id, "Requirement", {"contentHash": anchor})


def _strong_rows(document: dict) -> dict[tuple[str, str, str], str]:
    strong = {"Refines", "Verifies", "Implements"}
    return {
        (r["kind"], r["from"], r["to"]): r["state"]
        for r in document["edges"]
        if r["kind"] in strong
    }


def test_the_builder_keeps_a_broken_edge_that_was_never_affirmed() -> None:
    """The graph builder reports a never-affirmed edge its record reports as broken as broken.

    The builder gets two requirements and a Refines edge between them. The
    record of the edge carries no hash and claims the state broken. The built
    graph reports the edge as broken, and it still carries no hash.

    :verifies: SEG-SREQ-016
    :test-id: SEG-TS-104
    """
    source = Source(
        [_requirement("SREQ-1"), _requirement("SYS-1")],
        [records.EdgeRecord("SREQ-1", "SYS-1", "Refines", LinkState.BROKEN)],
    )

    (edge,) = graph.build(source).edges

    assert edge.state is LinkState.BROKEN
    assert edge.edge_hash is None


def test_the_builder_still_resets_other_unaffirmed_edges_to_pending() -> None:
    """The graph builder reports every other never-affirmed edge as pending.

    The builder gets three requirements and three edges. A Refines edge carries
    no hash and claims the state directly outdated. A second Refines edge is
    pending. A third carries the hash it was affirmed against and the state
    active. The built graph reports the first two as pending, and the third as
    active with its hash.

    :verifies: SEG-SREQ-016
    :test-id: SEG-TS-105
    """
    digest = hashlib.sha256(b"an edge hash, not recomputed here").digest()
    source = Source(
        [_requirement("A"), _requirement("B"), _requirement("C")],
        [
            records.EdgeRecord("A", "B", "Refines", LinkState.DIRECTLY_OUTDATED),
            records.EdgeRecord("B", "C", "Refines", LinkState.PENDING),
            records.EdgeRecord("A", "C", "Refines", LinkState.ACTIVE, digest),
        ],
    )

    built = graph.build(source)

    by_pair = {(e.from_id, e.to_id): e for e in built.edges}
    assert by_pair[("A", "B")].state is LinkState.PENDING
    assert by_pair[("B", "C")].state is LinkState.PENDING
    assert by_pair[("A", "C")].state is LinkState.ACTIVE
    assert by_pair[("A", "C")].edge_hash == digest


def test_a_never_affirmed_edge_to_an_absent_node_is_broken_after_the_derivation_and_the_build() -> (
    None
):
    """A never-affirmed edge to an absent node is broken in the graph built from the derivation.

    The current records hold one requirement and a Refines edge from it to a
    requirement that the records lack. The recorded records are empty. The
    suspect detector derives the edge and the builder builds the derived
    records. The built graph reports the edge as broken.

    :verifies: SEG-SREQ-016
    :test-id: SEG-TS-106
    """
    current = Source(
        [_requirement("SREQ-1")],
        [records.EdgeRecord("SREQ-1", "SYS-GONE", "Refines", LinkState.PENDING)],
    )

    derivation = drift.derive(recorded=Source(), current=current)
    (edge,) = graph.build(derivation).edges

    assert edge.state is LinkState.BROKEN


def test_graph_status_lists_a_dangling_strong_edge_as_broken_and_exits_1(
    tmp_path: Path, capsys
) -> None:
    """A never-affirmed strong edge to an absent node is a broken row and gives exit status 1.

    The current stream is a store with a Verifies edge and an Implements edge
    between present nodes, and a second Implements edge from an implementation
    the store does not hold. Nothing is affirmed. :cmd:`graph status` lists the
    second Implements edge as broken, lists the other two edges as pending, and
    exits with status 1. The same store without the second Implements edge
    exits with status 0 and lists two pending edges.

    :verifies: SEG-SREQ-083
    :test-id: SEG-TS-107
    """
    sound = make_world(tmp_path / "sound", outcomes=())
    status, out = run(capsys, "graph", "status", "--json", *sound.args())
    assert status == 0
    assert set(_strong_rows(json.loads(out)).values()) == {"pending"}

    dangling = make_world(tmp_path / "dangling", outcomes=(), dangling_strong=True)
    status, out = run(capsys, "graph", "status", "--json", *dangling.args())

    assert status == 1
    assert _strong_rows(json.loads(out)) == {
        ("Verifies", "TS-1", "SREQ-1"): "pending",
        ("Implements", "pkg.fn", "SREQ-1"): "pending",
        ("Implements", "pkg.gone", "SREQ-1"): "broken",
    }


def test_graph_status_lists_an_affirmed_edge_whose_endpoint_left_as_broken(
    tmp_path: Path, capsys
) -> None:
    """An affirmed strong edge whose endpoint leaves the stream is a broken row and gives exit 1.

    One Verifies edge is affirmed over a store. The store is then changed so
    that it no longer holds the requirement the edge ends at.
    :cmd:`graph status` lists the Verifies edge as broken and exits with status
    1.

    :verifies: SEG-SREQ-083
    :test-id: SEG-TS-108
    """
    world = make_world(tmp_path, outcomes=())
    status, _ = run(
        capsys,
        "edge",
        "affirm",
        *world.args(),
        "--kind",
        "Verifies",
        "--from",
        "TS-1",
        "--to",
        "SREQ-1",
        "--role",
        "fixture-reviewer",
        "--reason",
        "",
    )
    assert status == 0
    nodes = world.store / "nodes" / "requirements.toml"
    nodes.write_text(
        nodes.read_text(encoding="utf-8").replace('"SREQ-1"', '"SREQ-9"'), encoding="utf-8"
    )

    status, out = run(capsys, "graph", "status", "--json", *world.args())

    assert status == 1
    assert _strong_rows(json.loads(out))[("Verifies", "TS-1", "SREQ-1")] == "broken"


def test_graph_status_counts_a_dangling_confirms_edge_and_exits_1(tmp_path: Path, capsys) -> None:
    """A Confirms edge to an absent specification gives exit status 1 and one dangling count.

    The current stream is a store with one outcome recorded at the revision of
    the implementation repository, its Confirms and Witnesses edges, and a
    second Confirms edge to a specification the store does not hold.
    :cmd:`graph status` runs with that revision. It exits with status 1. Its
    evidence section counts one outcome at the current revision, no outcome at
    another revision and one dangling edge.

    :verifies: SEG-SREQ-083
    :test-id: SEG-TS-109
    """
    world = make_world(tmp_path, outcomes=("head",), absent_specification=True)

    status, out = run(capsys, "graph", "status", "--json", *world.args(), "--revision", world.head)

    assert status == 1
    assert json.loads(out)["evidence"] == {"current": 1, "stale": 0, "dangling": 1}


def test_graph_status_lists_pending_strong_edges_as_pending_and_exits_0(
    tmp_path: Path, capsys
) -> None:
    """Never-affirmed strong edges between present nodes are pending rows and give exit status 0.

    The current stream is a store with an outcome and its evidence edges, one
    Verifies edge and one Implements edge, all endpoints present, nothing
    affirmed, and a clean implementation repository that the configuration
    names. :cmd:`graph status` lists both strong edges as pending and exits with
    status 0.

    :verifies: SEG-SREQ-082
    :test-id: SEG-TS-110
    """
    world = make_world(tmp_path, outcomes=("head",))

    status, out = run(capsys, "graph", "status", "--json", *world.args())

    assert status == 0
    assert _strong_rows(json.loads(out)) == {
        ("Verifies", "TS-1", "SREQ-1"): "pending",
        ("Implements", "pkg.fn", "SREQ-1"): "pending",
    }


def test_the_gate_names_a_broken_strong_edge_as_broken() -> None:
    """The gate lists a broken strong edge as not ready, with the detail broken.

    The built graph holds two requirements and a Refines edge between them that
    carries no hash and whose record reports the state broken. The package gate
    lists that edge among its unready edges, in the state broken, and gives its
    finding the detail broken. The report is blocked.

    :verifies: SEG-SREQ-016
    :test-id: SEG-TS-111
    """
    built = graph.build(
        Source(
            [_requirement("SREQ-1"), _requirement("SYS-1")],
            [records.EdgeRecord("SREQ-1", "SYS-1", "Refines", LinkState.BROKEN)],
        )
    )

    report = gates.package_gate(
        built,
        evaluation_date=date(2026, 6, 1),
        current_revision="a-revision",
        rules=satisfaction.starter_rules(),
    )

    (edge,) = report.unready_edges
    assert edge.state is LinkState.BROKEN
    details = [d.detail for d in report.diagnostics if d.subject == "SREQ-1 -> SYS-1 (Refines)"]
    assert details == ["broken"]
    assert report.blocked


def test_case_sync_keeps_a_dangling_edge_which_is_pending_when_the_node_returns(
    tmp_path: Path, capsys
) -> None:
    """Case sync stores a dangling edge. It is broken, and pending once the node returns.

    The current stream is a store whose Implements edge starts at an
    implementation the store does not hold. :cmd:`case sync` exits with status 0
    and the case holds that edge. :cmd:`graph status` gives it as broken. The
    store then gains that implementation. The next :cmd:`case sync` exits with
    status 0, the case holds the same edge, and :cmd:`graph status` gives it as
    pending.

    :verifies: SEG-SREQ-072
    :test-id: SEG-TS-112
    """
    world = make_world(tmp_path, outcomes=(), dangling_strong=True)
    document = world.case / "edges" / "implements.jsonld"

    def stored() -> dict:
        entries = json.loads(document.read_text(encoding="utf-8"))["@graph"]
        (entry,) = [e for e in entries if e["seg:from"].endswith("/pkg.gone")]
        return entry

    def state() -> str:
        _, out = run(capsys, "graph", "status", "--json", *world.args())
        (row,) = [row for row in json.loads(out)["edges"] if row["from"] == "pkg.gone"]
        return row["state"]

    assert run(capsys, "case", "sync", *world.args())[0] == 0
    before = stored()
    assert state() == "broken"

    nodes = world.store / "nodes" / "implementations.toml"
    with nodes.open("a", encoding="utf-8") as handle:
        handle.write('"pkg.gone" = { apiHash = "api.txt", bodyHash = "body.txt" }\n')

    assert run(capsys, "case", "sync", *world.args())[0] == 0
    assert stored() == before
    assert state() == "pending"


# ── A link with an absent end, and the proof ────────────────────────────────


def _ready(built: graph.Graph, scope: str) -> gates.CoverageReport:
    """The report of the gate for the scope of one requirement."""
    _, report = proof.check_readiness(
        built,
        [scope],
        snapshot_timestamp=datetime(2026, 6, 1, tzinfo=UTC),
        evaluation_date=support.EVALUATION_DATE,
        current_revision=support.CURRENT_REVISION,
        rules=satisfaction.starter_rules(),
    )
    return report


def _unready(report: gates.CoverageReport) -> list[tuple[str, str | None, bool]]:
    """Each finding on a strong link: its subject, its detail and whether it blocks."""
    return [
        (d.subject, d.detail, d.severity.blocks_package)
        for d in report.diagnostics
        if d.condition is gates.Condition.UNREADY_EDGE
    ]


@each_strong_end
def test_a_strong_link_with_an_absent_end_blocks_the_gate(
    kind: str, from_end: str, to_end: str
) -> None:
    """A strong link that touches the scope blocks the gate if one of its ends is absent.

    A graph has one covered requirement, and the package gate does not block it.
    Then the graph gets one more strong link, in the state broken. One end of the
    link is the requirement, its test specification or its implementation. The
    graph holds no node for the other end. The gate lists the link as a blocking
    finding with the detail broken, and the report is blocked. The result is the
    same for the whole graph and for the scope of the requirement. This holds for
    Refines, Verifies and Implements, and for each of the two ends.

    :verifies: SEG-SREQ-043
    :test-id: SEG-TS-673
    """
    names = {
        "requirement": "SREQ-1",
        "specification": "SREQ-1/spec",
        "implementation": "SREQ-1/code",
    }
    start, end = from_end.format(**names), to_end.format(**names)
    nodes, links = support.covered("SREQ-1")
    assert not support.gate(support.build(nodes, links)).blocked

    built = support.build(nodes, [*links, support.link(kind, start, end, LinkState.BROKEN)])

    for report in (support.gate(built), _ready(built, "SREQ-1")):
        assert _unready(report) == [(f"{start} -> {end} ({kind})", "broken", True)]
        assert report.blocked


def test_a_requirement_without_evidence_blocks_if_its_only_child_is_absent() -> None:
    """A requirement without evidence blocks the gate if its only child is absent.

    A graph has one requirement without a test and without an implementation. The
    one Refines link to this requirement is broken, because the graph holds no node
    for the child. The package gate lists the link as a blocking finding with the
    detail broken, and the report is blocked. The result is the same for the whole
    graph and for the scope of the requirement.

    :verifies: SEG-SREQ-043
    :test-id: SEG-TS-674
    """
    link = support.link("Refines", ABSENT, "SREQ-1", LinkState.BROKEN)
    built = support.build([support.requirement("SREQ-1")], [link])

    for report in (support.gate(built), _ready(built, "SREQ-1")):
        assert report.blocked
        assert _unready(report) == [(f"{ABSENT} -> SREQ-1 (Refines)", "broken", True)]


def _affirmed_world(tmp_path: Path, capsys) -> World:
    """A case with one covered requirement, and every strong link affirmed and committed."""
    world = make_world(tmp_path)
    assert run(capsys, "case", "sync", *world.args())[0] == 0
    for kind in ("Verifies", "Implements"):
        reasons = ["--role", "fixture-reviewer", "--reason", "a synthetic affirmation"]
        revision = ["--revision", world.head]
        affirm = ["edge", "affirm", *world.args(), "--kind", kind, *reasons, *revision]
        assert run(capsys, *affirm)[0] == 0
    affirmed_edges.commit_case(world.case)
    return world


def _add_link(world: World, kind: str, start: str, end: str) -> None:
    """Add one link to the current stream."""
    path = world.store / "edges" / "coverage.toml"
    text = path.read_text(encoding="utf-8")
    pair = json.dumps([start, end])
    if f"{kind} = [" in text:
        text = text.replace(f"{kind} = [", f"{kind} = [{pair}, ")
    else:
        text += f"{kind} = [{pair}]\n"
    path.write_text(text, encoding="utf-8")


def _packages(world: World) -> list[Path]:
    return sorted((world.case / "proofs").glob("*"))


@each_strong_end
def test_proof_check_and_proof_generate_refuse_a_scope_with_an_absent_end(
    tmp_path: Path, capsys, kind: str, from_end: str, to_end: str
) -> None:
    """proof check and proof generate refuse a scope with a strong link that has an absent end.

    A case has one covered requirement, and each of its strong links is affirmed.
    :cmd:`proof check` for this requirement exits with status 0. Then the current
    stream gets one more strong link. One end of the link is the requirement, its
    test specification or its implementation. The stream holds no node for the
    other end. :cmd:`proof check` exits with status 1, and its machine-readable
    report is blocked and lists the link with the state broken. :cmd:`proof generate`
    exits with status 1, and it names the link as a finding. The case holds no
    evidence package. This holds for Refines, Verifies and Implements, and for each
    of the two ends.

    :verifies: SEG-SREQ-043
    :verifies: SEG-SREQ-046
    :test-id: SEG-TS-675
    """
    names = {"requirement": "SREQ-1", "specification": "TS-1", "implementation": "pkg.fn"}
    start, end = from_end.format(**names), to_end.format(**names)
    world = _affirmed_world(tmp_path, capsys)
    arguments = [*world.args(), "--scope", "SREQ-1"]
    assert run(capsys, "proof", "check", *arguments)[0] == 0

    _add_link(world, kind, start, end)

    status, out = run(capsys, "proof", "check", "--json", *arguments)
    assert status == 1
    report = json.loads(out)
    assert report["blocked"]
    assert report["unreadyEdges"] == [{"from": start, "to": end, "kind": kind, "state": "broken"}]

    status, out = run(capsys, "proof", "generate", *arguments)
    assert status == 1
    assert f"{start} -> {end} ({kind})" in out
    assert _packages(world) == []


#: Rules of a project that accept every link, also one that leads nowhere.
ACCEPT_EVERY_LINK = """
satisfied(Item) :- node(Item, "Requirement").
blocks(Item, "a test run ended with an error") :- result(Item, "error").
note(link(From, Type, To), "this link leads nowhere") :- link(From, Type, To, "broken").
"""


@each_strong_end
def test_no_package_is_made_for_an_absent_end_that_the_project_accepts(
    tmp_path: Path, capsys, kind: str, from_end: str, to_end: str
) -> None:
    """proof generate makes no package for a link with an absent end that the project accepts.

    The rules of a project accept every link, and :cmd:`proof generate` makes a package for
    its one covered requirement. Then the current stream gets a second requirement and a link
    to it from an absent node. This link does not touch the scope, so the project still gets
    a package. Then a strong link of the scope itself gets an absent end.
    :cmd:`proof check` gives the verdict of the rules: status 0, and a note on this link.
    :cmd:`proof generate` does not end with status 0, names the link, and writes no package.

    :verifies: SEG-SREQ-533
    :test-id: SEG-TS-730
    """
    names = {"requirement": "SREQ-1", "specification": "TS-1", "implementation": "pkg.fn"}
    start, end = from_end.format(**names), to_end.format(**names)
    world = _affirmed_world(tmp_path, capsys)
    bring_rules(world.case, ACCEPT_EVERY_LINK)
    arguments = [*world.args(), "--scope", "SREQ-1"]

    requirements = world.store / "nodes" / "requirements.toml"
    text = requirements.read_text(encoding="utf-8")
    requirements.write_text(text + '"SREQ-2" = { contentHash = "req.txt" }\n', encoding="utf-8")
    _add_link(world, "Implements", "GONE", "SREQ-2")
    status, out = run(capsys, "proof", "generate", *arguments)
    assert status == 0, out
    (made,) = _packages(world)
    shutil.rmtree(made)

    _add_link(world, kind, start, end)

    status, out = run(capsys, "proof", "check", "--json", *arguments)
    assert status == 0, out
    subject = f"{start} -> {end} ({kind})"
    assert [(one["condition"], one["subject"]) for one in json.loads(out)["diagnostics"]] == [
        ("this link leads nowhere", subject)
    ]

    status, out = run(capsys, "proof", "generate", *arguments)
    assert status != 0
    assert start in out and end in out and kind in out
    assert _packages(world) == []


def test_a_link_that_leaves_a_partial_scope_does_not_block_it() -> None:
    """A strong link does not block a partial scope if its other end exists outside the scope.

    A graph has a parent and a covered child. The Refines link between them is
    pending. The implementation and the test specification of the child also have a
    pending link to another requirement. The parent also has a broken Refines link
    from a child that is absent from the graph. The scope of the covered child
    holds neither the parent nor the other requirement. The report of the package
    gate for this scope has no finding, and it is not blocked.

    :verifies: SEG-SREQ-043
    :test-id: SEG-TS-676
    """
    nodes, links = support.covered("SREQ-1")
    nodes += [support.requirement("SYS-1"), support.requirement("SREQ-2")]
    links += [
        support.link("Refines", "SREQ-1", "SYS-1", LinkState.PENDING),
        support.link("Implements", "SREQ-1/code", "SREQ-2", LinkState.PENDING),
        support.link("Verifies", "SREQ-1/spec", "SREQ-2", LinkState.PENDING),
        support.link("Refines", ABSENT, "SYS-1", LinkState.BROKEN),
    ]

    report = _ready(support.build(nodes, links), "SREQ-1")

    assert report.diagnostics == ()
    assert not report.blocked


def test_an_outcome_that_witnesses_an_absent_implementation_is_no_evidence() -> None:
    """The gate discards an outcome if the implementation that it witnesses is absent.

    A graph has one leaf with an active Verifies link and an active Implements
    link. The one outcome of its test specification passed. The Witnesses link of
    this outcome leads to an implementation that is absent from the graph. The
    package gate reports the outcome as discarded, and it reports a coverage gap at
    the leaf. The report has no other finding, and it is blocked. The result is the
    same for the whole graph and for the scope of the leaf.

    :verifies: SEG-SREQ-355
    :test-id: SEG-TS-677
    """
    nodes, links = support.covered("SREQ-1")
    links = [link for link in links if link.kind != "Witnesses"]
    links.append(support.link("Witnesses", "SREQ-1/outcome", ABSENT, LinkState.BROKEN))
    built = support.build(nodes, links)

    for report in (support.gate(built), _ready(built, "SREQ-1")):
        assert support.blocking(report) == [(gates.Condition.COVERAGE_GAP, "SREQ-1")]
        assert support.informing(report) == [(gates.Condition.DISCARDED_OUTCOME, "SREQ-1/outcome")]
        assert report.blocked


def test_a_requirement_whose_only_parent_is_absent_counts_as_top_level() -> None:
    """A proof is not total if it lacks a requirement whose parents are all absent.

    A graph has two covered requirements. The first one refines nothing. The second
    one refines a parent that is absent from the graph. The scope of the first
    requirement is not blocked, and its evidence package says that the scope is not
    total. The scope of both requirements is total. The gate blocks it, and the only
    finding is the broken Refines link to the absent parent.

    :verifies: SEG-SREQ-039
    :test-id: SEG-TS-694
    """
    nodes, links = support.covered("SREQ-1")
    more_nodes, more_links = support.covered("SREQ-9")
    broken = support.link("Refines", "SREQ-9", ABSENT, LinkState.BROKEN)
    built = support.build([*nodes, *more_nodes], [*links, *more_links, broken])
    inputs = {
        "snapshot_timestamp": datetime(2026, 6, 1, tzinfo=UTC),
        "evaluation_date": support.EVALUATION_DATE,
        "current_revision": support.CURRENT_REVISION,
        "rules": satisfaction.starter_rules(),
    }

    package = proof.assemble(built, ["SREQ-1"], **inputs)
    assert package.documents[proof.EVIDENCE_MANIFEST]["total"] is False

    scope, report = proof.check_readiness(built, ["SREQ-1", "SREQ-9"], **inputs)
    assert scope.total
    assert report.blocked
    assert _unready(report) == [(f"SREQ-9 -> {ABSENT} (Refines)", "broken", True)]
    assert len(report.diagnostics) == 1
