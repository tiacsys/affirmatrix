"""Verification suite for the commit that edge show names as the recording commit.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The
recording commit of an affirmation is the earliest commit of the history of the
case that added the file of its act.

Each test builds a case in ``tmp_path``. The case is a git repository, and the
test makes the commits. Each expected commit is the identifier that git gave when
the test made the commit. The expected identity is the one the test set.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from . import extraction_support as base
from . import provenance_support as support
from .provenance_support import ALICE, BOB, moment

pytestmark = support.requires_git


def test_edge_show_names_for_each_edge_the_commit_that_added_its_act(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """edge show names for each edge the commit that added the act of its last affirmation.

    An early commit by Alice adds the act of a first edge. A later commit by Bob
    adds the act of a second edge. :cmd:`edge show` for the second edge names the
    later commit and Bob, in text and in JSON. It does not name the early commit
    or Alice. :cmd:`edge show` for the first edge names the early commit and
    Alice.

    :verifies: SEG-SREQ-293
    :test-id: SEG-TS-267
    """
    support.isolate(monkeypatch, tmp_path)
    fixture = support.build(tmp_path)
    support.start_history(fixture)
    support.affirm(fixture)
    early = support.commit(fixture.case, "affirm REQ-B", committer=ALICE, committed=moment(3))
    support.affirm_other(fixture)
    later = support.commit(fixture.case, "affirm REQ-C", committer=BOB, committed=moment(4))
    shown = support.show(support.where(fixture), capsys, "--kind", support.KIND)
    assert shown.status == 0
    assert support.is_found_at(shown, later, support.OTHER)
    assert support.person_is(shown.provenance(support.OTHER)[support.KEY_COMMITTER], BOB, moment(4))
    assert support.hex_prefix(early) not in shown.block_text(support.OTHER)
    assert ALICE.email not in shown.block_text(support.OTHER)
    assert support.is_found_at(shown, early, support.FROM)
    assert support.person_is(
        shown.provenance(support.FROM)[support.KEY_COMMITTER], ALICE, moment(3)
    )


def test_edge_show_names_one_commit_for_every_event_that_the_commit_adds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """edge show names one commit as the recording commit of each edge that one act affirms.

    A commit by Carol starts the case. One run of :cmd:`edge affirm` then
    records one act, for two edges. One commit by Alice adds it.
    :cmd:`edge show` for each edge names that commit and Alice, in text and in
    JSON. It does not name the commit by Carol.

    :verifies: SEG-SREQ-293
    :test-id: SEG-TS-268
    """
    support.isolate(monkeypatch, tmp_path)
    fixture = support.build(tmp_path)
    start = support.start_history(fixture)
    support.affirm(fixture, "--kind", support.KIND)
    both = support.commit(fixture.case, "affirm both edges", committer=ALICE, committed=moment(3))
    assert len(support.act_files(fixture.case)) == 1
    shown = support.show(support.where(fixture), capsys, "--kind", support.KIND)
    assert shown.status == 0
    for from_id in (support.FROM, support.OTHER):
        assert support.is_found_at(shown, both, from_id)
        assert support.person_is(shown.provenance(from_id)[support.KEY_COMMITTER], ALICE, moment(3))
        assert support.hex_prefix(start) not in shown.block_text(from_id)


def test_edge_show_names_the_earliest_commit_for_an_act_removed_and_added_again(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """edge show names the earliest commit for an act that was removed and added again.

    A commit by Alice adds the act of an edge. A later commit by Bob removes its
    file. A third commit by Dan puts the same file back. :cmd:`edge show` names the
    first commit and Alice, in text and in JSON. It does not name the commit by Bob
    or the commit by Dan.

    :verifies: SEG-SREQ-293
    :test-id: SEG-TS-287
    """
    support.isolate(monkeypatch, tmp_path)
    fixture = support.build(tmp_path)
    support.start_history(fixture)
    support.affirm(fixture)
    (act,) = support.act_files(fixture.case)
    content = act.read_bytes()
    first = support.commit(fixture.case, "affirm REQ-B", committer=ALICE, committed=moment(3))
    act.unlink()
    removed = support.commit(fixture.case, "remove it", committer=BOB, committed=moment(4))
    act.write_bytes(content)
    back = support.commit(fixture.case, "put it back", committer=support.DAN, committed=moment(5))
    shown = support.show(support.where(fixture), capsys)
    assert shown.status == 0
    assert support.is_found_at(shown, first)
    assert support.person_is(shown.provenance()[support.KEY_COMMITTER], ALICE, moment(3))
    assert support.hex_prefix(removed) not in shown.block_text()
    assert support.hex_prefix(back) not in shown.block_text()


def test_edge_show_names_the_commit_of_the_last_affirmation_of_an_edge(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """edge show names the commit of the last affirmation of an edge that was affirmed twice.

    An edge is affirmed, and one commit by Alice adds its event. The text of the
    target requirement then changes in the content repository, and the change is
    committed there. The edge is affirmed again, and a second commit by Bob adds
    the second event. :cmd:`edge show` names the second commit and Bob, in text
    and in JSON. It does not name the first commit or Alice.

    :verifies: SEG-SREQ-293
    :test-id: SEG-TS-271
    """
    support.isolate(monkeypatch, tmp_path)
    fixture = support.build(tmp_path)
    first = support.affirmed_and_committed(fixture, committer=ALICE, committed=moment(3))
    fixture.rewrite(support.TO, "a new statement of REQ-A\n")
    base.commit_all(fixture.repository, "change REQ-A")
    support.affirm(fixture)
    second = support.commit(fixture.case, "affirm REQ-B again", committer=BOB, committed=moment(6))
    assert len(support.act_files(fixture.case)) == 2
    shown = support.show(support.where(fixture), capsys)
    assert shown.status == 0
    assert support.is_found_at(shown, second)
    assert support.person_is(shown.provenance()[support.KEY_COMMITTER], BOB, moment(6))
    assert support.hex_prefix(first) not in shown.block_text()
    assert ALICE.email not in shown.block_text()


def test_edge_show_names_the_new_commit_after_an_amend(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """edge show names the commit as it stands after an amend, with the new identifier.

    One commit by Alice adds the event of an edge. :cmd:`edge show` names that
    commit. Dan then amends the commit with a later commit date. The identifier
    of the commit changes. A second run of :cmd:`edge show` names the new
    identifier and Dan as the committer, in text and in JSON. It does not name
    the old identifier.

    :verifies: SEG-SREQ-299
    :test-id: SEG-TS-272
    """
    support.isolate(monkeypatch, tmp_path)
    fixture = support.build(tmp_path)
    old = support.affirmed_and_committed(fixture, committer=ALICE, committed=moment(3))
    where = support.where(fixture)
    assert support.is_found_at(support.show(where, capsys), old)
    new = support.commit(fixture.case, "", committer=support.DAN, committed=moment(9), amend=True)
    assert new != old
    shown = support.show(where, capsys)
    assert shown.status == 0
    assert support.is_found_at(shown, new)
    assert support.person_is(shown.provenance()[support.KEY_COMMITTER], support.DAN, moment(9))
    assert support.hex_prefix(old) not in shown.block_text()
