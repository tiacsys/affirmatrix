"""Verification suite for what ``case sync`` says it did.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirements named in its ``:verifies:`` markers.

The current stream is a small would-be store over a git repository that the
test makes (see ``sync_summary_support``). Each content hash of a node has a
file of its own, so a test can change one hash alone. An edge is affirmed with
``edge affirm``. A record leaves the stream when the store is rewritten without
it. The expected numbers follow from the graph of the test, and the case
documents are read as JSON.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from affirmatrix.case import AffirmationStore
from affirmatrix.records import ContentAnchor, NodeRecord

from . import edge_diff_support as diff
from . import needs_affirmation_support as needs
from . import sync_summary_support as support
from . import vanished_support as stored
from .evidence_support import LEGACY_CASE
from .sync_summary_support import EDGES, IMPLEMENTS, NODES, REFINES, VERIFIES, Items, Links

_NO_ITEMS = "SEG-SREQ-395: case sync states no count of the nodes"
_NO_LINKS = "SEG-SREQ-396: case sync states no count of the edges"
_NO_NEEDS = "SEG-SREQ-397: case sync does not state what needs an affirmation"
_NO_ORDER = "SEG-SREQ-398: case sync prints no counts after the removals"
_NO_CONFIG = "SEG-SREQ-399: case sync does not name the configuration it used"

CALLS = ("Calls", "pkg.fn", "pkg.other")
WITH_CALL = {**NODES, "pkg.other": "Implementation"}


def red(reason: str):
    return pytest.mark.xfail(strict=True, reason=reason)


def _synced(capsys, tmp_path: Path, monkeypatch, **graph) -> diff.World:
    """A world whose case holds the records of the stream."""
    world = support.build(tmp_path, monkeypatch, **graph)
    support.sync(world, capsys)
    return world


# --- the nodes ----------------------------------------------------------------


@red(_NO_ITEMS)
def test_a_first_sync_counts_every_node_as_new(tmp_path: Path, capsys, monkeypatch) -> None:
    """A first case sync states that every node it wrote is new.

    A case holds nothing and the stream has four nodes. Case sync states 4 new,
    0 changed and 0 removed nodes, and 4 nodes in the case.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-528
    """
    world = support.build(tmp_path, monkeypatch)

    out = support.sync(world, capsys)

    assert support.items(out) == Items(new=4, changed=0, removed=0, held=4)
    assert len(stored.stored_nodes(world)) == 4


@red(_NO_ITEMS)
def test_a_second_sync_counts_no_node_as_new_changed_or_removed(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """A case sync of a stream that has not changed prints its zeros.

    The case is synced and the stream stays as it is. A second case sync states
    0 new, 0 changed and 0 removed nodes, and 4 nodes in the case.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-529
    """
    world = _synced(capsys, tmp_path, monkeypatch)

    out = support.sync(world, capsys)

    assert support.items(out) == Items(new=0, changed=0, removed=0, held=4)


@red(_NO_ITEMS)
@pytest.mark.parametrize(
    ("local_id", "hash_names"),
    [
        ("REQ-A", ["contentHash"]),
        ("pkg.fn", ["apiHash"]),
        ("pkg.fn", ["bodyHash"]),
        ("pkg.fn", ["apiHash", "bodyHash"]),
        ("TS-A", ["implHash"]),
    ],
    ids=["content", "api", "body", "api-and-body", "impl"],
)
def test_a_node_with_a_changed_content_hash_counts_once_as_changed(
    tmp_path: Path, capsys, monkeypatch, local_id: str, hash_names: list[str]
) -> None:
    """A node counts as changed when a content hash differs from the recorded one.

    The case is synced. The text of the files of one or two content hashes of
    one node changes. Case sync states 1 changed node, 0 new and 0 removed
    nodes, and 4 nodes in the case.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-530
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    for hash_name in hash_names:
        world.change(support.file_of(local_id, hash_name))

    out = support.sync(world, capsys)

    assert support.items(out) == Items(new=0, changed=1, removed=0, held=4)


