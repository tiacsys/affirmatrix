"""Verification suite for the chain of acts, and for reviews by two people at the same time.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

Alice and Bob each have a copy of one case, and a shared repository holds the
published commits. Alice publishes first. Git, the acts and the hashes are read
without affirmatrix, so a test never asks the tool for the value it checks.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

import affirmed_edges

from . import extraction_support as base
from . import provenance_support as support
from .evidence_support import run, snapshot
from .provenance_support import ALICE, BOB, moment

pytestmark = support.requires_git

#: What a person types, with the command of this test environment.
RECHAIN = (
    f"'{Path(sys.executable).parent / 'affirmatrix'}' case rechain --case . "
    "&& git add --all && git commit --amend --no-edit"
)


@dataclass(frozen=True)
class Two:
    """The copies of the case of Alice and of Bob, over one content repository."""

    alice: base.Fixture
    bob: base.Fixture


def _copy(fixture: base.Fixture, shared: Path, target: Path) -> base.Fixture:
    support.git(target.parent, "clone", "-q", str(shared), str(target))
    for name in ("affirmatrix.local.yaml",):
        if (fixture.case / name).exists():
            shutil.copy(fixture.case / name, target / name)
    return dataclasses.replace(fixture, case=target)


@pytest.fixture
def two(tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch) -> Two:
    """Both start from a synced case with no act. The link of REQ-B is Alice's, REQ-C is Bob's."""
    support.isolate(monkeypatch, tmp_path)
    fixture = support.build(tmp_path)
    assert run(capsys, "case", "sync", *support.where(fixture).arguments())[0] == 0
    support.start_history(fixture)
    shared = tmp_path / "shared.git"
    support.git(tmp_path, "clone", "-q", "--bare", str(fixture.case), str(shared))
    return Two(
        _copy(fixture, shared, tmp_path / "alice"),
        _copy(fixture, shared, tmp_path / "bob"),
    )


def _both_affirm(two: Two) -> None:
    """Each affirms and commits in their own copy, and Alice publishes."""
    support.affirm(two.alice)
    support.commit(two.alice.case, "affirm REQ-B", committer=ALICE, committed=moment(3))
    support.git(two.alice.case, "push", "-q")
    support.affirm_other(two.bob)
    support.commit(two.bob.case, "affirm REQ-C", committer=BOB, committed=moment(2))
    support.git(two.bob.case, "fetch", "-q")


def _names(case_root: Path) -> list[str]:
    return [name for name, _ in affirmed_edges.acts(case_root)]


def _sources(case_root: Path) -> list[str]:
    """The source of each affirmed link, in the order of the chain."""
    return [one["seg:from"].rsplit("/", 1)[1] for one in affirmed_edges.affirmations(case_root)]


def _merged(two: Two) -> Path:
    """The copy of Bob after a merge of both branches, which leaves a fork."""
    _both_affirm(two)
    support.git(
        two.bob.case,
        *("-c", "user.name=Bob", "-c", "user.email=bob@example.invalid"),
        *("merge", "-q", "--no-edit", "@{upstream}"),
    )
    return two.bob.case


def test_a_rebase_puts_a_parallel_affirmation_behind_the_published_one(two: Two, capsys) -> None:
    """After a rebase with case rechain, the acts of two people are one chain.

    Alice and Bob start from the same case. Each affirms another link and commits, and
    Alice publishes. Bob rebases his commit, and git runs :cmd:`case rechain` after it.
    Git reports no conflict. The act of Alice is unchanged, and the act of Bob names it.
    The act of Bob differs from the one before the rebase only in that name.
    :cmd:`edge show` gives Bob as the author with the date of his affirmation. Bob can
    publish.

    :verifies: SEG-SREQ-463
    :verifies: SEG-SREQ-470
    :test-id: SEG-TS-609
    """
    _both_affirm(two)
    ((alices, _),) = affirmed_edges.acts(two.alice.case)
    ((_, before),) = affirmed_edges.acts(two.bob.case)
    environment = {
        "GIT_COMMITTER_NAME": BOB.name,
        "GIT_COMMITTER_EMAIL": BOB.email,
        "GIT_COMMITTER_DATE": moment(5).isoformat(),
    }

    support.git(two.bob.case, "rebase", "@{upstream}", "--exec", RECHAIN, env=environment)

    (first, _), (_, after) = affirmed_edges.acts(two.bob.case)
    assert first == alices
    assert after == {**before, "seg:previousAct": alices}
    assert support.git(two.bob.case, "status", "--porcelain") == ""
    shown = support.show(
        support.where(two.bob), capsys, "--kind", support.KIND, "--from", support.OTHER
    )
    entry = shown.provenance(support.OTHER)
    assert support.person_is(entry[support.KEY_AUTHOR], BOB, moment(2))
    assert support.person_is(entry[support.KEY_COMMITTER], BOB, moment(5))
    support.git(two.bob.case, "push", "-q")


def test_a_withdrawal_does_not_touch_a_newer_affirmation_of_another_person(
    two: Two, capsys
) -> None:
    """A withdrawal of an old affirmation leaves a newer one that was made at the same time.

    Alice affirms a link and publishes, and Bob takes her commit. The text of the source
    changes, and Alice affirms the link again and publishes. Bob, who has not seen it,
    withdraws the first affirmation, and rebases with :cmd:`case rechain`. The chain
    ends with the withdrawal, which holds the hash of the first affirmation. The link is
    active.

    :verifies: SEG-SREQ-477
    :verifies: SEG-SREQ-463
    :test-id: SEG-TS-629
    """
    support.affirm(two.alice)
    support.commit(two.alice.case, "affirm REQ-B", committer=ALICE, committed=moment(1))
    support.git(two.alice.case, "push", "-q")
    support.git(two.bob.case, "pull", "-q", "--ff-only")
    two.alice.rewrite(support.FROM, "a second statement of REQ-B\n")
    base.commit_all(two.alice.repository, "change REQ-B")
    support.affirm(two.alice)
    support.commit(two.alice.case, "affirm REQ-B again", committer=ALICE, committed=moment(2))
    support.git(two.alice.case, "push", "-q")
    link = ("--kind", support.KIND, "--from", support.FROM, "--to", support.TO)
    status, out = run(
        capsys,
        *("edge", "withdraw", "--case", str(two.bob.case), *link),
        *("--role", "Reviewer", "--reason", "It was wrong."),
    )
    assert status == 0, out
    support.commit(two.bob.case, "withdraw REQ-B", committer=BOB, committed=moment(3))
    support.git(two.bob.case, "fetch", "-q")
    environment = {"GIT_COMMITTER_NAME": BOB.name, "GIT_COMMITTER_EMAIL": BOB.email}

    support.git(two.bob.case, "rebase", "@{upstream}", "--exec", RECHAIN, env=environment)

    (_, first), (_, _), (_, last) = affirmed_edges.acts(two.bob.case)
    (affirmed,), (withdrawn,) = first["seg:affirmations"], last["seg:withdrawals"]
    assert withdrawn["seg:edgeHash"] == affirmed["seg:edgeHash"]
    where = support.where(two.bob).arguments()
    _, out = run(capsys, "graph", "status", "--json", *where)
    states = {row["from"]: row["state"] for row in json.loads(out)["edges"]}
    assert states[support.FROM] == "active"


def test_a_rebase_keeps_the_order_of_several_own_acts(two: Two) -> None:
    """A rebase with case rechain keeps the order of the acts of one person.

    Bob affirms his link, and then the link of REQ-B too, in two commits. Alice has
    published an act in between. After the rebase with :cmd:`case rechain`, the
    chain holds the act of Alice, then the first act of Bob, then the second one.

    :verifies: SEG-SREQ-463
    :test-id: SEG-TS-610
    """
    _both_affirm(two)
    support.affirm(two.bob)
    support.commit(two.bob.case, "affirm REQ-B", committer=BOB, committed=moment(4))
    environment = {"GIT_COMMITTER_NAME": BOB.name, "GIT_COMMITTER_EMAIL": BOB.email}

    support.git(two.bob.case, "rebase", "@{upstream}", "--exec", RECHAIN, env=environment)

    assert _names(two.bob.case)[0] == _names(two.alice.case)[0]
    assert _sources(two.bob.case) == [support.FROM, support.OTHER, support.FROM]


def test_case_rechain_changes_an_act_that_no_commit_holds(two: Two, capsys) -> None:
    """case rechain puts an act that is not committed behind the acts of the last commit.

    Bob affirms a link and does not commit. He then takes the published commit of Alice
    into his copy. :cmd:`case rechain` exits with status 0 and names the old and the
    new name of his act. The chain then holds the act of Alice and the act of Bob. A
    second run changes nothing and says so.

    :verifies: SEG-SREQ-463
    :verifies: SEG-SREQ-468
    :test-id: SEG-TS-611
    """
    support.affirm(two.alice)
    support.commit(two.alice.case, "affirm REQ-B", committer=ALICE, committed=moment(3))
    support.git(two.alice.case, "push", "-q")
    support.affirm_other(two.bob)
    ((old, _),) = affirmed_edges.acts(two.bob.case)
    support.git(two.bob.case, "pull", "-q", "--ff-only")

    status, out = run(capsys, "case", "rechain", "--json", "--case", str(two.bob.case))

    first, new = _names(two.bob.case)
    assert status == 0
    assert json.loads(out) == {"rechained": [{"from": old, "to": new}]}
    assert [first] == _names(two.alice.case)
    after = snapshot(two.bob.case)
    status, out = run(capsys, "case", "rechain", "--case", str(two.bob.case))
    assert status == 0
    assert "nothing to change" in out
    assert snapshot(two.bob.case) == after


def _published(two: Two) -> Path:
    """The fork is published: Bob has pushed his commit to a branch of his own."""
    _both_affirm(two)
    support.git(two.bob.case, "push", "-q", "origin", "HEAD:refs/heads/bob")
    held = {path.name: path.read_bytes() for path in support.act_files(two.alice.case)}
    support.git(two.bob.case, "fetch", "-q")
    for name, content in held.items():
        (two.bob.case / "acts" / name).write_bytes(content)
    support.git(two.bob.case, "add", "--all")
    support.commit(two.bob.case, "", committer=BOB, committed=moment(6), amend=True)
    support.git(two.bob.case, "push", "-q", "--force", "origin", "HEAD:refs/heads/bob")
    support.git(two.bob.case, "fetch", "-q")
    return two.bob.case


@pytest.mark.parametrize("make", [_merged, _published], ids=["merge commit", "published commit"])
def test_case_rechain_refuses_to_change_a_published_act(
    make: Callable[[Two], Path], two: Two, capsys
) -> None:
    """case rechain changes nothing when an act of an earlier or a published commit would change.

    A case holds a fork. In one variant a merge commit joined the two branches, so the
    last commit added neither act. In the other variant the last commit is on a branch
    of the shared repository. :cmd:`case rechain` exits with status 2, and the output
    names the rebase that a person can type. Every file of the case is as before.

    :verifies: SEG-SREQ-467
    :test-id: SEG-TS-612
    """
    root = make(two)
    before = snapshot(root)

    status, out = run(capsys, "case", "rechain", "--case", str(root))

    assert status == 2, out
    assert "git rebase" in out
    assert snapshot(root) == before


def test_a_case_with_a_fork_is_refused_with_the_command_that_helps(two: Two, capsys) -> None:
    """A command that reads a case with a fork refuses, and names both acts and the way out.

    Two acts of a case name no act before them. :cmd:`edge show`, :cmd:`edge affirm`
    and :cmd:`case sync` each exit with status 2. The output names both acts and
    :cmd:`case rechain`. :cmd:`case check` exits with status 1, reports no last act,
    and gives the same reason.

    :verifies: SEG-SREQ-460
    :verifies: SEG-SREQ-466
    :test-id: SEG-TS-613
    """
    root = _merged(two)
    names = [path.stem for path in support.act_files(root)]
    assert len(names) == 2
    place = support.where(two.bob)
    edge = ["--kind", support.KIND]
    for command in (
        ["edge", "show", *place.arguments(), *edge],
        ["edge", "affirm", *place.arguments(), *edge, "--role", "r", "--reason", ""],
        ["case", "sync", *place.arguments()],
    ):
        status, out = run(capsys, *command)
        assert status == 2, (command, out)
        assert all(part in out for part in (*names, "case rechain")), command

    status, out = run(capsys, "case", "check", "--json", *place.arguments())
    report = json.loads(out)
    assert status == 1
    assert report["lastAct"] is None
    assert all(part in report["chainReason"] for part in (*names, "case rechain"))


def test_edge_affirm_writes_one_act_that_sha256sum_can_check(two: Two, capsys) -> None:
    """One run of edge affirm adds one file, named by its hash, that names the act before it.

    :cmd:`edge affirm` runs for the link of REQ-B, and then for the links of REQ-B and
    REQ-C. Each run adds one file below acts. Its name is the SHA-256 of its bytes, and
    the output names it. The first act names no act before it, and the second one names
    the first. No file that was there has changed. :cmd:`case check` reports the second
    act as last.

    :verifies: SEG-SREQ-456
    :verifies: SEG-SREQ-457
    :verifies: SEG-SREQ-465
    :verifies: SEG-SREQ-466
    :test-id: SEG-TS-614
    """
    place = support.where(two.alice)
    root = two.alice.case
    said: list[str] = []
    for text in ("one", "two"):
        before = snapshot(root / "acts")
        if text == "two":
            two.alice.rewrite(support.TO, "a new statement of REQ-A\n")
            base.commit_all(two.alice.repository, "change REQ-A")
        source = [] if text == "two" else ["--from", support.FROM]
        status, out = run(
            capsys,
            *("edge", "affirm", *place.arguments(), "--kind", support.KIND, *source),
            *("--role", "reviewer", "--reason", text),
        )
        assert status == 0, out
        after = snapshot(root / "acts")
        (added,) = after.keys() - before.keys()
        assert f"acts/{added}" in out
        assert {name: after[name] for name in before} == before
        said.append(added.removesuffix(".jsonld"))

    for name in said:
        content = (root / "acts" / f"{name}.jsonld").read_bytes()
        assert hashlib.sha256(content).hexdigest() == name
    (first, one), (second, other) = affirmed_edges.acts(root)
    assert [first, second] == said
    assert "seg:previousAct" not in one and other["seg:previousAct"] == first
    assert [len(act["seg:affirmations"]) for act in (one, other)] == [1, 2]
    _, out = run(capsys, "case", "check", "--json", *place.arguments())
    assert json.loads(out)["lastAct"] == second


@pytest.mark.parametrize("damage", ["changed", "missing"])
def test_a_damaged_chain_is_refused(damage: str, two: Two, capsys) -> None:
    """A case whose first act was changed or removed is refused.

    A case holds two acts. In one variant the reason in the file of the first act is
    changed. In the other variant the file of the first act is removed.
    :cmd:`edge show` exits with status 2, and the output names the first act.
    :cmd:`case check` exits with status 1 and names it too.

    :verifies: SEG-SREQ-458
    :verifies: SEG-SREQ-459
    :verifies: SEG-SREQ-466
    :test-id: SEG-TS-615
    """
    support.affirm(two.alice, reason="read both")
    support.affirm_other(two.alice)
    first = _names(two.alice.case)[0]
    path = two.alice.case / "acts" / f"{first}.jsonld"
    if damage == "changed":
        path.write_text(path.read_text(encoding="utf-8").replace("read both", "read none"))
    else:
        path.unlink()
    place = support.where(two.alice)

    for expected, command in (
        (2, ["edge", "show", *place.arguments(), "--kind", support.KIND]),
        (1, ["case", "check", *place.arguments()]),
    ):
        status, out = run(capsys, *command)
        assert status == expected, out
        assert first in out


def test_the_last_act_of_a_link_decides_its_state(two: Two, capsys) -> None:
    """A link has the state that the hash of its last act gives.

    A link is affirmed. The text of its target changes, and the link is affirmed again.
    :cmd:`graph status` gives the link as active. The text then goes back to the first
    one, which the first act affirmed. :cmd:`graph status` gives the link as directly
    outdated, because only the last act counts. The link of REQ-C, which no act affirms,
    is pending.

    :verifies: SEG-SREQ-461
    :test-id: SEG-TS-616
    """
    place = support.where(two.alice)

    def states() -> dict[str, str]:
        _, out = run(capsys, "graph", "status", "--json", *place.arguments())
        return {row["from"]: row["state"] for row in json.loads(out)["edges"]}

    support.affirm(two.alice)
    two.alice.rewrite(support.TO, "a new statement of REQ-A\n")
    base.commit_all(two.alice.repository, "change REQ-A")
    support.affirm(two.alice)
    again = states()
    support.git(two.alice.repository, "checkout", "-q", "HEAD~1", "--", ".")

    assert again == {support.FROM: "active", support.OTHER: "pending"}
    assert states() == {support.FROM: "directlyOutdated", support.OTHER: "pending"}


def test_an_affirmed_hash_without_an_act_is_refused(two: Two) -> None:
    """A write of an edge record with an affirmed hash that no act holds is refused.

    A case holds one affirmed link. One write names the edge record of this link with
    another hash, and one write names the edge record of a link that no act affirms with a
    hash. The store refuses both, and every file of the case is as before.

    :verifies: SEG-SREQ-462
    :test-id: SEG-TS-617
    """
    from affirmatrix.case import AffirmationStore, AffirmationStoreError
    from affirmatrix.records import EdgeRecord, LinkState

    support.affirm(two.alice)
    store = AffirmationStore(root=two.alice.case)
    before = snapshot(two.alice.case)
    for source in (support.FROM, support.OTHER):
        claimed = EdgeRecord(source, support.TO, support.KIND, LinkState.ACTIVE, b"\x07" * 32)
        with pytest.raises(AffirmationStoreError, match=source):
            store.write_edges([claimed])
        assert snapshot(two.alice.case) == before
