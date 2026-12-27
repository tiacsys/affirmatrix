"""Verification suite for the line numbers beside each hash.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The tests work in
a workspace of the water-heater example (see ``heater_support``). Some of them move the
functions of ``src/heater.c`` and change the documentation build to fit.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

import affirmed_edges
import case_configuration

from . import heater_support as support

pytestmark = pytest.mark.build_records

SOURCE = "src/heater.c"
FUNCTION = "IMPL-heater_is_on"
LINES = ("seg:sourceFirstLine", "seg:sourceLastLine")


@pytest.fixture
def heater(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    """A workspace of the example in its first state, with the case synced."""
    return support.open_case(tmp_path, monkeypatch, capsys)


def _entries(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))["@graph"]


def _node(root: Path, local_id: str) -> dict[str, Any]:
    """The stored record of one node."""
    entries = [e for path in (root / "case" / "nodes").iterdir() for e in _entries(path)]
    (entry,) = [entry for entry in entries if entry["seg:localId"] == local_id]
    return entry


def _places(entry: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Each hash of a record or of one end of an affirmation, with its source location."""
    for name, value in entry.items():
        if name.endswith("Source"):
            yield entry[name.removesuffix("Source")], value


def _hash_from_git(root: Path, revision: str, place: dict[str, Any]) -> str:
    """The hash of the lines that a source location names, with git and no tool of ours."""
    path = place["seg:sourcePath"]
    text = support.git(root / place["seg:sourceRepo"], "show", f"{revision}:{path}")
    first, last = (place[name] for name in LINES)
    lines = f"{text}\n".splitlines(keepends=True)[first - 1 : last]
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def _commit_build(root: Path, change: Callable[[str], str]) -> str:
    """Commit the project, and let the build name this commit and have changed locations."""
    project = root / "water-heater"
    support.git(project, "add", "--all")
    support.git(project, "commit", "--quiet", "--message", "Move the code")
    commit = support.git(project, "rev-parse", "HEAD")
    (root / "generated" / "water-heater.sha").write_text(f"{commit}\n", encoding="utf-8")
    for path in (root / "generated" / "xml").iterdir():
        path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")
    return commit


def _move_down(root: Path) -> str:
    """Put two lines at the top of the source file, so that each function moves down."""
    source = root / "water-heater" / SOURCE
    source.write_text(
        "/* The heater. */\n\n" + source.read_text(encoding="utf-8"), encoding="utf-8"
    )

    def lower(text: str) -> str:
        return re.sub(
            rf'bodyfile="{SOURCE}" bodystart="(\d+)" bodyend="(\d+)"',
            lambda m: f'bodyfile="{SOURCE}" bodystart="{int(m[1]) + 2}" bodyend="{int(m[2]) + 2}"',
            text,
        )

    return _commit_build(root, lower)


def _sync(capsys) -> None:
    status, text = support.run(capsys, "case", "sync")
    assert status == 0, text


def test_git_alone_gives_each_hash_of_the_source_code(heater: Path, capsys) -> None:
    """The lines in a record give the recorded hash, with git and no other tool.

    The case holds two implementations and three tests, and an affirmation of each link
    from the code. Each hash of these records has a first and a last line. The
    test takes these lines from the file at the recorded revision, and their hash is the
    recorded one. The same holds for each hash of the code in the affirmations, at
    the revision that the affirmation names.

    :verifies: SEG-SREQ-127
    :verifies: SEG-SREQ-449
    :verifies: SEG-SREQ-451
    :test-id: SEG-TS-596
    """
    selection = ("--kind", "Implements", "--role", "software maintainer", "--reason", "Read.")
    status, text = support.run(capsys, "edge", "affirm", *selection)
    assert status == 0, text

    checked = 0
    for document in ("implementations", "test_specifications"):
        for entry in _entries(heater / "case" / "nodes" / f"{document}.jsonld"):
            revision = entry["seg:extractedFrom"]["water-heater"]
            for digest, place in _places(entry):
                assert _hash_from_git(heater, revision, place) == digest, place
                checked += 1
    assert checked == 10

    events = affirmed_edges.affirmations(heater / "case")
    assert len(events) == 3
    for event in events:
        places = list(_places(event["seg:fromContentAnchors"]))
        assert len(places) == 2
        for digest, place in places:
            assert (
                _hash_from_git(heater, event["seg:affirmedAt"]["seg:fromRevision"], place) == digest
            )


