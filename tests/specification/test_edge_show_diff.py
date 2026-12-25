"""Verification suite for the line differences that ``edge show`` renders.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Each
test builds a would-be store over a git repository in ``tmp_path`` and affirms
an edge with ``edge affirm`` (see ``edge_diff_support``). The edge is the one
from the implementation ``pkg.fn`` to the requirement ``REQ-A``, unless the
specification names another. The two hashes of the implementation are in two
files. Each file has 40 lines. A change alters line 30.

A command with the verbose rendering must exit with the status of the same
command without it. Every test of the verbose rendering checks this.
"""

from __future__ import annotations

import pytest

from . import edge_diff_support as support
from . import extraction_support as base
from . import repository_reads_support as reads
from . import unreadable_support as unreadable

pytestmark = base.requires_git

_STRICT_DIFF = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-384: the old file is shown whole, and no line difference"
)
_STRICT_UNCHANGED = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-385: an unchanged end shows its content and no statement"
)
_STRICT_MOVED = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-111: the old revision is read at the present path"
)
_STRICT_NONE = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-386: nothing says that there is no line difference"
)
_STRICT_PRESENT = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-387: the present file is not read, so no failure is reported"
)

_ENDS = {
    "requirement": ("to", support.REQUIREMENT, "REQ-A"),
    "code": ("from", support.BODY, "pkg.fn"),
}


