"""Verification suite for a revision that a user gives to edge affirm.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Each
test builds a git repository in ``tmp_path``, with commits that the test makes,
and runs ``affirmatrix.cli.main`` over it. The test reads the full hash of a
commit from the repository with git, never from the code under test.

A full commit hash is recorded as given. An abbreviated hash is recorded as the
full hash of the one commit that it identifies. Every other value is refused.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from . import extraction_support as base
from . import given_revision_support as given
from . import repository_reads_support as reads
from . import unreadable_support as unreadable

pytestmark = base.requires_git

_STRICT_FULL = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-377: an abbreviated hash is not resolved, so it is refused"
)
_STRICT_REASON = pytest.mark.xfail(
    strict=True,
    reason="SEG-SREQ-379: the refusal quotes a schema pattern, not the reason for the user",
)
_STRICT_UNREADABLE = pytest.mark.xfail(
    strict=True,
    reason="SEG-SREQ-363: no repository is read for an abbreviated hash, so none is named",
)


def _world(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[base.Fixture, str, str]:
    """A repository with two commits. Give the fixture, the first and the second commit."""
    reads.isolate(monkeypatch, tmp_path)
    fixture = base.build(tmp_path / "world")
    first = reads.head(fixture.repository)
    fixture.rewrite("REQ-C", "another statement of REQ-C\n")
    second = base.commit_all(fixture.repository, "second commit")
    return fixture, first, second


@_STRICT_FULL
@pytest.mark.parametrize("length", (given.SHORT, 12, 39))
def test_an_abbreviated_hash_is_recorded_as_the_full_hash(
    length: int,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An abbreviated hash that identifies one commit is recorded as the full hash.

    The repository of both endpoints has two commits. The first 7, 12 or 39
    digits of the hash of the older commit are given as the revision. Running
    edge affirm for the edge from REQ-B to REQ-A exits with status 0. The review
    event holds the full hash of the older commit for both endpoints, not the
    digits given and not the hash of the newer commit.

    :verifies: SEG-SREQ-377
    :test-id: SEG-TS-444
    """
    fixture, first, second = _world(monkeypatch, tmp_path)
    assert first[:length] != second[:length]
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", first[:length])
    assert status == 0, text
    assert given.recorded_revisions(fixture.case) == [(first, first)]


