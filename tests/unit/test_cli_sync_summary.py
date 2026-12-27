"""Unit tests of what ``case sync`` counts, names and prints."""

from __future__ import annotations

import argparse
import shlex
from pathlib import Path

import pytest

from affirmatrix.cli import _sync_summary
from affirmatrix.records import ContentAnchor, EdgeRecord, LinkState, NodeRecord


def _node(local_id: str, digest: bytes = b"a", path: str = "p", kind: str = "Requirement"):
    anchor = ContentAnchor(digest=digest * 32, repository="r", path=path, locator="file")
    return NodeRecord(local_id, kind, {"contentHash": anchor})


def _edge(from_id: str, state: LinkState = LinkState.PENDING, kind: str = "Refines"):
    edge_hash = None if state is LinkState.PENDING else b"e" * 32
    return EdgeRecord(from_id, "TOP", kind, state, edge_hash)


def _summary(**records) -> _sync_summary.Summary:
    empty = dict.fromkeys(
        (
            "recorded_nodes",
            "recorded_edges",
            "written_nodes",
            "written_edges",
            "removed_nodes",
            "removed_edges",
        ),
        (),
    )
    return _sync_summary.summarize(**{**empty, **records})


def test_the_nodes_are_counted_by_content_hash() -> None:
    held = [_node("same"), _node("moved"), _node("other"), _node("gone")]
    written = [_node("same"), _node("moved", path="q"), _node("other", b"b"), _node("fresh")]

    found = _summary(recorded_nodes=held, written_nodes=written, removed_nodes=[held[3]])

    assert (found.nodes_new, found.nodes_changed, found.nodes_removed) == (1, 1, 1)
    assert found.nodes_held == 4


def test_the_edges_are_counted_by_their_stored_state() -> None:
    held = [_edge("same"), _edge("other"), _edge("gone"), _edge("kept", kind="Calls")]
    written = [_edge("same"), _edge("other", LinkState.BROKEN), _edge("fresh")]

    found = _summary(recorded_edges=held, written_edges=written, removed_edges=[held[2]])

    assert (found.edges_new, found.edges_removed, found.edges_new_state) == (1, 1, 1)
    assert found.edges_held == 4


@pytest.mark.parametrize(
    ("state", "kind", "affirmable"),
    [
        (LinkState.PENDING, "Refines", 1),
        (LinkState.DIRECTLY_OUTDATED, "Verifies", 1),
        (LinkState.ACTIVE, "Refines", 0),
        (LinkState.BROKEN, "Refines", 0),
        (LinkState.PENDING, "Calls", 0),
    ],
    ids=["pending", "outdated", "active", "broken", "not-strong"],
)
def test_the_affirmable_edges_are_counted(state: LinkState, kind: str, affirmable: int) -> None:
    assert _summary(written_edges=[_edge("a", state, kind)]).affirmable == affirmable


def _args(**given) -> argparse.Namespace:
    return argparse.Namespace(**{"current": None, "input": [], "accept_build": [], **given})


@pytest.mark.parametrize(
    ("given", "options"),
    [
        ({}, []),
        ({"input": ["a=1", "b=x y"]}, ["--input", "a=1", "--input", "b=x y"]),
        ({"case": "my case", "current": "it's"}, ["--case", "my case", "--current", "it's"]),
        ({"case": "-c", "current": "-s"}, ["--case=-c", "--current=-s"]),
    ],
    ids=["none", "inputs", "quoted", "leading-hyphen"],
)
def test_the_command_repeats_the_given_options(given: dict, options: list[str]) -> None:
    words = shlex.split(_sync_summary.listing_command(_args(**given)))

    verb = ["edge", "show", "--needs-affirmation"]
    assert words[0] == "affirmatrix"
    assert [word for word in words[1:] if word not in verb] == options


def test_the_layers_that_exist_are_named(tmp_path: Path) -> None:
    project, local = tmp_path / "affirmatrix.yaml", tmp_path / "affirmatrix.local.yaml"
    assert _sync_summary.configuration(tmp_path) == ""
    project.touch()
    assert _sync_summary.configuration(tmp_path) == str(project)
    local.touch()
    assert _sync_summary.configuration(tmp_path) == f"{project} and {local}"


@pytest.mark.parametrize(
    ("affirmable", "last"),
    [
        (0, "  no link needs an affirmation"),
        (1, "  1 link needs an affirmation. To list them:"),
        (2, "  2 links need an affirmation. To list them:"),
    ],
    ids=["none", "one", "two"],
)
def test_the_statement_of_the_affirmable_edges(affirmable: int, last: str) -> None:
    written = [_edge(str(number)) for number in range(affirmable)]

    lines = _sync_summary.text_lines(_summary(written_edges=written), _args(), Path("case"))

    assert lines[3] == last
    assert len(lines) == (5 if affirmable else 4)