@_STRICT_DIFF
@pytest.mark.parametrize("changed", _ENDS)
def test_the_report_of_a_changed_end_holds_the_line_differences(
    changed: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The JSON report of a changed endpoint holds the line differences of its file.

    The edge is affirmed. Then one line changes in the file of the requirement,
    or in the file of the body of the implementation, and the change is not
    committed. The entry of that endpoint has the affirmed revision,
    ``unchanged`` false, and one item of ``files``. The item names the path
    before and after. Its diff removes the old line and adds the new one. The
    diff does not hold a line far from the change, and the entry has no other
    content of the file.

    :verifies: SEG-SREQ-384
    :test-id: SEG-TS-472
    """
    end, path, _ = _ENDS[changed]
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    revision = world.head()
    world.change(path)

    entry = support.entries(world, capsys)[end]

    (item,) = support.items(entry)
    assert (entry["revision"], entry["unchanged"]) == (revision, False)
    assert (item["before"], item["after"]) == (path, path)
    assert support.removed(item["diff"]) == [support.old_line(path)]
    assert support.added(item["diff"]) == [support.new_line(path)]
    assert support.far_line(path) not in item["diff"]


@_STRICT_DIFF
@pytest.mark.parametrize("changed", _ENDS)
def test_the_text_of_a_changed_end_shows_the_line_differences(
    changed: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text of a changed endpoint shows the removed and the added lines.

    The edge is affirmed. Then one line changes in the file of the requirement,
    or in the file of the body of the implementation. The verbose text shows the
    old line as removed and the new line as added. It names the path and the
    affirmed revision. It does not show a line far from the change.

    :verifies: SEG-SREQ-384
    :test-id: SEG-TS-473
    """
    _, path, _ = _ENDS[changed]
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    revision = world.head()
    world.change(path)

    text = support.verbose(world, capsys)

    assert support.old_line(path) in support.removed(text)
    assert support.new_line(path) in support.added(text)
    assert path in text
    assert any(revision in line and "unchanged" not in line for line in text.splitlines())
    assert support.far_line(path) not in text


@_STRICT_UNCHANGED
@pytest.mark.parametrize("changed", _ENDS)
def test_the_report_of_an_unchanged_end_says_so_and_holds_no_content(
    changed: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The JSON report of an unchanged endpoint has ``unchanged`` true and no files.

    The edge is affirmed. Then the file of one endpoint changes. The entry of
    the other endpoint has the affirmed revision, ``unchanged`` true and an
    empty list ``files``. It has no error.

    :verifies: SEG-SREQ-385
    :test-id: SEG-TS-474
    """
    _, path, _ = _ENDS[changed]
    other = "from" if changed == "requirement" else "to"
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    revision = world.head()
    world.change(path)

    entry = support.entries(world, capsys)[other]

    assert support.items(entry) == []
    assert (entry["revision"], entry["unchanged"]) == (revision, True)
    assert entry.get("error") is None


@_STRICT_UNCHANGED
@pytest.mark.parametrize("changed", _ENDS)
def test_the_text_of_an_unchanged_end_is_one_statement_with_the_revision(
    changed: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text of an unchanged endpoint is one statement, without its content.

    The edge is affirmed. Then the file of one endpoint changes. One line of
    the verbose text says that the other endpoint is unchanged, and names the
    affirmed revision. The text shows no line of the files of that endpoint.

    :verifies: SEG-SREQ-385
    :test-id: SEG-TS-475
    """
    _, path, _ = _ENDS[changed]
    other = "code" if changed == "requirement" else "requirement"
    end, _, local_id = _ENDS[other]
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    revision = world.head()
    world.change(path)

    text = support.verbose(world, capsys)

    lines = support.unchanged_statements(text)
    assert len(lines) == 1, text
    line = lines[0]
    assert revision in line
    assert support.names_end(line, end, local_id)
    for held in [support.REQUIREMENT] if other == "requirement" else [support.API, support.BODY]:
        assert not any(row in text for row in support.lines_of(held))


@_STRICT_UNCHANGED
def test_both_ends_of_a_transitively_suspect_link_are_unchanged(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A link that is suspect only through another link shows two unchanged endpoints.

    The edge from REQ-A to SYS-1 and the edge from pkg.fn to REQ-A are affirmed.
    Then the body of the implementation changes, so the edge from REQ-A to SYS-1
    is transitively suspect and its own hashes match. Edge show for that edge
    reports both endpoints as unchanged, with no files. The verbose text has one
    unchanged statement for each endpoint and no line of their files.

    :verifies: SEG-SREQ-385
    :test-id: SEG-TS-476
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    support.affirm(world, capsys, support.REFINES)
    world.change(support.BODY)

    text = support.verbose(world, capsys, edge=support.REFINES)
    report = support.entries(world, capsys, support.REFINES)

    assert "(transitivelySuspect)" in text
    for end in ("from", "to"):
        assert support.items(report[end]) == []
        assert report[end]["unchanged"] is True
    assert len(support.unchanged_statements(text)) == 2
    for held in (support.REQUIREMENT, support.PARENT):
        assert not any(row in text for row in support.lines_of(held))


@_STRICT_MOVED
def test_a_moved_file_is_compared_across_its_two_paths(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that moved is read at its old path then and at its new path now.

    The edge is affirmed. Then the file of REQ-A moves to another path, one line
    of it changes, and the change is committed. The entry of the requirement has
    one item: ``before`` is the path that the review event names, ``after`` is
    the present path, and the diff removes the old line and adds the new one.
    The verbose text names both paths.

    :verifies: SEG-SREQ-111
    :test-id: SEG-TS-477
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    support.move_requirement(world)
    moved = support.changed_text(support.REQUIREMENT)
    world.write(support.MOVED, moved)
    base.commit_all(world.content, "move and change")

    entry = support.entries(world, capsys)["to"]
    text = support.verbose(world, capsys)

    (item,) = support.items(entry)
    assert (item["before"], item["after"]) == (support.REQUIREMENT, support.MOVED)
    assert support.removed(item["diff"]) == [support.old_line(support.REQUIREMENT)]
    assert support.added(item["diff"]) == [support.new_line(support.REQUIREMENT)]
    assert support.REQUIREMENT in text and support.MOVED in text


@_STRICT_UNCHANGED
def test_a_moved_file_with_the_same_content_is_unchanged(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An endpoint whose file only moved is unchanged.

    The edge is affirmed. Then the file of REQ-A moves to another path with the
    same content, and the move is committed. The entry of the requirement has
    ``unchanged`` true and no files.

    :verifies: SEG-SREQ-385
    :test-id: SEG-TS-478
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    support.move_requirement(world)
    base.commit_all(world.content, "move")

    entry = support.entries(world, capsys)["to"]

    assert support.items(entry) == []
    assert entry["unchanged"] is True


@_STRICT_DIFF
@pytest.mark.parametrize("changed", [(support.BODY,), (support.API, support.BODY)], ids=len)
def test_each_file_with_a_differing_hash_has_its_own_item(
    changed: tuple[str, ...], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An endpoint with hashes in two files has one item for each file that holds a change.

    The edge is affirmed. Then the body file of the implementation changes, or
    the body file and the interface file. The entry of the implementation has
    one item for each changed file and no item for a file whose hash matches.
    Each item holds the differences of its own file.

    :verifies: SEG-SREQ-384
    :test-id: SEG-TS-479
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    for path in changed:
        world.change(path)

    found = {item["after"]: item for item in support.items(support.entries(world, capsys)["from"])}

    assert sorted(found) == sorted(changed)
    for path, item in found.items():
        assert item["before"] == path
        assert support.added(item["diff"]) == [support.new_line(path)]


@_STRICT_DIFF
def test_two_differing_hashes_of_one_file_give_one_item(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two hashes of one endpoint that are in the same file give one item.

    Both hashes of the implementation are of one file. The edge is affirmed,
    and then that file changes. The entry of the implementation has one item,
    for that file.

    :verifies: SEG-SREQ-384
    :test-id: SEG-TS-480
    """
    one = support.SINGLE
    world = support.affirmed(tmp_path, monkeypatch, capsys, api=one, body=one)
    world.change(one)

    (item,) = support.items(support.entries(world, capsys)["from"])

    assert (item["before"], item["after"]) == (one, one)
    assert support.added(item["diff"]) == [support.new_line(one)]


def _differs_without_a_line_difference(tmp_path, capsys, monkeypatch) -> support.World:
    """The hash of REQ-A differs, and its file is the file of the affirmed revision.

    The edge is affirmed with a given revision whose file holds other text than
    the affirmed one, as an export that is older than the source does.
    """
    path = support.REQUIREMENT
    world = support.build(tmp_path, monkeypatch)
    world.change(path)
    revision = base.commit_all(world.content, "change REQ-A")
    world.write(path, support.text_of(support.lines_of(path)))
    support.affirm(world, capsys, support.IMPLEMENTS, "--revision", revision)
    world.change(path)
    return world


@_STRICT_NONE
def test_the_report_of_a_changed_hash_without_a_line_difference_has_an_empty_diff(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A differing hash over two equal files gives an item with an empty diff.

    The hash of REQ-A differs from the affirmed one, and its file is equal to
    the file at the affirmed revision. The entry of the requirement has
    ``unchanged`` false and one item, whose diff is the empty text.

    :verifies: SEG-SREQ-386
    :test-id: SEG-TS-481
    """
    world = _differs_without_a_line_difference(tmp_path, capsys, monkeypatch)

    entry = support.entries(world, capsys)["to"]

    (item,) = support.items(entry)
    assert entry["unchanged"] is False
    assert item["diff"] == ""
    assert (item["before"], item["after"]) == (support.REQUIREMENT, support.REQUIREMENT)


@_STRICT_NONE
def test_the_text_says_that_changed_content_has_no_line_difference(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text states that a differing hash has no line difference.

    The hash of REQ-A differs from the affirmed one, and its file is equal to
    the file at the affirmed revision. The verbose text says that there is no
    line difference, and shows no removed and no added line.

    :verifies: SEG-SREQ-386
    :test-id: SEG-TS-482
    """
    world = _differs_without_a_line_difference(tmp_path, capsys, monkeypatch)

    text = support.verbose(world, capsys)

    assert support.says_no_difference(text)
    assert support.removed(text) == support.added(text) == []


def _present_body_unreadable(how: str, tmp_path, capsys, monkeypatch) -> support.World:
    """Both files of the implementation changed, and the present body file cannot be read.

    The configuration maps the repository to a second working copy. The body
    file is removed from that copy, or a directory takes its place.
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys, mirrored=True)
    world.change(support.API)
    world.change(support.BODY)
    present = world.checkout / support.BODY
    present.unlink()
    if how == "directory":
        present.mkdir()
    return world


_HOW = pytest.mark.parametrize("how", ["missing", "directory"])


@_STRICT_PRESENT
@_HOW
def test_the_report_names_a_present_file_that_cannot_be_read(
    how: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The item of an unreadable present file has an error and a null diff.

    Both files of the implementation change. The present body file cannot be
    read, because it is missing or because a directory has its place. The item
    of the body file has a null diff and an error that names the file and gives
    a reason. The item of the interface file keeps its differences.

    :verifies: SEG-SREQ-387
    :test-id: SEG-TS-483
    """
    world = _present_body_unreadable(how, tmp_path, capsys, monkeypatch)

    found = {item["after"]: item for item in support.items(support.entries(world, capsys)["from"])}

    assert found[support.BODY]["diff"] is None
    assert support.gives_a_reason(found[support.BODY]["error"], support.BODY)
    assert support.added(found[support.API]["diff"]) == [support.new_line(support.API)]
    assert found[support.API].get("error") is None


@_STRICT_PRESENT
@_HOW
def test_the_text_names_a_present_file_that_cannot_be_read(
    how: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text has one line that names the unreadable present file and the reason.

    Both files of the implementation change, and the present body file cannot
    be read. One line of the verbose text names the body file, says that it is
    not available and gives a reason. The text still shows the differences of
    the interface file, and it has no traceback.

    :verifies: SEG-SREQ-387
    :test-id: SEG-TS-484
    """
    world = _present_body_unreadable(how, tmp_path, capsys, monkeypatch)

    text = support.verbose(world, capsys)

    lines = support.not_available_lines(text, support.BODY)
    assert len(lines) == 1, text
    line = lines[0]
    assert support.gives_a_reason(line, support.BODY)
    assert support.new_line(support.API) in support.added(text)
    assert unreadable.TRACEBACK not in text


@_HOW
def test_an_unreadable_present_file_does_not_change_the_exit_status(
    how: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """edge show exits with the same status when it cannot read a present file.

    Both files of the implementation change, and the present body file cannot
    be read. The verbose rendering exits with the status of the command without
    it, for the text and for the JSON report.

    :verifies: SEG-SREQ-366
    :test-id: SEG-TS-485
    """
    world = _present_body_unreadable(how, tmp_path, capsys, monkeypatch)

    support.verbose(world, capsys)
    support.verbose(world, capsys, "--json")


@_STRICT_UNCHANGED
@pytest.mark.parametrize("variant", unreadable.VARIANTS)
def test_an_unchanged_end_is_reported_so_although_the_repository_cannot_be_read(
    variant: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unchanged endpoint needs no read of its repository.

    The edge is affirmed. Then the file of REQ-A changes and the repository
    cannot be read, in each of the five ways of the variants. The entry of the
    requirement keeps its revision, has ``files`` null and has an error that
    names the repository. The entry of the implementation is unchanged, has no
    files and has no error. The verbose text has one unchanged statement, and a
    line that says that the before-content of the requirement is not available.

    :verifies: SEG-SREQ-385
    :test-id: SEG-TS-486
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys)
    revision = world.head()
    world.change(support.REQUIREMENT)
    unreadable.break_repository(
        variant,
        monkeypatch,
        tmp_path,
        repository=world.checkout,
        config=world.config,
        name=world.name,
    )

    report = support.entries(world, capsys)
    text = support.verbose(world, capsys)

    assert support.items(report["from"]) == []
    assert report["from"]["unchanged"] is True
    assert report["from"].get("error") is None
    assert report["to"]["revision"] == revision
    assert report["to"]["files"] is None
    assert world.name in report["to"]["error"]
    assert len(support.unchanged_statements(text)) == 1
    lines = [row for row in text.splitlines() if "before-content @" in row and "not ava" in row]
    assert len(lines) == 1, text
    assert "before-content @ to" in lines[0]
    assert unreadable.TRACEBACK not in text


def test_a_never_affirmed_edge_has_no_before_content(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pending edge has no entry of before-content.

    No edge is affirmed. The verbose report of the edge has no
    ``beforeContent`` entry, and the verbose text says nothing of unchanged or
    changed content.

    :verifies: SEG-SREQ-085
    :test-id: SEG-TS-487
    """
    world = support.build(tmp_path, monkeypatch)

    text = support.verbose(world, capsys)
    report = support.verbose(world, capsys, "--json")

    assert "(pending)" in text
    assert "beforeContent" not in report
    assert support.unchanged_statements(text) == []
    assert "before-content" not in text
    assert support.removed(text) == support.added(text) == []


def test_without_the_verbose_rendering_no_content_is_read_or_shown(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without --verbose, edge show reads no content and prints nothing of it.

    The edge is affirmed and both files of the implementation change. A
    stand-in git logs each call. Edge show without the verbose rendering calls
    no subcommand show, and its text and JSON report have no before-content, no
    unchanged statement and no line of a file. Both reports are the same after a
    present file is removed from the checkout.

    :verifies: SEG-SREQ-085
    :test-id: SEG-TS-488
    """
    world = support.affirmed(tmp_path, monkeypatch, capsys, mirrored=True)
    world.change(support.API)
    world.change(support.BODY)
    stand_in = reads.install_stand_in(monkeypatch, tmp_path)

    first = [support.run_show(world, capsys), support.run_show(world, capsys, "--json")]
    (world.checkout / support.BODY).unlink()
    second = [support.run_show(world, capsys), support.run_show(world, capsys, "--json")]

    assert first == second
    assert "show" not in stand_in.subcommands()
    for status, text in first:
        assert status == 0
        assert "beforeContent" not in text and "before-content" not in text
        assert support.unchanged_statements(text) == []
        assert "line 30" not in text


@_STRICT_DIFF
@pytest.mark.parametrize("odd", ["not-utf-8", "no-final-newline"])
def test_unusual_content_gives_differences_and_no_traceback(
    odd: str, tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Content that is not UTF-8, or has no final newline, is compared without a traceback.

    The body file of the implementation holds bytes that are not UTF-8, or
    holds no newline at its end. The edge is affirmed, and then the last line of
    the file changes. The item of the body file has a diff that is text, with
    one removed and one added line. The verbose text has no traceback.

    :verifies: SEG-SREQ-384
    :test-id: SEG-TS-489
    """
    if odd == "not-utf-8":
        before, after = b"first \xff\xfe\nold \xff\n", b"first \xff\xfe\nnew \xff\n"
    else:
        before, after = b"first\nold", b"first\nnew"
    world = support.affirmed(tmp_path, monkeypatch, capsys, data={support.BODY: before})
    world.write(support.BODY, after)

    (item,) = support.items(support.entries(world, capsys)["from"])
    text = support.verbose(world, capsys)

    assert [line.split()[0] for line in support.removed(item["diff"])] == ["old"]
    assert [line.split()[0] for line in support.added(item["diff"])] == ["new"]
    assert unreadable.TRACEBACK not in text
