"""Shared helpers of the specifications of the content of never-affirmed edges.

Not a specification. The worlds are those of ``edge_diff_support`` and
``needs_affirmation_support``. This module is the one place that reads what the
requirements leave open in the text rendering:

* the content of one end follows a line ``<end>: <identifier>, never affirmed
  on this link`` (or "not affirmed"), where ``<end>`` is ``from`` or ``to``;
* an endpoint that the current stream does not hold reads "not in the current
  sources", and a hash without content reads "none supplied";
* a reference to content that was already shown says "same content as above"
  (or "as above"), on that line or below it;
* each content line is printed as it is, after blanks;
* where an end has several content hashes, a line with the hash name comes
  before each content.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from . import edge_diff_support as diff
from . import extraction_support as base
from . import needs_affirmation_support as listing
from . import repository_reads_support as reads

KEY = "currentContent"

_HEADER = re.compile(
    r"^\s*(?P<end>from|to):\s+(?P<id>[^\s,]+?),?\s.*?(?:(?:never|not) (?:been )?affirmed|\babove\b)"
)
_REFERENCE = re.compile(r"\bsame content\b|\bas above\b", re.IGNORECASE)


_ABSENT = re.compile(r"\bnot in the current (?:sources|stream)\b", re.IGNORECASE)
_NONE_SUPPLIED = re.compile(r"\bnone (?:is )?supplied\b|\bno content (?:is )?supplied\b", re.I)


def says_not_in_the_sources(lines: list[str]) -> bool:
    return any(_ABSENT.search(line) for line in lines)


def says_none_supplied(lines: list[str]) -> bool:
    return any(_NONE_SUPPLIED.search(line) for line in lines)


class StreamWithoutContent:
    """The records of a stream, from a source that reads no content."""

    def __init__(self, stream: Any) -> None:
        self._stream = stream

    def nodes(self) -> Iterator[Any]:
        return self._stream.nodes()

    def edges(self) -> Iterator[Any]:
        return self._stream.edges()


class StreamWithoutSomeContent(StreamWithoutContent):
    """The records of a stream that supplies no content for one hash name."""

    def __init__(self, stream: Any, missing: str) -> None:
        super().__init__(stream)
        self._missing = missing

    def content(self, local_id: str, hash_name: str) -> bytes | None:
        if hash_name == self._missing:
            return None
        return self._stream.content(local_id, hash_name)


@dataclass
class Section:
    """What the text says about one end of one edge."""

    edge: tuple[str, str, str]
    end: str
    local_id: str
    header: str
    body: list[str] = field(default_factory=list)

    @property
    def refers(self) -> bool:
        return any(_REFERENCE.search(line) for line in [self.header, *self.body])


def sections(text: str) -> list[Section]:
    """The content sections of the text, in order."""
    found: list[Section] = []
    edge = None
    open_section = None
    for line in text.splitlines():
        header = _HEADER.match(line)
        named = listing.edge_of(line)
        if header:
            assert edge is not None, f"a content line comes before the first edge: {line}"
            open_section = Section(edge, header["end"], header["id"], line)
            found.append(open_section)
        elif named is not None:
            edge, open_section = named, None
        elif not line.startswith("    "):
            open_section = None
        elif open_section is not None:
            open_section.body.append(line)
    return found


def shows(lines: list[str], content: str) -> bool:
    """Whether the lines hold every line of ``content`` as it is, all with one indent."""
    indents = set()
    for wanted in content.splitlines():
        found = [
            line[: len(line) - len(wanted)]
            for line in lines
            if line.endswith(wanted) and not line[: len(line) - len(wanted)].strip()
        ]
        if not found:
            return False
        indents.add(found[0])
    return len(indents) == 1


def times(text: str, content_line: str) -> int:
    """How many lines of the text are ``content_line``, after blanks."""
    return sum(line.strip() == content_line.strip() for line in text.splitlines())


def verbose(world: diff.World, capsys, *extra: str) -> str:
    """The verbose output. The exit status is the one of the run without ``--verbose``."""
    plain, _ = listing.show(world, capsys, *extra)
    status, text = listing.show(world, capsys, *extra, "-v")
    assert status == plain == 0, text
    return text


def rows(world: diff.World, capsys, *extra: str) -> dict[tuple[str, str, str], dict]:
    """The rows of the verbose machine-readable report by edge."""
    found = json.loads(verbose(world, capsys, *extra, "--json"))["edges"]
    return {(row["kind"], row["from"], row["to"]): row for row in found}


def items(row: dict, end: str) -> dict[str, tuple[str, str]]:
    """``currentContent.<end>`` of a row: content and encoding by hash name."""
    assert KEY in row, f"the row has no {KEY}: {sorted(row)}"
    entry = row[KEY][end]
    assert all(set(item) == {"name", "content", "encoding"} for item in entry), entry
    found = {item["name"]: (item["content"], item["encoding"]) for item in entry}
    assert len(found) == len(entry)
    return found


def sync(world: diff.World, capsys) -> None:
    status, text = reads.attempt(
        listing.arguments(world, ("case", "sync")),
        capsys,
    )
    assert status == 0, text


def node_show(world: diff.World, capsys, local_id: str) -> dict[str, tuple[str, str]]:
    """What ``node show --json`` gives for a node: content and encoding by hash name."""
    _, text = reads.attempt(
        [*listing.arguments(world, ("node", "show")), local_id, "--json"], capsys
    )
    return {
        entry["name"]: (entry["content"], entry["encoding"]) for entry in json.loads(text)["hashes"]
    }


# --- an affirmed edge that left the sources and came back ---------------------

_DESIGN = "edges/design.toml"
_WITHOUT_IMPLEMENTS = '[edges]\nRefines = [["REQ-A", "SYS-1"]]\n'


def came_back(world: diff.World, capsys, *, synced_again: bool) -> dict:
    """Affirm the edge from pkg.fn to REQ-A, take it away with a sync, and bring it back.

    The world is the one of ``edge_diff_support.build``. With ``synced_again``,
    a further sync follows the return. Give the block of the case history that
    the row of the edge had while it was affirmed.
    """
    diff.affirm(world, capsys)
    recorded = rows(world, capsys)[diff.IMPLEMENTS]["recordedInCaseHistory"]
    design = (world.root / _DESIGN).read_text(encoding="utf-8")
    base.write(world.root, _DESIGN, _WITHOUT_IMPLEMENTS)
    sync(world, capsys)
    assert diff.IMPLEMENTS not in rows(world, capsys)
    base.write(world.root, _DESIGN, design)
    if synced_again:
        sync(world, capsys)
    return recorded