@red(_NO_ITEMS)
def test_a_new_node_is_not_counted_as_changed(tmp_path: Path, capsys, monkeypatch) -> None:
    """A node that the case did not hold counts as new only.

    The case is synced. The stream gets one more requirement. Case sync states
    1 new, 0 changed and 0 removed nodes, and 5 nodes in the case.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-531
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    support.write_stream(world, nodes={**NODES, "REQ-B": "Requirement"})

    out = support.sync(world, capsys)

    assert support.items(out) == Items(new=1, changed=0, removed=0, held=5)


@red(_NO_ITEMS)
def test_a_node_with_a_new_anchor_and_the_same_hash_is_not_changed(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """A node whose file has moved and has the same bytes does not count as changed.

    The case is synced. The file of one requirement moves, and the stream names
    the new path. The record of the node in the case changes, and its content
    hash does not. Case sync states 0 new, 0 changed and 0 removed nodes.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-532
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    before = stored.stored_nodes(world)["REQ-A"]
    usual = support.file_of("REQ-A", "contentHash")
    moved = "moved/REQ-A.txt"
    world.write(moved, (world.content / usual).read_bytes())
    (world.content / usual).unlink()
    support.write_stream(world, moved={usual: moved})

    out = support.sync(world, capsys)

    assert stored.stored_nodes(world)["REQ-A"] != before
    assert support.items(out) == Items(new=0, changed=0, removed=0, held=4)


