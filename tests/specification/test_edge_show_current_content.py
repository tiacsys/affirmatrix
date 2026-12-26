"""Verification suite for the content of edges that were never affirmed.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Each
test builds a would-be store over a git repository in ``tmp_path``. Most tests
use the world of ``edge_diff_support``: the implementation ``pkg.fn``, with an
interface file and a body file, implements the requirement ``REQ-A``, and
``REQ-A`` refines ``SYS-1``. No edge is affirmed unless the specification says
so.

A command with the verbose rendering must exit with the status of the same
command without it. Every test of the verbose rendering checks this.
"""

from __future__ import annotations

import json

import pytest

from affirmatrix.sources.store import StoreLoader

from . import current_content_support as content
from . import edge_diff_support as diff
from . import extraction_support as base
from . import needs_affirmation_support as listing

pytestmark = base.requires_git


_STRICT_PENDING = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-392: a pending edge with an old affirmation shows no content"
)

_SYNCED_AGAIN = pytest.mark.parametrize(
    "synced_again", [False, True], ids=["no further sync", "synced again"]
)

_OPTION = pytest.mark.parametrize(
    "option", [[], [listing.OPTION]], ids=["all edges", "needs affirmation"]
)

_ENDS = {"from": "pkg.fn", "to": "REQ-A"}
_HASHES = {
    "from": {"apiHash": diff.API, "bodyHash": diff.BODY},
    "to": {"contentHash": diff.REQUIREMENT},
}


def _first_text(path: str) -> str:
    return diff.text_of(diff.lines_of(path))


