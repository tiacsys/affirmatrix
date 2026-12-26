"""The content of the ends of an edge that is not affirmed, at its edges.

The specifications cover what the report shows for a would-be store. These
tests cover an endpoint that the current stream does not hold, a content that
is not supplied or is empty, the layout of the fields of a JSON object, and the
number of reads.
"""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest

from affirmatrix import graph
from affirmatrix.cli import _content
from affirmatrix.records import (
    ContentAnchor,
    ContentSource,
    EdgeRecord,
    LinkState,
    NodeRecord,
)
from affirmatrix.sources import SourceError


def _node(local_id: str) -> NodeRecord:
    anchor = ContentAnchor(digest=b"0" * 32, repository="r", path="p", locator="file")
    return NodeRecord(
        local_id=local_id, kind="Requirement", content_anchors={"contentHash": anchor}
    )


class Stream:
    """A record source of two requirements whose contents a test chooses."""

    def __init__(self, contents: dict[str, bytes | None | Exception]) -> None:
        self.contents = contents
        self.reads: list[str] = []

    def nodes(self) -> Iterator[NodeRecord]:
        return (_node(name) for name in self.contents)

    def edges(self) -> Iterator[EdgeRecord]:
        yield EdgeRecord(from_id="A", to_id="B", kind="Refines", state=LinkState.PENDING)

    def content(self, local_id: str, hash_name: str) -> bytes | None:
        self.reads.append(local_id)
        answer = self.contents[local_id]
        if isinstance(answer, Exception):
            raise answer
        return answer


def _current(
    contents: dict[str, bytes | None | Exception],
) -> tuple[_content.CurrentContent, Stream]:
    stream = Stream(contents)
    assert isinstance(stream, ContentSource)
    return _content.CurrentContent(graph.build(stream), stream), stream


def _lines(data: bytes | None) -> list[str]:
    current, _ = _current({"A": data, "B": b""})
    return _content.text_lines("from", "A", current.entry("A"), set())[1:]


def test_an_endpoint_that_the_stream_does_not_hold_has_an_empty_list() -> None:
    current, _ = _current({"A": b"a", "B": b"b"})
    shown: set = set()

    entry = current.entry("GONE")

    assert entry == []
    for _ in range(2):
        lines = _content.text_lines("to", "GONE", entry, shown)
        assert lines == [
            "  to: GONE, not affirmed on this link",
            "    not in the current sources",
        ]


def test_a_content_that_is_not_supplied_is_said_to_be_so() -> None:
    current, _ = _current({"A": None, "B": b""})

    entry = current.entry("A")

    assert entry == [{"name": "contentHash", "content": None, "encoding": None}]
    assert _content.text_lines("from", "A", entry, set())[1:] == ["    none supplied"]


@pytest.mark.parametrize("failure", [SourceError("the file is gone"), OSError("the file is gone")])
def test_a_content_that_the_source_cannot_read_gives_the_reason(failure: Exception) -> None:
    current, _ = _current({"A": failure, "B": b""})

    entry = current.entry("A")

    assert entry == [
        {"name": "contentHash", "content": None, "encoding": None, "error": "the file is gone"}
    ]
    assert _content.text_lines("from", "A", entry, set())[1:] == [
        "    not available: the file is gone"
    ]


def test_an_empty_content_is_said_to_be_empty() -> None:
    assert _lines(b"") == ["    empty (0 bytes)"]


def test_bytes_that_are_not_utf_8_have_the_note_of_node_show() -> None:
    assert _lines(b"a \xff\n") == [f"    {_content.NOT_UTF_8}:", "    a �"]


def test_a_json_object_shows_the_title_then_the_text_then_the_other_fields() -> None:
    need = {
        "content": 'It shall "start".\n\nIt shall stop.',
        "refines": ["SYS-1", "SYS-2"],
        "title": "Start",
        "extra": {"deep": [1]},
        "count": 3,
    }

    assert _lines(json.dumps(need, sort_keys=True).encode()) == [
        "    title: Start",
        "    content:",
        '      It shall "start".',
        "      ",
        "      It shall stop.",
        "    count: 3",
        '    extra: {"deep": [1]}',
        "    refines: SYS-1, SYS-2",
    ]


@pytest.mark.parametrize(
    "data",
    [b'["a"]', b"{}", b'"text"', b"{not json}", b"[" * 100_000],
    ids=["list", "empty object", "string", "not json", "too deep to parse"],
)
def test_any_other_content_is_shown_line_by_line(data: bytes) -> None:
    assert _lines(data) == [f"    {data.decode()}"]


def test_the_content_of_a_node_is_read_once() -> None:
    current, stream = _current({"A": b"a", "B": b"b"})

    for name in ("A", "B", "A", "B"):
        current.entry(name)

    assert stream.reads == ["A", "B"]