@red(_NO_ITEMS)
def test_a_node_that_only_gets_an_extraction_revision_is_not_changed(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """A node that the sync writes with only a new extraction revision is not changed.

    The case is synced with a configuration that maps no repository, so no node
    record has an extraction revision. The configuration then maps the
    repository, and the files stay as they are. Case sync writes the revision
    into the records, and states 0 new, 0 changed and 0 removed nodes.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-533
    """
    world = support.build(tmp_path, monkeypatch)
    support.configure(world)
    support.sync(world, capsys)
    before = stored.stored_nodes(world)["REQ-A"]
    assert "seg:extractedFrom" not in before or not before["seg:extractedFrom"]
    support.configure(world, repositories={str(world.content): str(world.content)})

    out = support.sync(world, capsys)

    assert stored.stored_nodes(world)["REQ-A"]["seg:extractedFrom"]
    assert support.items(out) == Items(new=0, changed=0, removed=0, held=4)


@red(_NO_ITEMS)
def test_a_removed_node_is_counted_and_is_not_held(tmp_path: Path, capsys, monkeypatch) -> None:
    """The number of nodes in the case is the number after the removals.

    The case is synced. One test specification and its edge leave the stream.
    Case sync states 0 new, 0 changed and 1 removed node, and 3 nodes in the
    case, which is the number of node records that the case then holds.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-534
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    nodes = {name: kind for name, kind in NODES.items() if name != "TS-A"}
    support.write_stream(world, nodes=nodes, edges=[REFINES, IMPLEMENTS])

    out = support.sync(world, capsys)

    assert support.items(out) == Items(new=0, changed=0, removed=1, held=3)
    assert len(stored.stored_nodes(world)) == 3


@red(_NO_ITEMS)
def test_the_removed_counts_include_the_stored_evidence(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """The counts of removed records include test outcome nodes and evidence edges.

    A case of an earlier version holds 10 test outcome nodes and 22 evidence
    edges, and there is no configuration file. Case sync from a stream of the
    design alone removes them. The stated numbers of removed nodes and edges are
    the numbers of records that the case held before and does not hold now, and
    the stated numbers in the case are the numbers of records that it holds.

    :verifies: SEG-SREQ-395
    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-535
    """
    monkeypatch.chdir(tmp_path)
    root, stream = tmp_path / "case", tmp_path / "stream"
    shutil.copytree(LEGACY_CASE / "case", root)
    shutil.copytree(LEGACY_CASE / "stream", stream)
    (stream / "nodes" / "test_outcomes.toml").unlink()
    (stream / "edges" / "evidence.toml").unlink()
    world = diff.World(root=stream, content=stream, checkout=stream, case=root, config=root)
    nodes, edges = set(stored.stored_nodes(world)), set(stored.stored_edges(world))

    out = support.run(["case", "sync", "--case", "case", "--current", "stream"], capsys)

    nodes_after, edges_after = set(stored.stored_nodes(world)), set(stored.stored_edges(world))
    assert len(nodes - nodes_after) >= 10 and len(edges - edges_after) >= 22
    found_items, found_links = support.items(out), support.links(out)
    assert (found_items.removed, found_items.held) == (len(nodes - nodes_after), len(nodes_after))
    assert (found_links.removed, found_links.held) == (len(edges - edges_after), len(edges_after))


@red(_NO_ITEMS)
def test_a_kept_waiver_node_is_held_and_not_removed(tmp_path: Path, capsys, monkeypatch) -> None:
    """A waiver node that is not in the stream counts as held.

    The case is synced and then holds one waiver node, which the stream does not
    have. Case sync keeps it. It states 0 removed nodes and 5 nodes in the case.

    :verifies: SEG-SREQ-395
    :test-id: SEG-TS-536
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    anchor = ContentAnchor(digest=b"0" * 32, repository="r", path="p", locator="file")
    waiver = NodeRecord(
        "WVR-1", "Waiver", {"contentHash": anchor}, expiry=date(2099, 1, 1), approver="A. Reviewer"
    )
    AffirmationStore(root=world.case).write_nodes([waiver])

    out = support.sync(world, capsys)

    assert support.items(out) == Items(new=0, changed=0, removed=0, held=5)
    assert len(stored.stored_nodes(world)) == 5


# --- the edges ----------------------------------------------------------------


@red(_NO_LINKS)
def test_a_first_sync_counts_every_edge_as_new(tmp_path: Path, capsys, monkeypatch) -> None:
    """A first case sync states that every edge it wrote is new.

    A case holds nothing and the stream has three edges. Case sync states 3 new,
    0 removed, 0 edges with a new state and 3 edges in the case.

    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-537
    """
    world = support.build(tmp_path, monkeypatch)

    out = support.sync(world, capsys)

    assert support.links(out) == Links(new=3, removed=0, new_state=0, held=3)
    assert len(stored.stored_edges(world)) == 3


@red(_NO_LINKS)
@pytest.mark.parametrize("changed", [False, True], ids=["unchanged", "after-change"])
def test_a_sync_of_a_stream_already_synced_counts_no_edge(
    tmp_path: Path, capsys, monkeypatch, changed: bool
) -> None:
    """A case sync of a stream that the case has already taken prints its zeros.

    The case is synced and one edge is affirmed. In one case the stream stays as
    it is, and in the other case one file changes. Case sync runs once. The
    next case sync states 0 new, 0 removed and 0 edges with a new state, and 3
    edges in the case.

    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-538
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    support.affirm(world, capsys, REFINES)
    if changed:
        world.change(support.file_of("SYS-1", "contentHash"))
    # The sync after an affirmation can give the affirmed edge another state.
    support.sync(world, capsys)

    out = support.sync(world, capsys)

    assert support.links(out) == Links(new=0, removed=0, new_state=0, held=3)


@red(_NO_LINKS)
def test_a_new_edge_counts_only_as_new(tmp_path: Path, capsys, monkeypatch) -> None:
    """An edge that the case did not hold does not count as an edge with a new state.

    The case is synced. The stream gets a requirement with an edge to the top
    requirement, and an edge to a node that does not exist, which is broken.
    Case sync states 2 new, 0 removed and 0 edges with a new state, and 5 edges
    in the case.

    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-539
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    support.write_stream(
        world,
        nodes={**NODES, "REQ-B": "Requirement"},
        edges=[*EDGES, ("Refines", "REQ-B", "SYS-1"), ("Refines", "REQ-B", "SYS-GONE")],
    )

    out = support.sync(world, capsys)

    assert support.links(out) == Links(new=2, removed=0, new_state=0, held=5)


@red(_NO_LINKS)
@pytest.mark.parametrize("affirmed", [True, False], ids=["affirmed", "never-affirmed"])
def test_a_removed_edge_is_counted_and_is_not_held(
    tmp_path: Path, capsys, monkeypatch, affirmed: bool
) -> None:
    """A vanished strong edge that the sync removes counts as removed.

    The case is synced, and the edge of the test specification is affirmed or
    not. The edge leaves the stream and both of its ends stay. Case sync states
    0 new, 1 removed and 0 edges with a new state, and 2 edges in the case.

    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-540
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    if affirmed:
        support.affirm(world, capsys, VERIFIES)
    support.write_stream(world, edges=[REFINES, IMPLEMENTS])

    out = support.sync(world, capsys)

    assert support.links(out) == Links(new=0, removed=1, new_state=0, held=2)
    assert len(stored.stored_edges(world)) == 2


@red(_NO_LINKS)
def test_a_kept_vanished_edge_is_held_and_not_removed(tmp_path: Path, capsys, monkeypatch) -> None:
    """A vanished edge of a kind that is not strong counts as held.

    The case is synced with a Calls edge. The edge leaves the stream. Case sync
    keeps it. It states 0 new, 0 removed and 0 edges with a new state, and 4
    edges in the case.

    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-541
    """
    world = _synced(capsys, tmp_path, monkeypatch, nodes=WITH_CALL, edges=[*EDGES, CALLS])
    support.write_stream(world, nodes=WITH_CALL, edges=EDGES)

    out = support.sync(world, capsys)

    assert support.links(out) == Links(new=0, removed=0, new_state=0, held=4)
    assert len(stored.stored_edges(world)) == 4


@red(_NO_LINKS)
@pytest.mark.parametrize("what", ["outdated", "broken"])
def test_an_edge_whose_stored_state_differs_counts_as_a_new_state(
    tmp_path: Path, capsys, monkeypatch, what: str
) -> None:
    """The number of edges with a new state is the number whose stored state differs.

    The case is synced, and the edges of the requirement and the implementation
    are affirmed. In one case the text of the top requirement changes. In the
    other case the top requirement leaves the stream and its edge stays. Case
    sync states as many edges with a new state as the case holds with another
    state than before, and 0 new and 0 removed edges.

    :verifies: SEG-SREQ-396
    :test-id: SEG-TS-542
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    support.affirm(world, capsys, REFINES, IMPLEMENTS)
    before = {edge: row["seg:linkState"] for edge, row in stored.stored_edges(world).items()}
    if what == "outdated":
        world.change(support.file_of("SYS-1", "contentHash"))
    else:
        nodes = {name: kind for name, kind in NODES.items() if name != "SYS-1"}
        support.write_stream(world, nodes=nodes)

    out = support.sync(world, capsys)

    after = {edge: row["seg:linkState"] for edge, row in stored.stored_edges(world).items()}
    differing = [edge for edge in before if before[edge] != after[edge]]
    assert REFINES in differing
    assert support.links(out) == Links(new=0, removed=0, new_state=len(differing), held=3)


# --- what needs an affirmation ------------------------------------------------


@red(_NO_NEEDS)
def test_case_sync_states_how_many_edges_need_an_affirmation(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """Case sync states how many affirmable edges the case holds, changed or not.

    A case holds edges in every state (see ``needs_affirmation_support``). Eight
    of them are affirmable. Case sync runs twice, and the second run changes
    nothing. Each run states that 8 links need an affirmation.

    :verifies: SEG-SREQ-397
    :test-id: SEG-TS-543
    """
    world = needs.state_world(tmp_path, monkeypatch, capsys)
    monkeypatch.chdir(tmp_path)

    first = support.sync(world, capsys)
    second = support.sync(world, capsys)

    assert support.needing(first) == len(needs.NEEDING) == 8
    assert support.needing(second) == 8


@red(_NO_NEEDS)
def test_one_affirmable_edge_is_stated_in_the_singular(tmp_path: Path, capsys, monkeypatch) -> None:
    """One affirmable edge gives ``1 link needs an affirmation``.

    The case holds three strong edges, two of them affirmed, a broken edge and a
    Calls edge. Case sync states that 1 link needs an affirmation, and prints a
    command.

    :verifies: SEG-SREQ-397
    :test-id: SEG-TS-544
    """
    edges = [*EDGES, ("Refines", "REQ-A", "SYS-GONE"), CALLS]
    world = _synced(capsys, tmp_path, monkeypatch, nodes=WITH_CALL, edges=edges)
    support.affirm(world, capsys, REFINES, IMPLEMENTS)

    out = support.sync(world, capsys)

    assert support.needing(out) == 1
    assert len(support.command_lines(out)) == 1


#: How the operator names the configuration, the case and the current stream.
#: ``None`` stands for an option that is not given.
_GIVEN = {
    "all-relative": ("own-case.yaml", "own-case", "own-store"),
    "all-absolute": ("{root}/own-case.yaml", "{root}/own-case", "{root}/own-store"),
    "with-spaces": ("own case.yaml", "own case", "own store"),
    "none": (None, None, None),
    "case-only": (None, "own-case", None),
    "config-only": ("own-case.yaml", None, None),
}


@red(_NO_NEEDS)
@pytest.mark.parametrize("given", list(_GIVEN.values()), ids=list(_GIVEN))
def test_the_printed_command_lists_the_stated_edges(
    tmp_path: Path, capsys, monkeypatch, given: tuple[str | None, str | None, str | None]
) -> None:
    """The printed command, run from the same directory, lists the edges that were counted.

    The operator gives case sync the configuration, the case and the current
    stream as relative paths, as absolute paths, as paths with a space, not at
    all, or in part. What is given is not the default, and what is not given
    comes from the default file and the configuration. The printed command
    names every option that the operator gave, with the same file or directory.
    The command lists exactly as many edges as case sync states.

    :verifies: SEG-SREQ-397
    :test-id: SEG-TS-545
    """
    world = support.build(tmp_path, monkeypatch, nodes=WITH_CALL, edges=[*EDGES, CALLS])
    config, case, current = (
        value if value is None else value.format(root=tmp_path) for value in given
    )
    support.configure_producer(world)
    if config is not None:
        world = replace(world, config=world.config.rename(tmp_path / config))
    if case is not None:
        world = replace(world, case=world.case.rename(tmp_path / case))
    if current is not None:
        (tmp_path / current).symlink_to(world.root, target_is_directory=True)
        # The repository of an anchor is the content directory below the stream as it is named.
        name = str(Path(current) / "content")
        support.configure(world, repositories={name: str(world.content)})
    options = {
        name: value
        for name, value in (("--config", config), ("--case", case), ("--current", current))
        if value is not None
    }
    argv = ["case", "sync", *(word for pair in options.items() for word in pair)]
    support.run(argv, capsys)
    affirm = ["edge", "affirm", "--role", "Reviewer", "--reason", "checked"]
    affirm += [word for pair in options.items() for word in pair]
    support.run([*affirm, "--kind", "Refines", "--from", "REQ-A", "--to", "SYS-1"], capsys)

    out = support.run(argv, capsys)

    stated = support.needing(out)
    assert stated == 2
    words = support.command(out)
    printed = support.options_of(words)
    for name, value in options.items():
        assert name in printed, f"the command does not name {name}: {words}"
        assert Path(printed[name]).resolve() == Path(value).resolve(), words
    listed = json.loads(support.run([*words, "--json"], capsys))["edges"]
    assert len(listed) == stated, words


@red(_NO_NEEDS)
@pytest.mark.parametrize("why", ["all-affirmed", "none-affirmable", "no-edges"])
def test_no_command_is_printed_when_no_edge_needs_an_affirmation(
    tmp_path: Path, capsys, monkeypatch, why: str
) -> None:
    """Without an affirmable edge, case sync says so and prints no command.

    Every strong edge of the case is affirmed, or the case holds only a broken
    edge and a Calls edge, or it holds no edge. Case sync states that no link
    needs an affirmation, and prints no command.

    :verifies: SEG-SREQ-397
    :test-id: SEG-TS-546
    """
    edges = {
        "all-affirmed": EDGES,
        "none-affirmable": [("Refines", "REQ-A", "SYS-GONE"), CALLS],
        "no-edges": [],
    }[why]
    world = _synced(capsys, tmp_path, monkeypatch, nodes=WITH_CALL, edges=edges)
    if why == "all-affirmed":
        support.affirm(world, capsys, *EDGES)

    out = support.sync(world, capsys)

    assert support.NONE_NEEDING.search(out), out
    assert support.command_lines(out) == []


# --- the order ----------------------------------------------------------------


@red(_NO_ORDER)
@pytest.mark.parametrize("some_need", [True, False], ids=["some-need", "none-needs"])
def test_the_counts_come_after_the_last_removal(
    tmp_path: Path, capsys, monkeypatch, some_need: bool
) -> None:
    """Every count stands after the last record that case sync names as removed.

    The case is synced. A test specification and its edge leave the stream. In
    one case the other strong edges are not affirmed, and in the other case they
    are. Case sync names the removed records. The counts of the nodes and of the
    edges, the statement about affirmations and the command, if there is one,
    all stand after the last such line.

    :verifies: SEG-SREQ-398
    :test-id: SEG-TS-547
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    if not some_need:
        support.affirm(world, capsys, REFINES, IMPLEMENTS)
    nodes = {name: kind for name, kind in NODES.items() if name != "TS-A"}
    support.write_stream(world, nodes=nodes, edges=[REFINES, IMPLEMENTS])

    out = support.sync(world, capsys)

    removals = [match for match in range(len(out)) if out.startswith("removed: ", match)]
    assert len(removals) == 2, out
    patterns = [support.ITEMS, support.LINKS]
    patterns.append(support.NEEDING if some_need else support.NONE_NEEDING)
    for pattern in patterns:
        found = pattern.search(out)
        assert found is not None, f"the output lacks a count:\n{out}"
        assert found.start() > removals[-1], out
    if some_need:
        (command,) = support.command_lines(out)
        assert out.index(command) > removals[-1], out


# --- the configuration --------------------------------------------------------


@red(_NO_CONFIG)
@pytest.mark.parametrize(
    "given",
    ["own-case.yaml", "./own-case.yaml", "{root}/own-case.yaml"],
    ids=["relative", "dot-slash", "absolute"],
)
def test_case_sync_names_the_given_configuration_file(
    tmp_path: Path, capsys, monkeypatch, given: str
) -> None:
    """Case sync names the configuration file as the operator gave it.

    The operator gives ``--config`` a relative path, a path that starts with
    ``./`` or an absolute path. A line of the output that is not the printed
    command holds that path.

    :verifies: SEG-SREQ-399
    :test-id: SEG-TS-548
    """
    world = support.build(tmp_path, monkeypatch)
    world.config.rename(tmp_path / "own-case.yaml")
    given = given.format(root=tmp_path)

    out = support.run(
        ["case", "sync", "--config", given, "--case", "case", "--current", "store"], capsys
    )

    assert any(given in line for line in support.prose(out)), out


@red(_NO_CONFIG)
def test_case_sync_names_a_configuration_file_that_it_found(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """Case sync names the configuration file that it read without ``--config``.

    The working directory holds ``affirmatrix.yaml``, and the operator gives no
    option. The output names ``affirmatrix.yaml``.

    :verifies: SEG-SREQ-399
    :test-id: SEG-TS-549
    """
    world = support.build(tmp_path, monkeypatch)
    support.configure_producer(world)

    out = support.run(["case", "sync"], capsys)

    assert any("affirmatrix.yaml" in line for line in support.prose(out)), out


@red(_NO_CONFIG)
@pytest.mark.parametrize(
    "option", [[], ["--config", "not-there.yaml"]], ids=["no-option", "missing-file"]
)
def test_case_sync_says_that_it_used_the_defaults(
    tmp_path: Path, capsys, monkeypatch, option: list[str]
) -> None:
    """Without a configuration file, case sync states that it used the defaults.

    The working directory holds no ``affirmatrix.yaml``. The operator gives no
    ``--config``, or one that names a file that does not exist. The output says
    that the defaults were used.

    :verifies: SEG-SREQ-399
    :test-id: SEG-TS-550
    """
    world = support.build(tmp_path, monkeypatch)
    world.config.unlink()

    out = support.run(["case", "sync", "--case", "case", "--current", "store", *option], capsys)

    assert any(re.search(r"\bdefaults?\b", line) for line in support.prose(out)), out


# --- a refused sync -----------------------------------------------------------


@pytest.mark.parametrize("why", ["no-stream", "bad-record"])
def test_a_refused_sync_states_no_count(tmp_path: Path, capsys, monkeypatch, why: str) -> None:
    """A case sync that is refused prints no count and no command.

    The case is synced. In one case the named current stream does not exist. In
    the other case the stream gets an edge that the schema of the case refuses.
    Case sync exits with status 2. Its output states no count of nodes or edges,
    nothing about affirmations and no command.

    :verifies: SEG-SREQ-395
    :verifies: SEG-SREQ-396
    :verifies: SEG-SREQ-397
    :test-id: SEG-TS-551
    """
    world = _synced(capsys, tmp_path, monkeypatch)
    if why == "no-stream":
        world = replace(world, root=tmp_path / "nowhere")
    else:
        path = world.case / "schema" / "edge-refines.schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        schema["not"] = {
            "properties": {"seg:to": {"const": "https://affirmatrix.dev/case/node/TS-A"}},
            "required": ["seg:to"],
        }
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        support.write_stream(world, edges=[*EDGES, ("Refines", "REQ-A", "TS-A")])

    status, out = support.attempt(needs.arguments(world, ("case", "sync")), capsys)

    assert status == 2, out
    assert not support.ITEMS.search(out) and not support.LINKS.search(out), out
    assert not support.NEEDING.search(out) and not support.NONE_NEEDING.search(out), out
    assert support.command_lines(out) == []
