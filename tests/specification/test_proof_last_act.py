"""Verification suite for the last act of affirmation that a proof names.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

The case and its package are the ones of the golden evidence. The acts are read
without affirmatrix.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import affirmed_edges

from . import extraction_support as base
from .evidence_support import affirm_design, copy_bundle, run, scope_args, session, snapshot
from .proof_verify_support import (
    REVISION,
    case_copy,
    cli_statuses,
    copy_package,
    edit,
    generate_more,
    read,
    seal,
    show_cli,
    verify_cli,
)

pytestmark = base.requires_git

_REVIEW = ("--role", "fixture-reviewer", "--reason", "again", "--revision", REVISION)


def _last_act(case_root: Path) -> str:
    return affirmed_edges.acts(case_root)[-1][0]


def test_a_package_names_the_last_act_beside_the_design_root(tmp_path: Path, capsys) -> None:
    """The manifest names the last act, and the design root does not depend on it.

    A package is made from a case with three acts. Its evidence manifest names the third
    act, and :cmd:`proof show` reports it. One more act affirms a changed set of links,
    and the case is committed. A second package over the same scope and revision names
    the new act. The design roots of both packages are equal.

    :verifies: SEG-SREQ-472
    :verifies: SEG-SREQ-475
    :test-id: SEG-TS-618
    """
    sealed = seal(tmp_path, capsys)
    first = _last_act(sealed.case)
    assert read(sealed.package, "evidence_manifest")["lastAct"] == first
    assert show_cli(capsys, sealed.opened, sealed.package)[1]["lastAct"] == first

    _affirm_again(sealed.case)
    second = _last_act(sealed.case)
    later = generate_more(sealed, capsys, "2031-01-01T00:00:00+00:00")

    assert second != first
    assert read(later, "evidence_manifest")["lastAct"] == second
    roots = [read(one, "design_consistency_proof")["root"] for one in (sealed.package, later)]
    assert roots[0] == roots[1]


def _affirm_again(case_root: Path) -> None:
    """Add one act behind the last one, with the affirmations of the last one, and commit."""
    name, act = affirmed_edges.acts(case_root)[-1]
    act["seg:previousAct"] = name
    payload = json.dumps(act, indent=2).encode("utf-8")
    path = case_root / "acts" / f"{hashlib.sha256(payload).hexdigest()}.jsonld"
    path.write_bytes(payload)
    affirmed_edges.commit_case(case_root)


@pytest.mark.parametrize("state", ["no repository", "no commit", "not in the last commit"])
def test_the_proof_verbs_refuse_an_act_that_no_commit_holds(
    state: str, tmp_path: Path, capsys
) -> None:
    """Proof check and proof generate refuse a case with an act that is not committed.

    Every link of a case is affirmed. The case is no repository, or it is a repository
    without a commit, or its last commit does not hold the last act. :cmd:`proof check`
    and :cmd:`proof generate` exit with status 2. For a repository, the output names the
    file of the act. No package is written. After a commit, :cmd:`proof check` exits
    with status 0.

    :verifies: SEG-SREQ-473
    :test-id: SEG-TS-619
    """
    opened = session(tmp_path, [copy_bundle(tmp_path)], capsys)
    affirm_design(opened, capsys)
    last = f"acts/{_last_act(opened.case)}.jsonld"
    if state == "not in the last commit":
        base.git(opened.case, "rm", "-q", "--cached", last)
        base.git(
            opened.case, "-c", "user.name=T", "-c", "user.email=t@example.invalid",
            "commit", "-q", "-m", "without the last act",
        )  # fmt: skip
    else:
        (opened.case / ".git").rename(tmp_path / "removed")
        if state == "no commit":
            base.git(opened.case, "init", "-q")
    command = [*opened.evidence_args(), *scope_args(), "--revision", REVISION]
    before = snapshot(opened.case)

    for verb in ("check", "generate"):
        status, out = run(capsys, "proof", verb, *command)
        assert status == 2, out
        assert "affirmation" in out
        assert (last in out) is (state != "no repository")
    assert snapshot(opened.case) == before
    affirmed_edges.commit_case(opened.case)
    assert run(capsys, "proof", "check", *command)[0] == 0


def test_proof_verify_looks_for_the_last_act_in_the_chain(tmp_path: Path, capsys) -> None:
    """The affirmations check fails when the chain of the case does not hold the named act.

    A package names the last act of its case. :cmd:`proof verify` over the case gives
    the check affirmations as passed, also after a later act. Over a copy of the case in
    which the reason of the first act was changed and all acts were chained again, it
    gives the check as failed and names the act. A copy of the package without the name
    of an act passes over the changed case too.

    :verifies: SEG-SREQ-474
    :test-id: SEG-TS-620
    """
    sealed = seal(tmp_path, capsys)
    named = _last_act(sealed.case)
    status, report = verify_cli(capsys, sealed.opened, sealed.package, "--affirmations")
    assert cli_statuses(report)["affirmations"] == "passed"
    _affirm_again(sealed.case)
    status, report = verify_cli(capsys, sealed.opened, sealed.package, "--affirmations")
    assert cli_statuses(report)["affirmations"] == "passed"

    changed = case_copy(sealed, tmp_path, "changed", lambda kept: list(reversed(kept)))
    status, report = verify_cli(capsys, changed, sealed.package, "--affirmations")
    assert status == 1
    assert cli_statuses(report)["affirmations"] == "failed"
    (detail,) = [c["detail"] for c in report["checks"] if c["name"] == "affirmations"]
    assert named in detail

    older = copy_package(sealed.package, tmp_path, "older")
    edit(older, "evidence_manifest", lambda body: body.pop("lastAct"))
    status, report = verify_cli(capsys, changed, older, "--affirmations")
    assert cli_statuses(report)["affirmations"] == "passed"