@pytest.mark.parametrize(
    ("first", "last"),
    [(0, 5), (-1, None), ("8", 16), (8.5, 16), (True, 16), (None, 16), (9, 8)],
    ids=["zero", "negative", "text", "fraction", "boolean", "last-alone", "wrong-order"],
)
def test_lines_that_are_no_range_are_refused(heater: Path, capsys, first: Any, last: Any) -> None:
    """A stored record whose lines are no range is refused.

    A person changes the lines of one hash in the case: to zero, a negative number, a
    text, a fraction, a truth value, a last line alone, or a last line before the first.
    :cmd:`graph check` then exits with status 2, and the output names the hash. The case
    as affirmatrix wrote it can be read.

    :verifies: SEG-SREQ-450
    :test-id: SEG-TS-597
    """
    assert support.run(capsys, "graph", "check")[0] == 0
    path = heater / "case" / "nodes" / "implementations.jsonld"
    document = json.loads(path.read_text(encoding="utf-8"))
    place = document["@graph"][0]["seg:bodyHashSource"]
    for name, line in zip(LINES, (first, last), strict=True):
        place.pop(name)
        if line is not None:
            place[name] = line
    path.write_text(json.dumps(document), encoding="utf-8")

    status, text = support.run(capsys, "node", "show", FUNCTION)

    assert status == 2
    assert "seg:bodyHashSource" in text


def test_a_requirement_gives_the_line_where_it_starts(heater: Path, capsys) -> None:
    """The record of a requirement names the first line of the requirement and no last line.

    The line in the record of WH-REQ-1 is the line of the file that holds its title. Then
    the configuration names the file with a source map, and the export counts the lines
    in another file. The case, made again, holds the requirement without a line. The
    same holds when the export gives no line for the need.

    :verifies: SEG-SREQ-452
    :test-id: SEG-TS-598
    """

    def place() -> dict[str, Any]:
        ((_, found),) = _places(_node(heater, "WH-REQ-1"))
        return found

    def options(changed: dict[str, Any]) -> None:
        def change(project: dict, local: dict) -> None:
            entry = project["records"][0]["reader-options"]
            entry.pop("source-folder", None)
            entry.pop("source-map", None)
            entry.update(changed)

        case_configuration.edit(heater / "case", change)
        for path in (heater / "case" / "nodes").iterdir():
            path.unlink()
        _sync(capsys)

    text = (heater / "water-heater" / "doc" / "requirements.rst").read_text(encoding="utf-8")
    line = place()["seg:sourceFirstLine"]
    assert "The heater is off above the limit" in text.splitlines()[line - 1]
    assert "seg:sourceLastLine" not in place()

    options({"source-map": {"requirements": "doc/requirements.rst"}})
    assert not set(LINES) & set(place())

    export = heater / "generated" / "needs.json"
    document = json.loads(export.read_text(encoding="utf-8"))
    for version in document["versions"].values():
        del version["needs"]["WH-REQ-1"]["lineno"]
    export.write_text(json.dumps(document), encoding="utf-8")
    options({"source-folder": "doc"})
    assert not set(LINES) & set(place())


def test_a_function_that_moves_in_its_file_keeps_its_record(heater: Path, capsys) -> None:
    """A function that only moves inside its file needs no change in the case.

    Every link from the code is affirmed. Then two new lines at the top of the file move
    both functions down, and a new documentation build gives the new lines. After
    :cmd:`case sync`, the links from the code are still active, and the records of the
    implementations are the same as before. So their lines still give the hash at the
    revision beside them.

    :verifies: SEG-SREQ-308
    :verifies: SEG-SREQ-453
    :test-id: SEG-TS-599
    """
    selection = ("--kind", "Implements", "--role", "software maintainer", "--reason", "Read.")
    assert support.run(capsys, "edge", "affirm", *selection)[0] == 0
    before = _node(heater, FUNCTION)

    commit = _move_down(heater)
    _sync(capsys)

    assert _node(heater, FUNCTION) == before
    assert before["seg:extractedFrom"]["water-heater"] != commit
    report = json.loads(support.run(capsys, "graph", "status", "--json")[1])
    states = {edge["state"] for edge in report["edges"] if edge["kind"] == "Implements"}
    assert states == {"active"}