@_OPTION
def test_the_report_holds_the_current_content_of_both_ends(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The JSON report of a never-affirmed edge holds the current content of both ends.

    The case is synced and no edge is affirmed. The verbose JSON report, with
    and without --needs-affirmation, has for the edge from pkg.fn to REQ-A an
    entry ``currentContent.<end>`` for each endpoint. Each entry has one item
    for each named content hash, with ``name``, ``content`` and ``encoding``,
    equal to what node show gives for that node. The row has no
    ``beforeContent``.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-507
    """
    world = diff.build(tmp_path, monkeypatch)
    content.sync(world, capsys)

    row = content.rows(world, capsys, *option)[diff.IMPLEMENTS]

    for end, local_id in _ENDS.items():
        found = content.items(row, end)
        assert found == content.node_show(world, capsys, local_id)
        assert found == {name: (_first_text(path), "utf-8") for name, path in _HASHES[end].items()}
    assert "beforeContent" not in row


def test_content_that_is_not_utf_8_is_given_as_node_show_gives_it(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Content that is not UTF-8 is in the report in its base64 form.

    The body file of the implementation holds bytes that are not UTF-8. The
    case is synced and no edge is affirmed. The item of the body hash has the
    content and the encoding that node show gives, and the verbose text has no
    traceback.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-508
    """
    world = diff.build(tmp_path, monkeypatch, data={diff.BODY: b"first \xff\xfe\nsecond\n"})
    content.sync(world, capsys)

    found = content.items(content.rows(world, capsys)[diff.IMPLEMENTS], "from")
    text = content.verbose(world, capsys)

    assert found == content.node_show(world, capsys, "pkg.fn")
    assert found["bodyHash"][1] == "base64"
    assert "Traceback" not in text


@_OPTION
def test_the_text_shows_every_hash_of_both_ends(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text of a never-affirmed edge shows the content of every hash of both ends.

    No edge is affirmed. The verbose text, with and without
    --needs-affirmation, has for the edge from pkg.fn to REQ-A one section for
    each end, which names the endpoint. The section of the implementation shows
    the interface content after a line with the name apiHash and the body
    content after a line with the name bodyHash. The section of the requirement
    shows its content.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-509
    """
    world = diff.build(tmp_path, monkeypatch)

    text = content.verbose(world, capsys, "--from", "pkg.fn", *option)

    found = {section.end: section for section in content.sections(text)}
    assert {end: section.local_id for end, section in found.items()} == _ENDS
    body = found["from"].body
    names = {name: [n for n, line in enumerate(body) if name in line] for name in _HASHES["from"]}
    assert all(len(numbers) == 1 for numbers in names.values()), body
    for name, path in _HASHES["from"].items():
        start = names[name][0] + 1
        end = min([numbers[0] for numbers in names.values() if numbers[0] >= start] or [len(body)])
        assert content.shows(body[start:end], _first_text(path)), name
    assert content.shows(found["to"].body, _first_text(diff.REQUIREMENT))


def test_a_json_object_is_laid_out_without_escapes(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The content of a requirement, a JSON object, is readable in the text.

    The content of REQ-A is one line of canonical JSON with a title and a text
    that holds quotes and two lines. The verbose text shows the title and both
    lines of the text as they read, without the escapes of JSON. The JSON report
    holds the exact content.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-510
    """
    need = {
        "content": 'The system shall "start".\nIt shall report — in time.',
        "refines": ["SYS-1"],
        "title": 'The "start" requirement',
    }
    raw = json.dumps(need, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    world = diff.build(tmp_path, monkeypatch, data={diff.REQUIREMENT: raw.encode()})

    text = content.verbose(world, capsys)
    row = content.rows(world, capsys)[diff.IMPLEMENTS]

    for readable in [need["title"], *need["content"].splitlines()]:
        assert any(readable in line for line in text.splitlines()), readable
    assert '\\"' not in text and "\\n" not in text
    assert content.items(row, "to") == {"contentHash": (raw, "utf-8")}


def test_other_content_appears_as_it_is(tmp_path, capsys, monkeypatch: pytest.MonkeyPatch) -> None:
    """Content that is not a JSON object is shown as it is.

    The interface file holds indented code with a backslash and braces. The
    body file holds a JSON list, which is no JSON object. The verbose text shows
    every line of both, with its own indentation and its escapes.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-511
    """
    code = "def f(x):\n    if x:\n        return '{x}\\n'\n"
    listed = '["one\\ntwo", "\\"three\\""]\n'
    world = diff.build(
        tmp_path, monkeypatch, data={diff.API: code.encode(), diff.BODY: listed.encode()}
    )

    text = content.verbose(world, capsys, "--from", "pkg.fn")

    found = [one for one in content.sections(text) if one.end == "from"]
    assert len(found) == 1, text
    section = found[0]
    assert content.shows(section.body, code)
    assert content.shows(section.body, listed)


def test_the_content_is_the_present_one(tmp_path, capsys, monkeypatch: pytest.MonkeyPatch) -> None:
    """The content is that of the current stream, not that of the last sync.

    The case is synced. Then the file of REQ-A changes, and no sync follows.
    The verbose text and the JSON report show the changed content.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-512
    """
    world = diff.build(tmp_path, monkeypatch)
    content.sync(world, capsys)
    world.change(diff.REQUIREMENT)

    text = content.verbose(world, capsys)
    row = content.rows(world, capsys)[diff.IMPLEMENTS]

    changed = diff.changed_text(diff.REQUIREMENT)
    assert content.items(row, "to") == {"contentHash": (changed, "utf-8")}
    assert content.times(text, diff.new_line(diff.REQUIREMENT)) == 1
    assert content.times(text, diff.old_line(diff.REQUIREMENT)) == 0


def test_every_pending_or_unaffirmed_edge_has_its_content(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every edge that is pending or has no last affirmation has current content.

    The case holds edges in every state, among them evidence edges, and some
    edges are affirmed. In the verbose JSON report, every edge that is pending
    or has no last affirmation has an entry ``currentContent`` with both ends,
    and no other edge has one. The list of an end that the current stream does not hold, the
    target of the broken edge, is empty.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-513
    """
    world = listing.state_world(tmp_path, monkeypatch, capsys)

    found = content.rows(world, capsys)

    broken = ("Refines", "DANG", "SYS-GONE")
    due = {
        edge
        for edge, row in found.items()
        if row["state"] == "pending" or "recordedInCaseHistory" not in row
    }
    assert set(listing.EVIDENCE) <= due
    assert {edge for edge, row in found.items() if content.KEY in row} == due
    assert broken in due
    for edge in due:
        assert content.items(found[edge], "from"), edge
        assert bool(content.items(found[edge], "to")) == (edge != broken), edge


def test_without_the_verbose_rendering_there_is_no_content(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without --verbose, edge show gives no content of a never-affirmed edge.

    No edge is affirmed. Edge show without the verbose rendering, with and
    without --needs-affirmation, has no line of a content file, and its JSON
    report has no ``currentContent``.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-514
    """
    world = diff.build(tmp_path, monkeypatch)

    for option in ([], [listing.OPTION]):
        status, text = listing.show(world, capsys, *option)
        assert status == 0
        assert content.sections(text) == []
        assert "line 30" not in text
        status, report = listing.show(world, capsys, *option, "--json")
        assert status == 0
        assert content.KEY not in report and "line 30" not in report


def test_an_affirmed_edge_has_no_current_content(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An affirmed edge has no current content.

    The edge from pkg.fn to REQ-A is affirmed. The verbose JSON report of that
    edge has no ``currentContent``, and the verbose text has no section of a
    never-affirmed end.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-515
    """
    world = diff.affirmed(tmp_path, monkeypatch, capsys)

    row = content.rows(world, capsys, "--from", "pkg.fn")[diff.IMPLEMENTS]
    text = content.verbose(world, capsys, "--from", "pkg.fn")

    assert content.KEY not in row
    assert content.sections(text) == []


def test_a_never_affirmed_edge_has_no_before_content(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A never-affirmed edge has no ``beforeContent``.

    The case is synced and no edge is affirmed. No row of the verbose JSON
    report has a ``beforeContent``.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-516
    """
    world = diff.build(tmp_path, monkeypatch)
    content.sync(world, capsys)

    found = content.rows(world, capsys)

    assert set(found) == {diff.IMPLEMENTS, diff.REFINES}
    assert not any("beforeContent" in row for row in found.values())


# --- the same content once (SEG-SREQ-393) -------------------------------------


@_OPTION
def test_an_endpoint_of_two_edges_shows_its_content_once(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An endpoint that is the source of one edge and the target of another is shown once.

    REQ-A is the source of one never-affirmed edge and the target of another.
    The verbose text, with and without --needs-affirmation, shows the content
    of REQ-A once. The other edge has a line that names REQ-A and refers to the
    content above, and it holds no line of the content.

    :verifies: SEG-SREQ-393
    :test-id: SEG-TS-517
    """
    world = diff.build(tmp_path, monkeypatch)

    text = content.verbose(world, capsys, *option)

    found = [one for one in content.sections(text) if one.local_id == "REQ-A"]
    assert len(found) == 2, text
    first, second = found
    assert {first.edge, second.edge} == {diff.IMPLEMENTS, diff.REFINES}
    assert {first.end, second.end} == {"from", "to"}
    assert not first.refers and content.shows(first.body, _first_text(diff.REQUIREMENT))
    assert second.refers
    for line in diff.lines_of(diff.REQUIREMENT):
        assert content.times(text, line) == 1


@_OPTION
def test_every_further_edge_of_an_endpoint_refers_to_its_content(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each further edge of an endpoint has a line that refers to its content.

    Three never-affirmed edges name the requirement A: two implementations name
    it as their target, and it refines SYS. The verbose text, with and without
    --needs-affirmation, shows the content of A once, and two sections of A
    refer to it.

    :verifies: SEG-SREQ-393
    :test-id: SEG-TS-518
    """
    nodes = {
        "A": "Requirement",
        "SYS": "Requirement",
        "pkg.one": "Implementation",
        "pkg.two": "Implementation",
    }
    edges = [
        ("Refines", "A", "SYS"),
        ("Implements", "pkg.one", "A"),
        ("Implements", "pkg.two", "A"),
    ]
    world = listing.build(tmp_path, monkeypatch, nodes=nodes, edges=edges)

    text = content.verbose(world, capsys, *option)

    of_a = [one for one in content.sections(text) if one.local_id == "A"]
    assert [one.refers for one in of_a] == [False, True, True], text
    for line in diff.lines_of(listing.requirement("A")):
        assert content.times(text, line) == 1


def test_two_endpoints_with_equal_content_are_both_shown(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two different endpoints with equal content are both shown.

    The requirements A and B have the same content, and each refines SYS. The
    verbose text shows the content in the section of A and in the section of B,
    and neither refers to the other.

    :verifies: SEG-SREQ-393
    :test-id: SEG-TS-519
    """
    nodes = dict.fromkeys(["A", "B", "SYS"], "Requirement")
    one, two = listing.requirement("A"), listing.requirement("B")
    same = _first_text(one)
    world = listing.build(
        tmp_path,
        monkeypatch,
        nodes=nodes,
        edges=[("Refines", "A", "SYS"), ("Refines", "B", "SYS")],
        texts={one: same, two: same},
    )

    text = content.verbose(world, capsys)

    found = {one.local_id: one for one in content.sections(text) if one.end == "from"}
    assert set(found) == {"A", "B"}
    for section in found.values():
        assert not section.refers and content.shows(section.body, same)


def test_the_machine_readable_report_repeats_the_content(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In JSON, each edge holds the content of its ends, also of a shared one.

    REQ-A is the source of one never-affirmed edge and the target of another.
    The verbose JSON report holds the whole content of REQ-A in both rows.

    :verifies: SEG-SREQ-393
    :test-id: SEG-TS-520
    """
    world = diff.build(tmp_path, monkeypatch)

    found = content.rows(world, capsys)

    whole = {"contentHash": (_first_text(diff.REQUIREMENT), "utf-8")}
    assert content.items(found[diff.IMPLEMENTS], "to") == whole
    assert content.items(found[diff.REFINES], "from") == whole


# --- content that is missing (SEG-SREQ-394) -----------------------------------


@pytest.mark.parametrize("absent", ["from", "to"])
def test_an_end_that_the_current_stream_does_not_hold_is_said_to_be_absent(
    absent: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An endpoint that the current stream does not hold is stated in place of its content.

    A never-affirmed edge names the requirement A and a requirement that the
    stream does not hold, as its source or as its target. The verbose text says
    in the section of the absent end that it is not in the current sources, and
    shows the content of A. The verbose JSON report has an empty list for the
    absent end and the content of A for the other.

    :verifies: SEG-SREQ-394
    :test-id: SEG-TS-521
    """
    edge = ("Refines", "GONE", "A") if absent == "from" else ("Refines", "A", "GONE")
    present = "to" if absent == "from" else "from"
    world = listing.build(tmp_path, monkeypatch, nodes={"A": "Requirement"}, edges=[edge])
    text_of_a = _first_text(listing.requirement("A"))

    text = content.verbose(world, capsys)
    row = content.rows(world, capsys)[edge]

    found = {section.end: section for section in content.sections(text)}
    assert set(found) == {"from", "to"}
    assert found[absent].local_id == "GONE"
    assert content.says_not_in_the_sources(found[absent].body)
    assert not content.says_not_in_the_sources(found[present].body)
    assert content.shows(found[present].body, text_of_a)
    assert content.items(row, absent) == {}
    assert content.items(row, present) == {"contentHash": (text_of_a, "utf-8")}


def test_a_source_that_supplies_no_content_is_said_to_supply_none(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A hash for which the source supplies no content is stated in place of the content.

    The current stream is a record source that reads no content. The verbose
    text says in the section of each end that none is supplied, and shows no
    line of a file. The verbose JSON report has for each hash an item with
    ``content`` and ``encoding`` null.

    :verifies: SEG-SREQ-394
    :test-id: SEG-TS-522
    """
    world = diff.build(tmp_path, monkeypatch)
    base.supply(monkeypatch, content.StreamWithoutContent(StoreLoader(root=world.root)))

    text = content.verbose(world, capsys, "--from", "pkg.fn")
    row = content.rows(world, capsys, "--from", "pkg.fn")[diff.IMPLEMENTS]

    found = {section.end: section for section in content.sections(text)}
    assert set(found) == {"from", "to"}
    assert all(content.says_none_supplied(section.body) for section in found.values())
    assert "line 30" not in text
    for end, hashes in _HASHES.items():
        assert content.items(row, end) == dict.fromkeys(hashes, (None, None))


def test_one_hash_of_an_end_can_have_content_and_another_none(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each hash of an endpoint states its own missing content.

    The current stream supplies the content of the body hash of the
    implementation and none for its interface hash. The verbose text says after
    the name apiHash that none is supplied, and shows the body content after the
    name bodyHash. The verbose JSON report has null content and encoding for the
    interface hash only.

    :verifies: SEG-SREQ-394
    :test-id: SEG-TS-523
    """
    world = diff.build(tmp_path, monkeypatch)
    stream = content.StreamWithoutSomeContent(StoreLoader(root=world.root), "apiHash")
    base.supply(monkeypatch, stream)

    text = content.verbose(world, capsys, "--from", "pkg.fn")
    row = content.rows(world, capsys, "--from", "pkg.fn")[diff.IMPLEMENTS]

    sections = [section for section in content.sections(text) if section.end == "from"]
    assert len(sections) == 1, text
    body = sections[0].body
    starts = [n for name in ("apiHash", "bodyHash") for n, line in enumerate(body) if name in line]
    assert len(starts) == 2 and starts[0] < starts[1], body
    interface, implementation = body[starts[0] : starts[1]], body[starts[1] + 1 :]
    assert content.says_none_supplied(interface)
    assert not content.says_none_supplied(implementation)
    assert content.shows(implementation, _first_text(diff.BODY))
    assert content.items(row, "from") == {
        "apiHash": (None, None),
        "bodyHash": (_first_text(diff.BODY), "utf-8"),
    }


# --- a pending edge that was affirmed before (SEG-SREQ-392) -------------------


@_STRICT_PENDING
@_SYNCED_AGAIN
@_OPTION
def test_the_report_of_an_edge_that_came_back_holds_the_current_content(
    option: list[str], synced_again: bool, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An affirmed edge that left the sources and came back has current content in JSON.

    The edge from pkg.fn to REQ-A is affirmed. It leaves the sources and case
    sync removes it. It then comes back, with or without a further sync, so it
    is pending. The verbose JSON report, with and without --needs-affirmation,
    has ``currentContent`` for both ends, no ``beforeContent``, and the block
    ``recordedInCaseHistory`` of the last affirmation.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-524
    """
    world = diff.build(tmp_path, monkeypatch)
    recorded = content.came_back(world, capsys, synced_again=synced_again)

    row = content.rows(world, capsys, *option)[diff.IMPLEMENTS]

    assert row["state"] == "pending"
    assert row["recordedInCaseHistory"] == recorded
    for end, hashes in _HASHES.items():
        assert content.items(row, end) == {
            name: (_first_text(path), "utf-8") for name, path in hashes.items()
        }
    assert "beforeContent" not in row


@_STRICT_PENDING
@_SYNCED_AGAIN
@_OPTION
def test_the_text_of_an_edge_that_came_back_shows_the_current_content(
    option: list[str], synced_again: bool, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An affirmed edge that left the sources and came back shows current content in text.

    The edge from pkg.fn to REQ-A is affirmed. It leaves the sources, case sync
    removes it, and it comes back, with or without a further sync. The verbose
    text for that edge, with and without --needs-affirmation, says what the case
    history records, and shows the content of every hash of both ends. It has no
    statement of a changed or an unchanged end.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-525
    """
    world = diff.build(tmp_path, monkeypatch)
    content.came_back(world, capsys, synced_again=synced_again)

    text = content.verbose(world, capsys, "--from", "pkg.fn", *option)

    found = {section.end: section for section in content.sections(text)}
    assert {end: section.local_id for end, section in found.items()} == _ENDS
    for end, hashes in _HASHES.items():
        for path in hashes.values():
            assert content.shows(found[end].body, _first_text(path)), path
    assert "recorded in the case history" in text
    assert "changed since" not in text and "before-content" not in text
    assert diff.unchanged_statements(text) == []


@_SYNCED_AGAIN
def test_a_new_affirmation_of_an_edge_that_came_back_ends_the_current_content(
    synced_again: bool, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a new affirmation, an edge that came back has no current content.

    The edge from pkg.fn to REQ-A is affirmed, leaves the sources, is removed
    by case sync, comes back and is affirmed again. The verbose JSON report of
    the edge has no ``currentContent``, has a ``beforeContent`` with both ends
    unchanged, and the verbose text has no section of current content.

    :verifies: SEG-SREQ-392
    :test-id: SEG-TS-526
    """
    world = diff.build(tmp_path, monkeypatch)
    content.came_back(world, capsys, synced_again=synced_again)
    diff.affirm(world, capsys)

    row = content.rows(world, capsys, "--from", "pkg.fn")[diff.IMPLEMENTS]
    text = content.verbose(world, capsys, "--from", "pkg.fn")

    assert content.KEY not in row
    assert all(row["beforeContent"][end]["unchanged"] for end in ("from", "to"))
    assert content.sections(text) == []


def test_every_edge_of_a_shared_absent_end_says_that_it_is_absent(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two edges that share an absent endpoint each say that it is absent.

    The requirements A and B each refine a requirement that the current stream
    does not hold. In the verbose text, the section of that end of each edge
    says that it is not in the current sources, and neither refers to content
    above.

    :verifies: SEG-SREQ-394
    :test-id: SEG-TS-527
    """
    edges = [("Refines", "A", "GONE"), ("Refines", "B", "GONE")]
    nodes = dict.fromkeys(["A", "B"], "Requirement")
    world = listing.build(tmp_path, monkeypatch, nodes=nodes, edges=edges)

    text = content.verbose(world, capsys)

    absent = [section for section in content.sections(text) if section.local_id == "GONE"]
    assert {section.edge for section in absent} == set(edges)
    assert len(absent) == 2
    for section in absent:
        assert content.says_not_in_the_sources(section.body), text
        assert not section.refers
