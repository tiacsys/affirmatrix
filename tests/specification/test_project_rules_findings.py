"""Verification suite for what a report and a package say when a project brings its rules.

Each function below realizes one test specification (``SEG-TS-nnn``) and demonstrates the
software requirements named in its ``:verifies:`` markers. A project decides what blocks. But
it cannot say something false with the words of affirmatrix, and it cannot hide evidence.

One name is fixed here, because a test needs it: the field ``inactiveDesignEdges`` in the
JSON of :cmd:`proof show`. It is a list with one entry
``{"from": ..., "to": ..., "kind": ..., "state": ...}`` for each design edge that is not
active. For a package without states, the list is empty.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest

import affirmed_edges
from affirmatrix import satisfaction
from affirmatrix.gates import Condition
from affirmatrix.records import LinkState, TestResult

from . import project_rules_support as support
from . import rules_support as built
from .evidence_support import OTHER_REVISION, REVISION, copy_bundle, session
from .heater_support import git
from .project_rules_support import LENIENT, RULES_FILE
from .proof_verify_support import copy_package, edit, golden_copy, read

MANIFEST, RECORD, REPORT = "evidence_manifest", "execution_coverage_record", "coverage_report"

# ── Reasons that state a fact ────────────────────────────────────────────────

OUTCOME = "SREQ-1/outcome"
TODAY = built.EVALUATION_DATE


def _graph(result: TestResult = TestResult.PASSED, **options):
    """A requirement with a test, code and one outcome, and what the options say."""
    nodes, links = built.covered("SREQ-1", result)
    if revision := options.get("revision"):
        nodes = [one for one in nodes if one.local_id != OUTCOME]
        nodes.append(built.outcome(OUTCOME, result, revision))
    if days := options.get("waiver"):
        nodes.append(built.waiver("WVR-1", TODAY + timedelta(days=days)))
        links.append(built.link("Excuses", "WVR-1", OUTCOME))
    if options.get("no_witness"):
        links = [one for one in links if one.kind != "Witnesses"]
    if options.get("no_code"):
        nodes = [one for one in nodes if one.kind != "Implementation"]
    if options.get("witness_of_a_test"):
        links = [one for one in links if one.kind != "Witnesses"]
        links.append(built.link("Witnesses", OUTCOME, "SREQ-1/spec"))
    if state := options.get("verifies"):
        links = built.in_state(links, "Verifies", "SREQ-1", state)
    if state := options.get("confirms"):
        links = built.in_state(links, "Confirms", "SREQ-1/spec", state)
    return built.build(nodes, links)


def _link(kind: str) -> str:
    ends = {"Verifies": ("SREQ-1/spec", "SREQ-1"), "Confirms": (OUTCOME, "SREQ-1/spec")}[kind]
    return f'link("{ends[0]}", "{kind}", "{ends[1]}")'


FAILED, ERROR = TestResult.FAILED, TestResult.ERROR
ITEM = f'"{OUTCOME}"'

#: The reason, the item of the finding, and a graph for which the reason is true.
TRUE = {
    "link-pending": (
        Condition.UNREADY_EDGE, _link("Verifies"), {"verifies": LinkState.PENDING},
    ),
    "link-outdated": (
        Condition.UNREADY_EDGE, _link("Verifies"), {"verifies": LinkState.DIRECTLY_OUTDATED},
    ),
    "no-requirement": (Condition.EMPTY_DESIGN_SET, "scope", None),
    "failed": (Condition.UNWAIVED_FAILING_OUTCOME, ITEM, {"result": FAILED}),
    "error": (Condition.UNWAIVED_FAILING_OUTCOME, ITEM, {"result": ERROR}),
    "waiver-expired": (
        Condition.UNWAIVED_FAILING_OUTCOME, ITEM, {"result": FAILED, "waiver": -1},
    ),
    "waiver-valid": (
        Condition.EXCUSED_FAILING_OUTCOME, ITEM, {"result": FAILED, "waiver": 1},
    ),
    "no-witness": (Condition.DISCARDED_OUTCOME, ITEM, {"no_witness": True}),
    "code-absent": (Condition.DISCARDED_OUTCOME, ITEM, {"no_code": True}),
    "witness-of-a-test": (Condition.DISCARDED_OUTCOME, ITEM, {"witness_of_a_test": True}),
    "skipped": (Condition.SKIPPED_OUTCOME, ITEM, {"result": TestResult.SKIPPED}),
    "other-revision": (Condition.STALE_OUTCOME, ITEM, {"revision": "another"}),
}  # fmt: skip

#: The same, for which the reason is false.
FALSE = {
    "link-active": (Condition.UNREADY_EDGE, _link("Verifies"), {}),
    "link-that-nobody-affirms": (
        Condition.UNREADY_EDGE, _link("Confirms"), {"confirms": LinkState.PENDING},
    ),
    "one-requirement": (Condition.EMPTY_DESIGN_SET, "scope", {}),
    "passed-as-failing": (Condition.UNWAIVED_FAILING_OUTCOME, ITEM, {}),
    "skipped-as-failing": (
        Condition.UNWAIVED_FAILING_OUTCOME, ITEM, {"result": TestResult.SKIPPED},
    ),
    "waiver-valid": (
        Condition.UNWAIVED_FAILING_OUTCOME, ITEM, {"result": FAILED, "waiver": 1},
    ),
    "passed-with-a-waiver": (Condition.EXCUSED_FAILING_OUTCOME, ITEM, {"waiver": 1}),
    "waiver-expired": (
        Condition.EXCUSED_FAILING_OUTCOME, ITEM, {"result": FAILED, "waiver": -1},
    ),
    "complete": (Condition.DISCARDED_OUTCOME, ITEM, {}),
    "passed-as-skipped": (Condition.SKIPPED_OUTCOME, ITEM, {}),
    "failed-as-skipped": (Condition.SKIPPED_OUTCOME, ITEM, {"result": FAILED}),
    "current-revision": (Condition.STALE_OUTCOME, ITEM, {}),
    "failed-as-other-revision": (Condition.STALE_OUTCOME, ITEM, {"result": FAILED}),
}  # fmt: skip


def _judge(entry: str, reason: Condition, item: str, world: dict | None):
    """The report of the gate for rules with exactly one finding."""
    graph = built.build([built.implementation("CODE-1")]) if world is None else _graph(**world)
    rules = [
        'satisfied(Item) :- node(Item, "Requirement").',
        'blocks(scope, "never") :- node("no such item", _).',
        f'{entry}({item}, "{reason}").',
    ]
    return built.gate(graph, rules="\n".join(rules))


@pytest.mark.parametrize("entry", ["blocks", "note"])
@pytest.mark.parametrize(("reason", "item", "world"), TRUE.values(), ids=TRUE)
def test_a_project_can_use_a_true_reason_of_affirmatrix(
    entry: str, reason: Condition, item: str, world: dict | None
) -> None:
    """The gate reports a finding that states a true fact, and the project decides if it blocks.

    The rules of a project give one finding with ``blocks`` or with ``note``. Its reason is one
    of the seven conditions of affirmatrix that state a fact, and the fact is true: a link is
    not active, there is no requirement, an outcome failed without a valid waiver or with
    one, it is incomplete, it was skipped, or it has another revision. The report holds
    exactly this finding. It blocks only for ``blocks``.

    :verifies: SEG-SREQ-554
    :verifies: SEG-SREQ-517
    :test-id: SEG-TS-764
    """
    report = _judge(entry, reason, item, world)

    found = built.blocking(report) if entry == "blocks" else built.informing(report)
    assert [condition for condition, _ in found] == [reason]
    assert len(report.diagnostics) == 1
    assert report.blocked == (entry == "blocks")


@pytest.mark.parametrize("entry", ["blocks", "note"])
@pytest.mark.parametrize(("reason", "item", "world"), FALSE.values(), ids=FALSE)
def test_a_finding_that_states_a_false_fact_is_refused(
    entry: str, reason: Condition, item: str, world: dict
) -> None:
    """The gate gives no report if a finding states a fact that is not true for its item.

    The rules of a project give one finding with one of the seven reasons that state a fact,
    and the fact is false. For example, the outcome has the current revision, it passed, its
    waiver is valid or expired, the link is active, or a requirement exists. The gate refuses
    the rules with an error. The message holds the item and the reason.

    :verifies: SEG-SREQ-554
    :test-id: SEG-TS-765
    """
    with pytest.raises(satisfaction.RulesError) as refused:
        _judge(entry, reason, item, world)

    message = str(refused.value)
    assert str(reason) in message or repr(str(reason)) in message
    for name in re.findall(r'"([^"]+)"', item) or ["scope"]:
        assert name in message


def test_a_project_can_judge_the_coverage_in_its_own_way() -> None:
    """The reason for incomplete coverage is a judgement, and the gate accepts it as it is.

    The rules of a project say that the coverage of a requirement is incomplete. For the
    rules of affirmatrix, this requirement is satisfied. The gate reports the finding.

    :verifies: SEG-SREQ-554
    :test-id: SEG-TS-766
    """
    report = _judge("blocks", Condition.COVERAGE_GAP, '"SREQ-1"', {})

    assert built.blocking(report) == [(Condition.COVERAGE_GAP, "SREQ-1")]


# ── No outcome is lost ───────────────────────────────────────────────────────


@pytest.mark.parametrize("verb", ["check", "generate"])
def test_a_false_note_cannot_hide_a_failed_outcome(tmp_path: Path, capsys, verb: str) -> None:
    """A project cannot take a failed outcome out of a package with a false note.

    One test of a case failed at the current revision. The rules of the project give a note
    that this outcome has another revision than the current one. An outcome with a true note
    of this kind is not in the package. :cmd:`proof check` and :cmd:`proof generate` refuse the
    rules with status 2, name the outcome and the reason, and make no package.

    :verifies: SEG-SREQ-554
    :verifies: SEG-SREQ-555
    :test-id: SEG-TS-767
    """
    opened = support.judged_case(tmp_path, capsys, failing=True)
    old = f'note(Outcome, "{support.ACCEPTED_FAILURE}")'
    assert old in LENIENT
    support.bring_rules(
        opened.case, LENIENT.replace(old, f'note(Outcome, "{Condition.STALE_OUTCOME}")')
    )

    answer = support.judge(capsys, opened, verb)

    assert answer.status == 2, answer.text
    assert str(Condition.STALE_OUTCOME) in answer.text
    assert "detects_corruption" in answer.text.lower()
    assert support.packages(opened.case) == []


@pytest.mark.parametrize("noted", [False, True], ids=["without-a-note", "with-a-note"])
def test_every_outcome_is_in_the_record_or_named_as_stale(
    tmp_path: Path, capsys, noted: bool
) -> None:
    """The record holds each outcome of the scope, unless the report names it as stale.

    The run of a case used another revision than the current one, and one outcome failed. The
    rules of the project accept outcomes of other revisions. If they give no note, the record
    of the package holds every outcome with the revision of the run, also the failed one. If
    they give the note of affirmatrix for such outcomes, the report names each one as stale,
    and the record holds none. Both packages pass :cmd:`proof verify` with the run bundle.

    :verifies: SEG-SREQ-555
    :test-id: SEG-TS-768
    """
    opened = support.judged_case(tmp_path, capsys, failing=True)
    stale = (
        f'note(Outcome, "{Condition.STALE_OUTCOME}") :-\n'
        "    revision(Outcome, Used), current_revision(Now), Used != Now.\n"
    )
    support.bring_rules(opened.case, LENIENT + (stale if noted else ""))
    answer = support.judge(capsys, opened, "generate", "--revision", OTHER_REVISION)
    assert answer.status == 0, answer.text
    (package,) = support.packages(opened.case)

    held = {one["id"]: one for one in read(package, RECORD)["outcomes"]}
    named = read(package, REPORT)["staleOutcomes"]
    scope = {one for one in read(package, MANIFEST)["memberScope"] if one in {*held, *named}}
    assert len(scope) > 1
    if noted:
        assert (held, set(named)) == ({}, scope)
    else:
        assert (set(held), named) == (scope, [])
        assert {one["revision"] for one in held.values()} == {REVISION}
        assert "failed" in {one["result"] for one in held.values()}
    verified = support.verify(capsys, opened, package)
    assert verified.status == 0, verified.text


# ── The states of the design edges in a package ──────────────────────────────


def _label(edge: dict) -> str:
    return f"{edge['from']} -> {edge['to']} ({edge['kind']})"


def _accepting_package(tmp_path: Path, capsys):
    """A package with links that are not active, which the rules of its project accept."""
    opened = support.judged_case(tmp_path, capsys, unaffirmed="Implements")
    support.bring_rules(opened.case, LENIENT)
    package = support.generate(capsys, opened)
    states = read(package, MANIFEST)["designEdgeStates"]
    accepted = [one for one in states if one["state"] != LinkState.ACTIVE]
    active = [one for one in states if one["state"] == LinkState.ACTIVE]
    assert active and accepted
    return package, active, accepted


def _alone(capsys, package: Path) -> support.Answer:
    """Verify a package as a person does who has only the package."""
    return support.ask(capsys, "proof", "verify", "--json", str(package))


def test_a_link_that_a_project_accepted_is_named_without_the_case(tmp_path: Path, capsys) -> None:
    """The verifier names each accepted link that is not active, also with only the package.

    The rules of a project accept links that nobody has affirmed. :cmd:`proof verify` gets only
    the package, without the case. The check for findings that block passes, and the command
    ends with status 0. The detail of this check names each edge that is not active, with its
    state, and no active edge.

    :verifies: SEG-SREQ-530
    :test-id: SEG-TS-769
    """
    package, active, accepted = _accepting_package(tmp_path, capsys)

    answer = _alone(capsys, copy_package(package, tmp_path, "received"))

    assert answer.status == 0, answer.text
    found = support.checks(answer)["unblocked"]
    assert found["status"] == "passed"
    for one in accepted:
        assert re.search(rf"{re.escape(_label(one))}[^;]*\b{one['state']}\b", found["detail"])
    assert not [one for one in active if _label(one) in found["detail"]]


@pytest.mark.parametrize("claim", ["affirmatrix", "case"])
def test_the_rules_of_affirmatrix_accept_no_edge_that_is_not_active(
    tmp_path: Path, capsys, claim: str
) -> None:
    """A package that the rules of affirmatrix judged fails with an edge that is not active.

    The rules of affirmatrix judged a package, and all its edges are active. In a copy, the
    manifest says that one edge is pending. The manifest names the rules as those of
    affirmatrix, or as rules of the case, which is false. :cmd:`proof verify` gets only the
    package. The check for findings that block fails and names the edge and its state, and the
    command ends with status 1.

    :verifies: SEG-SREQ-556
    :test-id: SEG-TS-770
    """
    opened = support.judged_case(tmp_path, capsys)
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")
    assert _alone(capsys, package).status == 0
    edge = read(package, MANIFEST)["designEdgeStates"][0]

    def change(manifest: dict) -> None:
        manifest["designEdgeStates"][0]["state"] = "pending"
        for entry in manifest["rules"]:
            if entry["file"] == support.VERDICT:
                entry["source"] = claim

    edit(package, MANIFEST, change)

    answer = _alone(capsys, package)
    found = support.checks(answer)["unblocked"]
    assert found["status"] == "failed", answer.text
    assert re.search(rf"{re.escape(_label(edge))}[^;]*\bpending\b", found["detail"])
    assert answer.status == 1


def _drop(states: list[dict]) -> dict:
    return states.pop(0)


def _repeat(states: list[dict]) -> dict:
    states.append({**states[0], "state": "transitivelySuspect"})
    return states[0]


def _invent(states: list[dict]) -> dict:
    states.append({**states[0], "to": "SD-REQ-999"})
    return states[-1]


def _turn(states: list[dict]) -> dict:
    first = states[0]
    first["from"], first["to"] = first["to"], first["from"]
    return first


@pytest.mark.parametrize("own", [False, True], ids=["rules-of-affirmatrix", "rules-of-the-case"])
@pytest.mark.parametrize("change", [_drop, _repeat, _invent, _turn])
def test_a_package_records_one_state_for_each_design_edge(
    tmp_path: Path, capsys, change: Callable[[list[dict]], dict], own: bool
) -> None:
    """The verifier finds an edge with no state, with two states, or that is no design edge.

    A package passes with only the package given. In a copy, the list of states in the
    manifest lacks one design edge, gives one edge a second state, holds an edge that is not
    in the design set, or has the two ends of an edge exchanged. :cmd:`proof verify` gets only
    this copy. The check of the agreement fails and names the edge, and the command ends with
    status 1. The rules of affirmatrix or rules of the case judged the package.

    :verifies: SEG-SREQ-557
    :test-id: SEG-TS-771
    """
    opened = support.judged_case(tmp_path, capsys)
    if own:
        support.bring_rules(opened.case, LENIENT)
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")
    good = _alone(capsys, package)
    assert (good.status, support.checks(good)["agreement"]["status"]) == (0, "passed")

    changed: list[dict] = []
    edit(package, MANIFEST, lambda body: changed.append(change(body["designEdgeStates"])))

    answer = _alone(capsys, package)
    found = support.checks(answer)["agreement"]
    assert found["status"] == "failed", answer.text
    assert _label(changed[0]) in found["detail"]
    assert answer.status == 1


def test_a_package_with_rules_and_without_states_does_not_pass(tmp_path: Path, capsys) -> None:
    """A package that holds its rules and no states of the design edges does not pass.

    Nobody can judge such a package again. In a copy of a package, the manifest has no list
    of states, or an empty one. :cmd:`proof verify` with only this copy does not end with
    status 0. A package of an earlier version, without rules and without states, passes.

    :verifies: SEG-SREQ-557
    :test-id: SEG-TS-772
    """
    opened = support.judged_case(tmp_path, capsys)
    package = support.generate(capsys, opened)
    for label, change in (
        ("absent", lambda body: body.pop("designEdgeStates")),
        ("empty", lambda body: body.update(designEdgeStates=[])),
    ):
        changed = copy_package(package, tmp_path, label)
        edit(changed, MANIFEST, change)
        assert _alone(capsys, changed).status in (1, 2), label
    assert _alone(capsys, golden_copy(tmp_path)).status == 0


def test_proof_show_reports_the_design_edges_that_are_not_active(tmp_path: Path, capsys) -> None:
    """Proof show names each design edge of a package that is not active, with its state.

    The rules of a project accept links that nobody has affirmed. The JSON report of
    :cmd:`proof show` lists exactly the edges of the package that are not active, with their
    states. The text report has one line for each of them and none for an active edge. For
    a package with only active edges, the list is empty. A package of an earlier version
    records no states, so the JSON report has ``null`` and the text says "not recorded".

    :verifies: SEG-SREQ-558
    :test-id: SEG-TS-773
    """
    package, active, accepted = _accepting_package(tmp_path, capsys)

    def shown(one: Path) -> tuple[list[dict] | None, list[str]]:
        document = support.ask(capsys, "proof", "show", "--json", str(one)).document
        text = support.ask(capsys, "proof", "show", str(one)).out
        return document.get("inactiveDesignEdges"), text.splitlines()

    listed, lines = shown(package)
    assert listed is not None, "the report names no design edge"
    assert sorted(listed, key=_label) == sorted(accepted, key=_label)
    for one in accepted:
        (line,) = [line for line in lines if _label(one) in line and one["state"] in line]
        assert LinkState.ACTIVE not in line.split()
    quiet = [one for one in active if any(_label(one) in line for line in lines)]
    assert quiet == []

    (tmp_path / "active").mkdir()
    opened = support.judged_case(tmp_path / "active", capsys)
    assert shown(support.generate(capsys, opened))[0] == []
    listed, lines = shown(golden_copy(tmp_path))
    assert listed is None
    assert "design edges not active: not recorded" in lines


# ── What a commit holds ──────────────────────────────────────────────────────


@pytest.mark.parametrize("verb", ["check", "generate"])
def test_an_act_that_git_shows_in_the_place_of_another_is_not_committed(
    tmp_path: Path, capsys, verb: str
) -> None:
    """The proof commands refuse an act that a commit holds only with a replacement of git.

    The last commit of a case does not hold the last act. A second commit holds it, and
    ``git replace`` makes git show this commit in the place of the last one. :cmd:`proof check`
    and :cmd:`proof generate` end with status 2 and name the file of the act. No package is
    made. After a commit of everything, :cmd:`proof check` ends with status 0.

    :verifies: SEG-SREQ-473
    :test-id: SEG-TS-774
    """
    opened = support.judged_case(tmp_path, capsys)
    complete = git(opened.case, "rev-parse", "HEAD")
    last = f"acts/{affirmed_edges.acts(opened.case)[-1][0]}.jsonld"
    git(opened.case, "rm", "--quiet", "--cached", last)
    git(opened.case, "commit", "--quiet", "--message", "Without the last act")
    lacking = git(opened.case, "rev-parse", "HEAD")
    git(opened.case, "replace", lacking, complete)

    answer = support.judge(capsys, opened, verb)

    assert answer.status == 2, answer.text
    assert last in answer.text
    assert support.packages(opened.case) == []
    git(opened.case, "replace", "--delete", lacking)
    affirmed_edges.commit_case(opened.case)
    assert support.judge(capsys, opened, "check").status == 0


def test_a_removed_key_is_found_in_the_commit_of_an_enclosing_repository(
    tmp_path: Path, capsys
) -> None:
    """Proof check asks the enclosing repository which rules the last commit of a case names.

    A case without affirmations is a folder in the repository of a project. The last commit of
    this repository names the rules of the case. Somebody takes the key away, and does not
    commit this. The rules of affirmatrix judge now. :cmd:`proof check` gives their verdict,
    and names the file of the commit on the error output. After a commit, the verdict is the
    same, and the error output is empty.

    :verifies: SEG-SREQ-519
    :test-id: SEG-TS-775
    """
    opened = session(tmp_path, [copy_bundle(tmp_path, "first")], capsys)
    assert support.ask(capsys, "case", "sync", *opened.args()).status == 0
    support.write_rules(opened.case, LENIENT)
    support.name_rules(opened.case, RULES_FILE)
    git(tmp_path, "init", "--quiet")

    def commit() -> None:
        git(tmp_path, "add", "--all", opened.case.name)
        git(tmp_path, "commit", "--quiet", "--message", "The case")

    commit()
    assert not (opened.case / ".git").exists()
    support.case_configuration.edit(opened.case, lambda project, _: project.pop(support.KEY))

    draft = support.judge(capsys, opened, "check", "--json")
    assert draft.status == 1, draft.text
    judged = {condition for _, condition, _ in support.findings(draft.document)}
    assert Condition.UNREADY_EDGE in judged and support.JUDGED not in judged
    assert RULES_FILE in draft.err

    commit()
    committed = support.judge(capsys, opened, "check", "--json")
    assert (committed.document, committed.err) == (draft.document, "")
