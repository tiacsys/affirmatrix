"""Verification suite for a refused write: the case stays as it was.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The
specifications of edge affirm run ``affirmatrix.cli.main`` over a git repository
that the test builds in ``tmp_path``. The specifications of the affirmation
store call the store and run no git. Each test compares the bytes of every file
of the case before and after the refused request.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from affirmatrix import case
from affirmatrix.records import ContentAnchor, EdgeRecord, LinkState, NodeRecord, ReviewEvent

from . import extraction_support as base
from . import given_revision_support as given
from . import repository_reads_support as reads

_STRICT = pytest.mark.xfail(
    strict=True,
    reason="SEG-SREQ-364: nodes and edges are written before the review event is refused",
)
_STRICT_STORE = pytest.mark.xfail(
    strict=True,
    reason="SEG-SREQ-378: the store takes no review events together with nodes and edges",
)


# --- edge affirm -----------------------------------------------------------------


@_STRICT
@base.requires_git
@pytest.mark.parametrize("held", ("empty", "affirmed"))
@pytest.mark.parametrize("value", ("HEAD", "0123456", "C" * 40))
def test_edge_affirm_refused_for_its_revision_writes_nothing(
    value: str,
    held: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """edge affirm writes nothing when it refuses the revision given.

    A case is empty, or it holds one affirmed edge, from REQ-B to REQ-A. The
    revision given is ``HEAD``, digits that are the start of no commit, or 40
    uppercase letters. Running edge affirm for the edge from REQ-C to REQ-A
    exits with status 2. Every file of the case has the same bytes after the
    command as before it, and no file is added.

    :verifies: SEG-SREQ-364
    :test-id: SEG-TS-452
    """
    reads.isolate(monkeypatch, tmp_path)
    fixture = base.build(tmp_path / "world")
    assert given.commits_that_start_with(fixture.repository, value) == []
    if held == "affirmed":
        assert given.affirm(fixture, capsys, "REQ-B")[0] == 0
    before = base.tree(fixture.case)
    status, text = given.affirm(fixture, capsys, "REQ-C", "--revision", value)
    assert status == 2, text
    assert base.tree(fixture.case) == before


@_STRICT
@base.requires_git
def test_edge_affirm_refused_by_the_store_writes_nothing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """edge affirm writes nothing when the store refuses the review event.

    A case holds one affirmed edge, from REQ-B to REQ-A. Its one review event
    then gets the number of the next event, as a wrong merge can leave it. So
    the store refuses the next review event, although the revision is good.
    Running edge affirm for the edge from REQ-C to REQ-A, with no revision given,
    exits with status 2. Every file of the case has the same bytes after the
    command as before it, and no file is added.

    :verifies: SEG-SREQ-364
    :test-id: SEG-TS-453
    """
    reads.isolate(monkeypatch, tmp_path)
    fixture = base.build(tmp_path / "world")
    assert given.affirm(fixture, capsys, "REQ-B")[0] == 0
    document = fixture.case / "events" / "review_events.jsonld"
    text = document.read_text(encoding="utf-8")
    identifier = json.loads(text)["@graph"][0]["id"]
    assert identifier.endswith("1")
    document.write_text(text.replace(identifier, identifier[:-1] + "2"), encoding="utf-8")
    before = base.tree(fixture.case)
    status, text = given.affirm(fixture, capsys, "REQ-C")
    assert status == 2, text
    assert base.tree(fixture.case) == before


# --- the affirmation store -------------------------------------------------------

GOOD = "1" * 40
BAD = "rev1"


def _anchor(local_id: str) -> ContentAnchor:
    return ContentAnchor(
        digest=hashlib.sha256(local_id.encode("utf-8")).digest(),
        repository="content",
        path=f"{local_id}.txt",
        locator="file",
    )


def _node(local_id: str, revision: str = GOOD) -> NodeRecord:
    node = NodeRecord(
        local_id=local_id, kind="Requirement", content_anchors={"contentHash": _anchor(local_id)}
    )
    return base.with_extracted_from(node, {"content": revision})


def _edge(source: str, kind: str = "Refines") -> EdgeRecord:
    return EdgeRecord(from_id=source, to_id="REQ-A", kind=kind, state=LinkState.PENDING)


def _event(source: str, revision: str = GOOD) -> ReviewEvent:
    return ReviewEvent(
        from_id=source,
        to_id="REQ-A",
        kind="Refines",
        from_content_anchors={"contentHash": _anchor(source)},
        to_content_anchors={"contentHash": _anchor("REQ-A")},
        from_source_revision=revision,
        to_source_revision=revision,
        role="Reviewer",
        reason="checked",
    )


def _held_case(tmp_path: Path) -> case.AffirmationStore:
    """A case that holds two nodes, one edge and one review event."""
    store = case.AffirmationStore(root=tmp_path / "case")
    store.initialize()
    store.write_records([_node("REQ-A"), _node("REQ-B")], [_edge("REQ-B")])
    store.append_review_events([_event("REQ-B")])
    return store


#: One write of each kind. The last record of each is one that the store refuses.
_WRITES: dict[str, Callable[[case.AffirmationStore], None]] = {
    "nodes": lambda store: store.write_nodes([_node("REQ-C"), _node("REQ-D", BAD)]),
    "edges": lambda store: store.write_edges([_edge("REQ-C"), _edge("REQ-D", "Confirms")]),
    "nodes and edges": lambda store: store.write_records(
        [_node("REQ-C")], [_edge("REQ-C"), _edge("REQ-D", "Confirms")]
    ),
    "events": lambda store: store.append_review_events([_event("REQ-C"), _event("REQ-C", BAD)]),
}


@pytest.mark.parametrize("write", _WRITES)
def test_a_store_write_with_one_refused_record_changes_nothing(write: str, tmp_path: Path) -> None:
    """A write whose last record is refused leaves every persisted record as it was.

    A case holds two node records, one edge record and one review event. One
    write names several records, and the store refuses only the last. The write
    is, by variant, of node records, of edge records, of node and edge records
    together, and of review events. The store raises its error. Every file of
    the case has the same bytes after the request as before it.

    :verifies: SEG-SREQ-378
    :test-id: SEG-TS-454
    """
    store = _held_case(tmp_path)
    before = base.tree(store.root)
    with pytest.raises(case.AffirmationStoreError):
        _WRITES[write](store)
    assert base.tree(store.root) == before


@_STRICT_STORE
def test_a_refused_review_event_keeps_its_nodes_and_edges_out(tmp_path: Path) -> None:
    """Nodes, edges and review events of one write are persisted together or not at all.

    A case holds two node records, one edge record and one review event. One
    write names a node record, an edge record and two review events, and the
    store refuses only the last review event. The store raises its error. Every
    file of the case has the same bytes after the request as before it. The same
    write without the refused review event then persists the node record, the
    edge record and the review event.

    :verifies: SEG-SREQ-378
    :test-id: SEG-TS-455
    """
    store = _held_case(tmp_path)
    before = base.tree(store.root)
    with pytest.raises(case.AffirmationStoreError):
        given.write_together(
            store, [_node("REQ-C")], [_edge("REQ-C")], [_event("REQ-C"), _event("REQ-C", BAD)]
        )
    assert base.tree(store.root) == before
    given.write_together(store, [_node("REQ-C")], [_edge("REQ-C")], [_event("REQ-C")])
    assert {node.local_id for node in store.nodes()} == {"REQ-A", "REQ-B", "REQ-C"}
    assert {edge.from_id for edge in store.edges()} == {"REQ-B", "REQ-C"}
    assert [event.from_id for event in store.review_events()] == ["REQ-B", "REQ-C"]