def test_a_function_in_another_file_gets_a_new_revision(heater: Path, capsys) -> None:
    """When a file gets a new name, the record names the new file and a revision that holds it.

    The source file is renamed and its content stays. After :cmd:`case sync`, the hash of
    the body is the same, and the record names the new file and the new commit. The lines
    at that commit give the hash.

    :verifies: SEG-SREQ-306
    :test-id: SEG-TS-600
    """
    before = dict(
        (place["seg:sourcePath"], digest) for digest, place in _places(_node(heater, FUNCTION))
    )
    project = heater / "water-heater"
    support.git(project, "mv", SOURCE, "src/control.c")
    commit = _commit_build(heater, lambda text: text.replace(SOURCE, "src/control.c"))

    _sync(capsys)

    entry = _node(heater, FUNCTION)
    assert entry["seg:extractedFrom"] == {"water-heater": commit}
    places = {place["seg:sourcePath"]: (digest, place) for digest, place in _places(entry)}
    digest, place = places["src/control.c"]
    assert digest == before[SOURCE]
    assert _hash_from_git(heater, commit, place) == digest


def test_a_record_without_lines_gets_them_at_the_next_sync(heater: Path, capsys) -> None:
    """Case sync adds the lines to a record that has none, with the revision they fit.

    The lines are taken out of each record of the case, as an older affirmatrix wrote it.
    The functions have moved since. While the source file has a change that is not
    committed, :cmd:`case sync` leaves the record as it is. After that change is taken
    back, :cmd:`case sync` writes the current lines and the current commit. The lines give
    the hash at that commit.

    :verifies: SEG-SREQ-455
    :test-id: SEG-TS-601
    """
    path = heater / "case" / "nodes" / "implementations.jsonld"
    document = json.loads(path.read_text(encoding="utf-8"))
    for entry in document["@graph"]:
        for _, place in _places(entry):
            for name in LINES:
                del place[name]
    path.write_text(json.dumps(document), encoding="utf-8")
    old = _node(heater, FUNCTION)
    commit = _move_down(heater)
    source = heater / "water-heater" / SOURCE
    committed = source.read_text(encoding="utf-8")

    source.write_text(committed + "\n", encoding="utf-8")
    _sync(capsys)
    assert _node(heater, FUNCTION) == old

    source.write_text(committed, encoding="utf-8")
    _sync(capsys)
    entry = _node(heater, FUNCTION)
    assert entry["seg:extractedFrom"] == {"water-heater": commit}
    for digest, place in _places(entry):
        assert _hash_from_git(heater, commit, place) == digest


def test_node_show_reports_the_recorded_lines(heater: Path, capsys) -> None:
    """Node show names the file and the lines that the case records for each hash.

    For a function, the text names the source file with the first and the last line of the
    body, and the JSON form holds the same values. For a requirement, the text names the
    line where it starts, and the last line in the JSON form is null. After the
    functions have moved, :cmd:`node show` still gives the recorded lines.

    :verifies: SEG-SREQ-454
    :test-id: SEG-TS-602
    """

    def body() -> dict[str, Any]:
        hashes = json.loads(support.run(capsys, "node", "show", FUNCTION, "--json")[1])["hashes"]
        (one,) = [one for one in hashes if one["name"] == "bodyHash"]
        return one["recordedSource"]

    expected = {"repository": "water-heater", "path": SOURCE, "firstLine": 8, "lastLine": 16}
    assert body() == expected
    assert (
        f"water-heater, {SOURCE}, lines 8 to 16" in support.run(capsys, "node", "show", FUNCTION)[1]
    )

    text = support.run(capsys, "node", "show", "WH-REQ-1")[1]
    assert "water-heater, doc/requirements.rst, from line 14" in text
    shown = json.loads(support.run(capsys, "node", "show", "WH-REQ-1", "--json")[1])
    assert shown["hashes"][0]["recordedSource"]["lastLine"] is None

    _move_down(heater)
    assert body() == expected
