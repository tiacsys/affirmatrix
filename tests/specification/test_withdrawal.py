"""Verification suite for an affirmation that a person takes back.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

The case holds the links REQ-B to REQ-A and REQ-C to REQ-A. The files of the acts are
read without affirmatrix.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import affirmed_edges
from affirmatrix.case import AffirmationStore, AffirmationStoreError
from affirmatrix.records import Withdrawal

from . import extraction_support as base
from . import provenance_support as support
from .evidence_support import run, snapshot
from .proof_verify_support import cli_statuses, read, seal, verify_cli
from .provenance_support import ALICE, BOB, moment

pytestmark = support.requires_git

LINK = ("--kind", support.KIND, "--from", support.FROM, "--to", support.TO)
WRONG = "The requirement does not refine this need."


@pytest.fixture
def fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> base.Fixture:
    """A case in which Alice has affirmed both links in two acts, and committed."""
    support.isolate(monkeypatch, tmp_path)
    made = support.build(tmp_path)
    assert run(capsys, "case", "sync", *support.where(made).arguments())[0] == 0
    support.start_history(made)
    support.affirm(made)
    support.affirm_other(made)
    support.commit(made.case, "affirm", committer=ALICE, committed=moment(1))
    return made


def _withdraw(made: base.Fixture, capsys, *selector: str, reason: str = WRONG) -> tuple[int, str]:
    return run(
        capsys,
        *("edge", "withdraw", "--case", str(made.case), *(selector or LINK)),
        *("--role", "Reviewer", "--reason", reason),
    )


def _states(made: base.Fixture, capsys) -> dict[str, str]:
    where = support.where(made).arguments()
    _, out = run(capsys, "graph", "status", "--json", *where)
    return {row["from"]: row["state"] for row in json.loads(out)["edges"]}


def test_a_withdrawal_is_one_act_and_changes_no_other_file(fixture, capsys) -> None:
    """edge withdraw adds one act that names the link, its affirmed hash, the role and the reason.

    Both links of a case are affirmed. :cmd:`edge withdraw` for the link of REQ-B exits
    with status 0, and names the link and the file of the act. The case has one more act
    and no other change. The act names the act before it, the role, the reason, the link
    and the hash that the first act affirmed. The link is pending, and the link of REQ-C
    is active.

    :verifies: SEG-SREQ-476
    :verifies: SEG-SREQ-477
    :verifies: SEG-SREQ-479
    :test-id: SEG-TS-621
    """
    before = snapshot(fixture.case)

    status, out = _withdraw(fixture, capsys)

    after = snapshot(fixture.case)
    (added,) = after.keys() - before.keys()
    assert status == 0
    assert added in out and support.FROM in out and support.OTHER not in out
    assert {name: after[name] for name in before} == before
    (_, first), (second, _), (_, act) = affirmed_edges.acts(fixture.case)
    assert act["seg:previousAct"] == second
    assert (act["seg:affirmingRole"], act["seg:reason"]) == ("Reviewer", WRONG)
    (affirmed,), (taken_back,) = first["seg:affirmations"], act["seg:withdrawals"]
    assert taken_back == {
        name: affirmed[name] for name in ("seg:from", "seg:to", "seg:relation", "seg:edgeHash")
    }
    assert _states(fixture, capsys) == {support.FROM: "pending", support.OTHER: "active"}


def test_a_withdrawal_takes_back_every_earlier_affirmation_of_the_same_content(
    fixture, capsys
) -> None:
    """An affirmation of other content, and a later one, stand beside a withdrawal.

    The link of REQ-B is affirmed with a first text, a second text and the first text again.
    A withdrawal takes the last affirmation back. Of the review events of this link, only
    the one for the second text stands, and the link is pending. A new affirmation makes
    the link active.

    :verifies: SEG-SREQ-477
    :verifies: SEG-SREQ-461
    :test-id: SEG-TS-622
    """
    for text in ("a second statement\n", None):
        if text is None:
            base.git(fixture.repository, "checkout", "-q", "HEAD~1", "--", ".")
        else:
            fixture.rewrite(support.FROM, text)
        base.commit_all(fixture.repository, "change REQ-B")
        support.affirm(fixture)
    hashes = [
        one["seg:edgeHash"]
        for one in affirmed_edges.affirmations(fixture.case)
        if one["seg:from"].endswith(support.FROM)
    ]
    assert hashes[0] == hashes[2] != hashes[1]

    assert _withdraw(fixture, capsys)[0] == 0

    store = AffirmationStore(root=fixture.case)
    standing = [e.edge_hash.hex() for e in store.standing_review_events() if e.from_id == "REQ-B"]
    assert standing == [hashes[1]]
    assert _states(fixture, capsys)[support.FROM] == "pending"
    support.affirm(fixture)
    assert _states(fixture, capsys)[support.FROM] == "active"


def test_the_store_refuses_a_withdrawal_that_takes_nothing_back(fixture) -> None:
    """The store refuses a withdrawal whose hash is not the affirmed one of its link.

    One withdrawal names the affirmed link of REQ-B with another hash. The store refuses it
    and names the link. Every file of the case is as before.

    :verifies: SEG-SREQ-478
    :test-id: SEG-TS-623
    """
    before = snapshot(fixture.case)
    wrong = Withdrawal(
        support.FROM, support.TO, support.KIND, "Reviewer", WRONG, edge_hash=b"\x07" * 32
    )

    with pytest.raises(AffirmationStoreError, match=support.FROM):
        AffirmationStore(root=fixture.case).withdraw([wrong])

    assert snapshot(fixture.case) == before


@pytest.mark.parametrize("reason", ["", "  \n"], ids=["empty", "white space"])
def test_a_withdrawal_without_a_reason_is_refused(reason: str, fixture, capsys) -> None:
    """edge withdraw refuses a reason that says nothing.

    :cmd:`edge withdraw` for an affirmed link gets an empty reason, or one of white space.
    It exits with status 2, and the output asks for a reason. Every file of the case is as
    before.

    :verifies: SEG-SREQ-480
    :test-id: SEG-TS-624
    """
    before = snapshot(fixture.case)

    status, out = _withdraw(fixture, capsys, reason=reason)

    assert status == 2
    assert "reason" in out
    assert snapshot(fixture.case) == before


def test_links_without_an_affirmation_are_listed(fixture, capsys) -> None:
    """edge withdraw lists the selected links that have no affirmation.

    The link of REQ-B is withdrawn. :cmd:`edge withdraw` for all links of the kind then
    withdraws the link of REQ-C, lists the link of REQ-B as not withdrawn, and exits with
    status 0. A third run finds no affirmed link. It lists both, exits with status 1 and
    changes no file. A selection without a match, and one without a selector, exit with
    status 2.

    :verifies: SEG-SREQ-481
    :test-id: SEG-TS-625
    """
    assert _withdraw(fixture, capsys)[0] == 0
    everything = ("--kind", support.KIND)

    status, out = _withdraw(fixture, capsys, *everything)
    assert status == 0
    lines = {line.split(":")[0]: line for line in out.splitlines()}
    assert support.OTHER in lines["withdrawn"] and support.FROM in lines["not withdrawn"]

    before = snapshot(fixture.case)
    status, out = _withdraw(fixture, capsys, *everything)
    assert status == 1
    assert out.count("not withdrawn:") == 2
    assert _withdraw(fixture, capsys, "--from", "REQ-NONE")[0] == 2
    options = ("--role", "Reviewer", "--reason", WRONG)
    assert run(capsys, "edge", "withdraw", "--case", str(fixture.case), *options)[0] == 2
    assert snapshot(fixture.case) == before


def test_edge_show_reports_the_affirmation_and_its_withdrawal(fixture, capsys) -> None:
    """edge show names who affirmed a link, and who withdrew it, when and why.

    Alice has affirmed a link. Bob withdraws it and commits. :cmd:`edge show` gives Alice
    as the author of the affirmation. Its withdrawal has the act, the role, the reason, and
    Bob as the author with his date. The text form holds the reason and both names. The
    other link has no withdrawal. After a new affirmation, the first link has none either.

    :verifies: SEG-SREQ-482
    :test-id: SEG-TS-626
    """
    assert _withdraw(fixture, capsys)[0] == 0
    support.commit(fixture.case, "withdraw REQ-B", committer=BOB, committed=moment(4))
    where = support.where(fixture).arguments()

    def rows() -> dict[str, dict]:
        _, out = run(capsys, "edge", "show", "--json", *where, "--kind", support.KIND)
        return {row["from"]: row for row in json.loads(out)["edges"]}

    shown = rows()
    row, withdrawal = shown[support.FROM], shown[support.FROM]["withdrawal"]
    assert support.person_is(row[support.KEY_PROVENANCE][support.KEY_AUTHOR], ALICE, moment(1))
    assert support.person_is(withdrawal[support.KEY_PROVENANCE][support.KEY_AUTHOR], BOB, moment(4))
    assert withdrawal["act"] == affirmed_edges.acts(fixture.case)[-1][0]
    assert (withdrawal["role"], withdrawal["reason"]) == ("Reviewer", WRONG)
    assert "withdrawal" not in shown[support.OTHER]
    _, text = run(capsys, "edge", "show", *where, *LINK)
    assert all(part in text for part in (WRONG, ALICE.name, BOB.name))

    support.affirm(fixture)
    assert "withdrawal" not in rows()[support.FROM]


def test_a_withdrawal_reads_no_source(fixture, capsys) -> None:
    """edge withdraw works for a link that the sources and the case no longer hold.

    REQ-B leaves the sources, and :cmd:`case sync` removes its link from the case.
    Then the folder of the sources is moved away. :cmd:`edge withdraw` for the link
    exits with status 0. The folder comes back with REQ-B, and the link is pending.

    :verifies: SEG-SREQ-483
    :test-id: SEG-TS-627
    """
    graph = fixture.root / "edges"
    kept = {path: path.read_text(encoding="utf-8") for path in graph.glob("*.toml")}
    for path, text in kept.items():
        path.write_text(
            "".join(line for line in text.splitlines(True) if '"REQ-B"' not in line),
            encoding="utf-8",
        )
    where = support.where(fixture).arguments()
    status, out = run(capsys, "case", "sync", *where)
    assert status == 0 and "removed: REQ-B -> REQ-A" in out, out
    for path, text in kept.items():
        path.write_text(text, encoding="utf-8")
    away = fixture.root.with_name("away")
    fixture.root.rename(away)

    status, out = _withdraw(fixture, capsys)

    assert status == 0, out
    away.rename(fixture.root)
    assert _states(fixture, capsys)[support.FROM] == "pending"


def test_proof_verify_reports_a_withdrawn_affirmation(tmp_path: Path, capsys) -> None:
    """The affirmations check fails when an affirmation was withdrawn after the proof.

    A package is made from a case with every link affirmed. The affirmation of one
    design edge is then withdrawn. :cmd:`proof verify` over the case exits with
    status 1. The check affirmations is failed, and its detail names the edge and the
    withdrawal.

    :verifies: SEG-SREQ-484
    :test-id: SEG-TS-628
    """
    sealed = seal(tmp_path, capsys)
    edge = read(sealed.package, "design_consistency_proof")["designEdges"][0]
    status, out = run(
        capsys,
        *("edge", "withdraw", *sealed.opened.args(), "--kind", edge["kind"]),
        *("--from", edge["from"], "--to", edge["to"], "--role", "fixture-reviewer"),
        *("--reason", WRONG),
    )
    assert status == 0, out

    status, report = verify_cli(capsys, sealed.opened, sealed.package, "--affirmations")

    assert status == 1
    assert cli_statuses(report)["affirmations"] == "failed"
    (detail,) = [c["detail"] for c in report["checks"] if c["name"] == "affirmations"]
    assert edge["from"] in detail and "withdrawn" in detail
