"""Verification suite for ``proof verify`` and the rules in a package.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirements named in its ``:verifies:`` markers. The tests
make packages with the command line, change copies of them by hand, and read the JSON
report of :cmd:`proof verify`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

import affirmed_edges
from affirmatrix.records import LinkState

from . import project_rules_support as support
from .evidence_support import OTHER_REVISION, recipe_digest
from .project_rules_support import CORE, LENIENT, STRICT, VERDICT
from .proof_verify_support import copy_package, edit, golden_copy, independent_root, read

no_rules_yet = pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="a case cannot name rules of its own"
)
not_in_the_package = pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="a package does not hold the rules"
)
MANIFEST, RECORD, REPORT = "evidence_manifest", "execution_coverage_record", "coverage_report"


def _statuses(answer: support.Answer) -> dict[str, str]:
    return {name: check["status"] for name, check in support.checks(answer).items()}


@no_rules_yet
def test_the_rules_of_the_package_judge_the_rebuilt_evidence(tmp_path: Path, capsys) -> None:
    """The verifier judges the rebuilt evidence with the rules in the package.

    The rules of a project accept a failed outcome, and the project makes a package. Then
    the case gets other rules, which block everything, or it names no rules at all. The
    package still passes the check of the rebuilt evidence and all other checks that
    :cmd:`proof verify` makes. If the rules in the package itself are replaced by rules that
    give other findings, the check of the rebuilt evidence fails.

    :verifies: SEG-SREQ-524
    :test-id: SEG-TS-720
    """
    opened = support.judged_case(tmp_path, capsys, failing=True)
    support.bring_rules(opened.case, LENIENT)
    package = support.generate(capsys, opened)

    support.bring_rules(opened.case, STRICT)
    under_other_rules = support.verify(capsys, opened, package)
    support.case_configuration.edit(opened.case, lambda project, _: project.pop(support.KEY))
    without_rules = support.verify(capsys, opened, package)
    for answer in (under_other_rules, without_rules):
        assert answer.status == 0, answer.text
        assert _statuses(answer)["rebuilt-evidence"] == "passed"

    changed = copy_package(package, tmp_path, "changed")
    (changed / VERDICT).write_text(STRICT, encoding="utf-8")
    answer = support.verify(capsys, opened, changed)
    assert _statuses(answer)["rebuilt-evidence"] == "failed"
    assert answer.status == 1


@not_in_the_package
@pytest.mark.parametrize(
    ("rules", "reason"),
    [
        pytest.param(LENIENT + "day(X+1) :- expiry(_, X), X < 3.\n", "X", id="calculation"),
        pytest.param(LENIENT + "#program later.\n", "#program", id="statement"),
        pytest.param('satisfied("A").\n', "blocks", id="no-blocks"),
        pytest.param(LENIENT + 'x :- lnik("A").\n', "lnik", id="unknown-name"),
        pytest.param(LENIENT + 'node("A", "B").\n', "node", id="input"),
        pytest.param(LENIENT + "stop :- not stop.\n", "answer", id="no-answer"),
    ],
)
def test_refused_rules_in_a_package_leave_its_evidence_unjudged(
    tmp_path: Path, capsys, rules: str, reason: str
) -> None:
    """The verifier says that it cannot judge the evidence if it refuses the rules of a package.

    The file ``verdict.lp`` in a copy of a package is replaced by rules that the satisfaction
    evaluator refuses, for example with a calculation or without a rule for ``blocks``.
    :cmd:`proof verify` reports the check of the rebuilt evidence as not judged, and the
    detail holds the reason. The command does not end with status 0.

    :verifies: SEG-SREQ-525
    :test-id: SEG-TS-721
    """
    opened = support.judged_case(tmp_path, capsys)
    package = support.generate(capsys, opened)
    assert (package / VERDICT).is_file()
    changed = copy_package(package, tmp_path, "refused")
    (changed / VERDICT).write_text(rules, encoding="utf-8")

    answer = support.verify(capsys, opened, changed)

    rebuilt = support.checks(answer)["rebuilt-evidence"]
    assert rebuilt["status"] == "not judged", answer.text
    assert reason in rebuilt["detail"]
    assert answer.status != 0


@no_rules_yet
def test_the_rebuilt_evidence_is_judged_with_the_recorded_states_of_the_edges(
    tmp_path: Path, capsys
) -> None:
    """The verifier takes the states of the design edges from the package.

    Nobody has affirmed the links from the implementations in a case, and the rules of the
    project give a note for each such link. After the package is made, a person affirms these
    links. The package still passes the check of the rebuilt evidence. In a copy of the
    package, the state of one link is changed from pending to active. The check of the
    rebuilt evidence fails for this copy.

    :verifies: SEG-SREQ-526
    :test-id: SEG-TS-722
    """
    opened = support.judged_case(tmp_path, capsys, unaffirmed="Implements")
    support.bring_rules(opened.case, LENIENT)
    package = support.generate(capsys, opened)
    act = ["--kind", "Implements", "--role", "reviewer", "--reason", "Read."]
    revision = ["--revision", OTHER_REVISION]
    affirmed = support.ask(capsys, "edge", "affirm", *opened.args(), *act, *revision)
    assert affirmed.status == 0
    affirmed_edges.commit_case(opened.case)

    answer = support.verify(capsys, opened, package)
    assert answer.status == 0, answer.text
    assert _statuses(answer)["rebuilt-evidence"] == "passed"

    def activate(manifest: dict) -> None:
        pending = [one for one in manifest["designEdgeStates"] if one["state"] == LinkState.PENDING]
        pending[0]["state"] = str(LinkState.ACTIVE)

    changed = copy_package(package, tmp_path, "changed")
    edit(changed, MANIFEST, activate)
    assert _statuses(support.verify(capsys, opened, changed))["rebuilt-evidence"] == "failed"


def _another_core(package: Path) -> None:
    (package / CORE).write_text("this text is no rule", encoding="utf-8")


def _one_more_comment(package: Path) -> None:
    path = package / VERDICT
    path.write_bytes(path.read_bytes() + b"% one more line\n")


def _without_rules(package: Path) -> None:
    """The package looks like one of an earlier version."""
    for file in (CORE, VERDICT):
        (package / file).unlink()
    edit(package, MANIFEST, lambda body: (body.pop("rules"), body.pop("designEdgeStates")))


@not_in_the_package
@pytest.mark.parametrize(
    "change",
    [
        pytest.param(_another_core, id="other-core"),
        pytest.param(_one_more_comment, id="one-more-comment"),
        pytest.param(_without_rules, id="rules-taken-out"),
    ],
)
def test_the_rules_in_a_package_count_for_its_snapshot_identifier(
    tmp_path: Path, capsys, change: Callable[[Path], None]
) -> None:
    """The check of the snapshot identifier fails if a file of rules in the package changed.

    A package passes each check that :cmd:`proof verify` makes. In a copy, the file
    ``core.lp`` holds another text, or ``verdict.lp`` has one more comment, or all that the
    package says about rules is taken out. The rebuilt evidence is still equal to the
    recorded one: the comment changes no finding, and nothing evaluates ``core.lp``. But the
    check of the snapshot identifier fails, and the command ends with status 1.

    :verifies: SEG-SREQ-527
    :test-id: SEG-TS-723
    """
    opened = support.judged_case(tmp_path, capsys)
    package = support.generate(capsys, opened)
    assert set(support.sources(package)) == {CORE, VERDICT}
    good = support.verify(capsys, opened, package)
    assert good.status == 0, good.text

    changed = copy_package(package, tmp_path, "changed")
    change(changed)
    answer = support.verify(capsys, opened, changed)

    found = _statuses(answer)
    assert found["rebuilt-evidence"] == "passed", answer.text
    assert found["snapshot-id"] == "failed"
    assert answer.status == 1


@not_in_the_package
def test_the_verifier_states_whose_rules_a_package_holds(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """The verifier compares each file of rules with those of affirmatrix and of the case.

    :cmd:`proof verify` gives one statement for each file of rules in a package:

    - Both files are the rules of affirmatrix, for a package without rules of a project.
    - ``verdict.lp`` holds the rules of the case, for a package of a project with rules.
    - It holds the rules of both, if the project uses a copy of the rules of affirmatrix.
    - It holds neither, if the case has other rules now, or if nobody gives the case.
    - ``core.lp`` holds neither, if it was changed by hand.

    The statement does not read what the package says about itself, and it fails no check.
    The text report names the file and the answer in one line. For a package of an earlier
    version, there is no statement.

    :verifies: SEG-SREQ-528
    :test-id: SEG-TS-724
    """
    opened = support.judged_case(tmp_path, capsys)

    def stated(package: Path) -> tuple[set[str], set[str]]:
        answer = support.verify(capsys, opened, package)
        assert answer.status == 0, answer.text
        equal = support.equal_rules(answer)
        assert set(equal) == {CORE, VERDICT}
        return equal[CORE], equal[VERDICT]

    plain = support.generate(capsys, opened)
    assert stated(plain) == ({"affirmatrix"}, {"affirmatrix"})

    support.bring_rules(opened.case, support.rules_of_affirmatrix())
    assert stated(plain) == ({"affirmatrix"}, {"affirmatrix", "case"})

    support.bring_rules(opened.case, LENIENT)
    own = support.generate(capsys, opened)
    assert stated(own) == ({"affirmatrix"}, {"case"})
    text = support.ask(capsys, "proof", "verify", *opened.args(), str(own)).out
    (line,) = [line for line in text.splitlines() if VERDICT in line]
    assert "case" in line

    support.bring_rules(opened.case, STRICT)
    assert stated(own) == ({"affirmatrix"}, set())
    text = support.ask(capsys, "proof", "verify", *opened.args(), str(own)).out
    (line,) = [line for line in text.splitlines() if VERDICT in line]
    assert "neither" in line

    changed = copy_package(own, tmp_path, "changed")
    (changed / CORE).write_text("% other rules\n", encoding="utf-8")
    edit(changed, MANIFEST, _claim("affirmatrix"))
    equal = support.equal_rules(support.verify(capsys, opened, changed))
    assert equal == {CORE: set(), VERDICT: set()}

    assert support.equal_rules(support.verify(capsys, opened, golden_copy(tmp_path))) == {}

    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    alone = support.ask(capsys, "proof", "verify", "--json", str(own))
    assert alone.status == 0, alone.text
    assert support.equal_rules(alone) == {CORE: {"affirmatrix"}, VERDICT: set()}


def _claim(source: str) -> Callable[[dict], None]:
    """A change of the manifest: ``verdict.lp`` holds the rules of ``source``."""

    def change(manifest: dict) -> None:
        for entry in manifest["rules"]:
            if entry["file"] == VERDICT:
                entry["source"] = source

    return change


def _hide_a_skip(package: Path) -> None:
    edit(package, REPORT, lambda body: body["skippedOutcomes"].pop())


def _change_a_revision(package: Path) -> None:
    edit(package, RECORD, lambda body: body["outcomes"][0].update(revision=OTHER_REVISION))


def _add_a_member(package: Path) -> None:
    edit(package, MANIFEST, lambda body: body["memberScope"].append("SREQ-STRANGER"))


def _add_an_unready_edge(package: Path) -> None:
    edge = read(package, "design_consistency_proof")["designEdges"][0]
    entry = {key: edge[key] for key in ("from", "to", "kind")} | {"state": "pending"}
    edit(package, REPORT, lambda body: body["unreadyEdges"].append(entry))


@not_in_the_package
@pytest.mark.parametrize(
    ("change", "check"),
    [
        pytest.param(_hide_a_skip, "agreement", id="skipped-outcomes"),
        pytest.param(_change_a_revision, "agreement", id="revision"),
        pytest.param(_add_a_member, "agreement", id="member-scope"),
        pytest.param(_add_an_unready_edge, "unblocked", id="unready-edge"),
    ],
)
def test_a_false_claim_about_the_rules_switches_off_no_check(
    tmp_path: Path, capsys, change: Callable[[Path], None], check: str
) -> None:
    """A package with the rules of affirmatrix gets all checks, whatever it says about them.

    The rules of affirmatrix judged a package. In a copy, the manifest says that these are
    the rules of the case. This copy passes all checks of the package, because its rules
    are visibly those of affirmatrix. Then the copy gets one more fault: a skipped outcome is
    not listed, an outcome has another revision, the scope has one member too much, or the
    report lists an edge that is not ready. :cmd:`proof verify` fails the check that finds
    this fault, and ends with status 1.

    :verifies: SEG-SREQ-239
    :verifies: SEG-SREQ-265
    :verifies: SEG-SREQ-267
    :verifies: SEG-SREQ-268
    :test-id: SEG-TS-725
    """
    opened = support.judged_case(tmp_path, capsys)
    package = copy_package(support.generate(capsys, opened), tmp_path, "claims")
    assert support.sources(package)[VERDICT] == "affirmatrix"

    def verified() -> support.Answer:
        return support.ask(capsys, "proof", "verify", "--json", *opened.args(), str(package))

    edit(package, MANIFEST, _claim("case"))
    assert support.sources(package)[VERDICT] == "case"
    claimed = verified()
    assert claimed.status == 0, claimed.text

    change(package)
    answer = verified()
    assert _statuses(answer)[check] == "failed", answer.text
    assert answer.status == 1


def test_a_package_of_an_earlier_version_is_verified_as_before(tmp_path: Path, capsys) -> None:
    """A package without rules is judged by the rules of affirmatrix, also in a case with others.

    An earlier version of affirmatrix made a package. It holds no rules, no states of edges
    and no digest of a run bundle. The test adds the digest of the run bundle to it. With the
    run bundle, the package passes the check of the rebuilt evidence and the check of its
    snapshot identifier. If a skipped outcome is taken out of its report, the check of the
    agreement and the check of the rebuilt evidence fail.

    :verifies: SEG-SREQ-245
    :verifies: SEG-SREQ-246
    :test-id: SEG-TS-726
    """
    opened = support.judged_case(tmp_path, capsys)
    package = golden_copy(tmp_path)
    assert "rules" not in json.dumps(read(package, MANIFEST))
    assert independent_root(package) == read(package, "design_consistency_proof")["root"]
    digest = f"sha256:{recipe_digest(opened.bundles[0])}"
    edit(package, MANIFEST, lambda body: body.update(runBundles=[digest]))

    answer = support.verify(capsys, opened, package)
    found = _statuses(answer)
    assert (found["rebuilt-evidence"], found["snapshot-id"]) == ("passed", "passed"), answer.text
    assert answer.status == 0

    _hide_a_skip(package)
    found = _statuses(support.verify(capsys, opened, package))
    assert (found["agreement"], found["rebuilt-evidence"]) == ("failed", "failed")