@_STRICT_FULL
@pytest.mark.parametrize("beside", ("blob", "branch"))
def test_an_abbreviated_hash_means_a_commit_and_nothing_else(
    beside: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An abbreviated hash identifies its commit, whatever else has the same digits.

    An abbreviated hash identifies exactly one commit. In one variant, a blob of
    the repository has a hash that starts with the same digits. In the other, a
    branch has the digits as its name and points to another commit. Running
    edge affirm for the edge from REQ-B to REQ-A with the abbreviated hash exits
    with status 0. The review event holds the full hash of the commit whose hash
    starts with the digits, for both endpoints.

    :verifies: SEG-SREQ-377
    :test-id: SEG-TS-445
    """
    fixture, first, second = _world(monkeypatch, tmp_path)
    if beside == "blob":
        expected = given.commit_and_blob_with_one_abbreviation(fixture.repository)
    else:
        expected = first
        reads.git(fixture.repository, "update-ref", f"refs/heads/{first[: given.SHORT]}", second)
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", expected[: given.SHORT])
    assert status == 0, text
    assert given.recorded_revisions(fixture.case) == [(expected, expected)]


#: The kinds of value that identify no single commit.
_REFUSED = (
    "unknown", "ambiguous", "blob", "HEAD", "branch", "hexadecimal-branch",
    "uppercase", "uppercase-full", "too-short", "too-long",
)  # fmt: skip


def _refused_value(which: str, repository: Path) -> str:
    """Make the repository fit for the variant ``which`` and give the value to pass."""
    commit = reads.head(repository)
    if which == "unknown":
        return given.digits_of_no_object(repository)
    if which == "ambiguous":
        return given.two_commits_with_one_abbreviation(repository)
    if which == "blob":
        return reads.git(repository, "rev-parse", "HEAD:requirement/REQ-A.txt")[:12]
    if which == "HEAD":
        return "HEAD"
    if which == "branch":
        reads.git(repository, "update-ref", "refs/heads/release", commit)
        return "release"
    if which == "hexadecimal-branch":
        digits = given.digits_of_no_object(repository)
        reads.git(repository, "update-ref", f"refs/heads/{digits}", commit)
        return digits
    letter = next(place for place, digit in enumerate(commit) if digit.isalpha())
    if which == "uppercase":
        return commit[: max(letter + 1, given.SHORT)].upper()
    if which == "uppercase-full":
        return commit.upper()
    if which == "too-short":
        return commit[:3]
    assert which == "too-long"
    return commit + "0"


@_STRICT_REASON
@pytest.mark.parametrize("which", _REFUSED)
def test_a_revision_that_identifies_no_single_commit_is_refused(
    which: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """edge affirm refuses a revision that identifies no single commit, and says why.

    The repository of both endpoints can be read. The value given as the
    revision is, by variant: digits that no object has; digits that two commits
    have; the abbreviated hash of a blob; ``HEAD``; the name of a branch; the
    name of a branch that looks like an abbreviated hash; an abbreviated hash
    and a full hash in uppercase letters; the first three digits of a commit
    hash; and a full hash with one more digit.
    Running edge affirm for the edge from REQ-B to REQ-A exits with status 2. A
    line of the output holds the value and a reason that speaks of a commit. The
    output holds no traceback.

    :verifies: SEG-SREQ-379
    :test-id: SEG-TS-446
    """
    fixture, _, _ = _world(monkeypatch, tmp_path)
    value = _refused_value(which, fixture.repository)
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", value)
    assert status == 2, text
    assert unreadable.TRACEBACK not in text
    assert any("commit" in line for line in given.lines_with(text, value)), text


@_STRICT_REASON
def test_an_unknown_and_an_ambiguous_hash_have_different_reasons(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The refusal tells a hash of no commit from a hash of more than one commit.

    One abbreviated hash is the start of no commit of the repository. Another is
    the start of two commits. Running edge affirm with each of them, for one edge
    each, exits with status 2. With the given value cut out, the lines that name the value differ
    between the two runs, so a user knows whether to correct the digits or to
    give more of them.

    :verifies: SEG-SREQ-379
    :test-id: SEG-TS-447
    """
    fixture, _, _ = _world(monkeypatch, tmp_path)
    reasons = []
    for which, source in (("ambiguous", "REQ-B"), ("unknown", "REQ-C")):
        value = _refused_value(which, fixture.repository)
        status, text = given.affirm(fixture, capsys, source, "--revision", value)
        assert status == 2, text
        reasons.append(given.lines_with(text, value))
    assert all(reasons)
    assert reasons[0] != reasons[1]


@_STRICT_REASON
def test_an_abbreviated_hash_with_no_repository_is_refused(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An abbreviated hash is refused when no repository stands behind the anchor.

    The configuration maps no repository for the anchors of the endpoints. The
    abbreviated hash of a commit is given. Running edge affirm for the edge from
    REQ-B to REQ-A exits with status 2. A line of the output holds the value and
    a reason that speaks of a repository. With the full hash of the same commit,
    the command exits with status 0 and the review event holds that hash.

    :verifies: SEG-SREQ-379
    :test-id: SEG-TS-448
    """
    reads.isolate(monkeypatch, tmp_path)
    fixture = base.build(tmp_path / "world", mapped=False)
    commit = reads.head(fixture.repository)
    value = commit[: given.SHORT]
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", value)
    assert status == 2, text
    assert any("repository" in line for line in given.lines_with(text, value)), text
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", commit)
    assert status == 0, text
    assert given.recorded_revisions(fixture.case) == [(commit, commit)]


@_STRICT_REASON
@pytest.mark.parametrize("which", ("from", "to"))
def test_an_abbreviated_hash_must_identify_a_commit_for_each_endpoint(
    which: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An abbreviated hash that only one of two repositories knows is refused.

    An implementation is in one repository and the requirement that it
    implements is in another. The abbreviated hash given is the start of a commit
    of the repository of the implementation, or of the requirement, and of no
    commit of the other. Running edge affirm for the edge exits with status 2. A
    line of the output holds the value and a reason that speaks of a commit. The
    case holds no review event.

    :verifies: SEG-SREQ-379
    :test-id: SEG-TS-449
    """
    reads.isolate(monkeypatch, tmp_path)
    shapes = unreadable.two_repositories(tmp_path)
    here, there = shapes.implementations, shapes.requirements
    if which == "to":
        here, there = there, here
    value = reads.head(here)[:12]
    assert given.commits_that_start_with(there, value) == []
    status, text = unreadable.affirm_two(
        shapes, capsys, unreadable.TWO_FROM, unreadable.TWO_TO, "--revision", value
    )
    assert status == 2, text
    assert any("commit" in line for line in given.lines_with(text, value)), text
    assert given.recorded_revisions(shapes.case) == []


@_STRICT_UNREADABLE
@pytest.mark.parametrize("variant", unreadable.VARIANTS)
def test_an_abbreviated_hash_needs_a_repository_that_can_be_read(
    variant: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """edge affirm names the repository that it cannot read for an abbreviated hash.

    The abbreviated hash of a commit is given. The repository of both endpoints
    cannot be read. It is made so in five ways, and each is a variant: its
    objects are removed, a stand-in git fails every call, the configuration maps
    it to a directory that holds no repository, the configuration maps it to a
    path that does not exist, and no git is on the path. Running edge affirm for
    the edge from REQ-B to REQ-A exits with status 2. A line of the output names
    the repository as the configuration names it, and gives a reason. The output
    holds no traceback.

    :verifies: SEG-SREQ-363
    :test-id: SEG-TS-450
    """
    fixture, first, _ = _world(monkeypatch, tmp_path)
    unreadable.break_repository(
        variant,
        monkeypatch,
        tmp_path,
        repository=fixture.repository,
        config=fixture.config,
        name=fixture.name,
    )
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", first[: given.SHORT])
    assert status == 2, text
    assert unreadable.TRACEBACK not in text
    assert unreadable.holds_reason(text, fixture.name, variant), text


@pytest.mark.parametrize("length", (40, 64))
def test_a_full_hash_that_the_repository_does_not_hold_is_recorded_as_given(
    length: int,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A full commit hash is recorded as given, with no check against the repository.

    The repository of both endpoints can be read. The value given has 40 or 64
    lowercase hexadecimal characters, and it is the hash of no commit of the
    repository. Running edge affirm for the edge from REQ-B to REQ-A exits with
    status 0. The review event holds the value as given for both endpoints.

    :verifies: SEG-SREQ-109
    :test-id: SEG-TS-451
    """
    fixture, _, _ = _world(monkeypatch, tmp_path)
    value = "c" * length
    assert given.commits_that_start_with(fixture.repository, value[: given.SHORT]) == []
    status, text = given.affirm(fixture, capsys, "REQ-B", "--revision", value)
    assert status == 0, text
    assert given.recorded_revisions(fixture.case) == [(value, value)]
