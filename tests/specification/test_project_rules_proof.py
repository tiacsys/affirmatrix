"""Verification suite for the proof commands with the rules that a project brings.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The tests call the
command line, as a person would, on the case of the frozen evidence. They read the
reports and the files of the packages.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import affirmed_edges
from affirmatrix import satisfaction
from affirmatrix.gates import Condition
from affirmatrix.records import LinkState, TestResult

from . import project_rules_support as support
from . import rules_support
from .evidence_support import OTHER_REVISION
from .heater_support import git
from .project_rules_support import CORE, LENIENT, RULES_FILE, STRICT, VERDICT
from .proof_verify_support import DOCUMENTS, golden_copy, independent_root, read

ACCEPTED = [
    pytest.param({"failing": True}, support.ACCEPTED_FAILURE, id="failing-outcome"),
    pytest.param({"unaffirmed": "Implements"}, support.ACCEPTED_LINK, id="link-not-active"),
]


# ── The rules of the case judge ──────────────────────────────────────────────


@pytest.mark.parametrize(("world", "reason"), ACCEPTED)
def test_all_proof_commands_agree_on_what_the_rules_of_the_project_accept(
    tmp_path: Path, capsys, world: dict, reason: str
) -> None:
    """All proof commands accept what the rules of the project accept, and show it as a note.

    A case has an outcome that failed. Another case has links that nobody has affirmed. The
    rules of affirmatrix block a proof for each of them. Then the project brings rules that
    give only a note for both. :cmd:`proof check` reports the note and ends with status 0.
    :cmd:`proof generate` makes the package. :cmd:`proof verify` with the run bundle passes
    each check that it makes, and ends with status 0. :cmd:`proof show` lists the same
    findings as :cmd:`proof check`. One of them is a note on the whole scope.

    :verifies: SEG-SREQ-510
    :verifies: SEG-SYS-016
    :test-id: SEG-TS-708
    """
    opened = support.judged_case(tmp_path, capsys, **world)
    assert support.judge(capsys, opened, "check").status == 1
    support.bring_rules(opened.case, LENIENT)

    checked = support.judge(capsys, opened, "check", "--json")
    assert checked.status == 0, checked.text
    found = support.findings(checked.document)
    assert {severity for severity, _, _ in found} == {"info"}
    assert {condition for _, condition, _ in found} == {reason, support.JUDGED}
    assert ("info", support.JUDGED, "the scope") in found

    package = support.generate(capsys, opened)
    verified = support.verify(capsys, opened, package)
    states = {name: check["status"] for name, check in support.checks(verified).items()}
    assert set(states.values()) == {"passed", "not made"}, verified.text
    assert states["agreement"] == states["unblocked"] == "passed"
    assert states["rebuilt-evidence"] == states["snapshot-id"] == "passed"
    assert verified.status == 0

    shown = support.ask(capsys, "proof", "show", "--json", *opened.args(), package.name)
    assert support.findings(shown.document) == found


def test_the_rules_of_affirmatrix_do_not_judge_a_case_with_rules_of_its_own(
    tmp_path: Path, capsys
) -> None:
    """A case is blocked by its own rules, also if the rules of affirmatrix accept it.

    The rules of affirmatrix accept a case, and note its skipped outcomes. Then the project
    brings rules that block each passed outcome. :cmd:`proof check` and
    :cmd:`proof generate` report findings with this reason only, and end with status 1.
    The case gets no package. Without the key, the rules of affirmatrix judge again.

    :verifies: SEG-SREQ-510
    :verifies: SEG-SYS-016
    :test-id: SEG-TS-709
    """
    opened = support.judged_case(tmp_path, capsys)
    before = support.judge(capsys, opened, "check", "--json")
    assert before.status == 0
    support.bring_rules(opened.case, STRICT)

    checked = support.judge(capsys, opened, "check", "--json")
    assert checked.status == 1, checked.text
    assert {condition for _, condition, _ in support.findings(checked.document)} == {
        support.PASSED_BLOCKS
    }
    refused = support.judge(capsys, opened, "generate")
    assert refused.status == 1
    assert support.PASSED_BLOCKS in refused.text
    assert Condition.SKIPPED_OUTCOME not in refused.text
    assert support.packages(opened.case) == []

    support.case_configuration.edit(opened.case, lambda project, _: project.pop(support.KEY))
    after = support.judge(capsys, opened, "check", "--json")
    assert (after.status, after.document) == (0, before.document)


REASONS = {
    "SREQ-1": "a need, 100 % open: see §4",
    "SREQ-1/code": 'the code is "hot"',
    "SREQ-1/outcome": str(Condition.COVERAGE_GAP).upper(),
    "WVR-1": " a reason with blanks around it ",
}


@pytest.mark.parametrize("entry", ["blocks", "note"])
def test_the_reason_of_a_project_is_reported_unchanged(entry: str) -> None:
    """The report gives the reason of each finding exactly as the rules of the project say it.

    The rules of a project give findings on a requirement, an implementation, an outcome, a
    waiver, an active link and the whole scope, with ``blocks`` or with ``note``. Each one
    has a reason that affirmatrix does not know. Some reasons hold quotation marks, capital
    letters, signs outside ASCII, and blanks at the ends. The gate reports exactly these
    findings with exactly these texts. The finding on the link also has the state of it.

    :verifies: SEG-SREQ-517
    :verifies: SEG-SREQ-506
    :test-id: SEG-TS-710
    """
    nodes, links = rules_support.covered("SREQ-1")
    nodes += [
        rules_support.requirement("SYS-1"),
        rules_support.waiver("WVR-1", rules_support.EVALUATION_DATE),
    ]
    links.append(rules_support.link("Refines", "SREQ-1", "SYS-1"))
    texts = {item: reason.replace('"', '\\"') for item, reason in REASONS.items()}
    rules = [
        'satisfied(Item) :- node(Item, "Requirement").',
        'blocks(Item, "never") :- result(Item, "error").',
        *[f'{entry}("{item}", "{text}").' for item, text in texts.items()],
        f'{entry}(link("SREQ-1", "Refines", "SYS-1"), "an odd link").',
        f'{entry}(scope, "an odd scope").',
    ]

    report = rules_support.gate(rules_support.build(nodes, links), rules="\n".join(rules))

    found = rules_support.blocking(report) + rules_support.informing(report)
    expected = {(reason, item) for item, reason in REASONS.items()} | {
        ("an odd link", "SREQ-1 -> SYS-1 (Refines)"),
        ("an odd scope", "the scope"),
    }
    assert len(found) == len(expected)
    assert set(found) == expected
    assert report.blocked == (entry == "blocks")
    (state,) = [d.detail for d in report.diagnostics if d.condition == "an odd link"]
    assert state == LinkState.ACTIVE


# ── Refused rules, and rules that are not committed ──────────────────────────


@pytest.mark.parametrize("verb", ["check", "generate"])
@pytest.mark.parametrize(
    ("rules", "reason"),
    [
        pytest.param(LENIENT + "#show satisfied/1.\n", "#show", id="outside-the-language"),
        pytest.param('satisfied("A").\n', "blocks", id="no-blocks"),
        pytest.param(LENIENT + 'note(scope, "x") :- lnik("A").\n', "lnik", id="unknown-name"),
        pytest.param(LENIENT + 'node("A", "B").\n', "node", id="input"),
        pytest.param(
            LENIENT + 'stop :- not stop.  note(scope, "x") :- stop.\n',
            "stop",
            id="own-negation",
        ),
        pytest.param(
            f'{LENIENT}note(X, "{Condition.EXCUSED_FAILING_OUTCOME}") :- result(X, "passed").\n',
            str(Condition.EXCUSED_FAILING_OUTCOME),
            id="no-such-waiver",
        ),
    ],
)
def test_refused_rules_end_the_proof_commands_with_the_reason(
    tmp_path: Path, capsys, verb: str, rules: str, reason: str
) -> None:
    """Proof check and proof generate give the reason for refused rules, and status 2.

    The committed rules of a case have one fault: a statement that the language does not
    have, no rule for ``blocks``, an unknown name, a rule for an input, a name that depends on
    its own negation, or a note that an outcome is excused by a valid waiver although no
    waiver exists. The command prints the reason and ends with status 2. It gives no verdict
    and makes no package.

    :verifies: SEG-SREQ-516
    :test-id: SEG-TS-711
    """
    opened = support.judged_case(tmp_path, capsys)
    support.bring_rules(opened.case, rules)

    answer = support.judge(capsys, opened, verb)

    assert answer.status == 2, answer.text
    assert reason in answer.text
    assert "blocked:" not in answer.text
    assert support.packages(opened.case) == []


def _untracked(case: Path) -> None:
    support.write_rules(case, LENIENT)
    affirmed_edges.commit_case(case)  # the key is not there yet, so only the file is committed
    git(case, "rm", "--quiet", "--cached", RULES_FILE)
    git(case, "commit", "--quiet", "--message", "Without the file")
    support.name_rules(case, RULES_FILE)
    git(case, "add", "affirmatrix.yaml")
    git(case, "commit", "--quiet", "--message", "Name the file")


def _changed(case: Path) -> None:
    support.bring_rules(case, LENIENT)
    support.write_rules(case, LENIENT + "% one more line\n")


def _staged(case: Path) -> None:
    _changed(case)
    git(case, "add", "--all")


def _hidden_change(case: Path) -> None:
    """The command git status does not show this change."""
    support.bring_rules(case, LENIENT)
    git(case, "update-index", "--assume-unchanged", RULES_FILE)
    support.write_rules(case, LENIENT + "% one more line\n")


def _key_not_committed(case: Path) -> None:
    support.write_rules(case, LENIENT)
    affirmed_edges.commit_case(case)
    support.name_rules(case, RULES_FILE)


def _other_file_committed(case: Path) -> None:
    support.bring_rules(case, STRICT, "rules/strict.lp")
    support.write_rules(case, LENIENT)
    git(case, "add", "rules")
    git(case, "commit", "--quiet", "--message", "Both files")
    support.name_rules(case, RULES_FILE)


def _link_to_a_changed_file(case: Path) -> None:
    """The commit holds the symbolic link, but not the present content of its target."""
    target = support.write_rules(case, LENIENT, "rules/real.lp")
    (case / RULES_FILE).symlink_to(target.name)
    support.name_rules(case, RULES_FILE)
    affirmed_edges.commit_case(case)
    support.write_rules(case, LENIENT + "% one more line\n", "rules/real.lp")


def _key_only_in_the_commit(case: Path) -> None:
    """The rules of affirmatrix judge now, and the last commit names other rules."""
    support.bring_rules(case, LENIENT)
    support.case_configuration.edit(case, lambda project, _: project.pop(support.KEY))


def _key_and_file_only_in_the_commit(case: Path) -> None:
    _key_only_in_the_commit(case)
    (case / RULES_FILE).unlink()


def _new_object(case: Path, content: bytes) -> str:
    """Put a content into the store of git, without a commit; its identifier."""
    path = case.parent / "content"
    path.write_bytes(content)
    return git(case, "hash-object", "-w", str(path)).strip()


def _replaced_file(case: Path) -> None:
    """The commit holds other rules, and git shows the present ones in their place."""
    _changed(case)
    present = _new_object(case, (case / RULES_FILE).read_bytes())
    git(case, "replace", f"HEAD:{RULES_FILE}", present)


def _replaced_commit(case: Path) -> None:
    """Git shows another commit in the place of the last one."""
    support.bring_rules(case, LENIENT)
    before = git(case, "rev-parse", "HEAD").strip()
    support.write_rules(case, LENIENT + "% one more line\n")
    affirmed_edges.commit_case(case)
    after = git(case, "rev-parse", "HEAD").strip()
    git(case, "update-ref", "HEAD", before)
    git(case, "replace", before, after)


def _replaced_configuration(case: Path) -> None:
    """The commit does not name the rules, and git shows a configuration that does."""
    _key_not_committed(case)
    present = _new_object(case, (case / "affirmatrix.yaml").read_bytes())
    git(case, "replace", "HEAD:affirmatrix.yaml", present)


def _show_what_is_committed(case: Path) -> None:
    """Take back what makes git show other content than the commit holds."""
    for one in git(case, "replace", "--list").split():
        git(case, "replace", "--delete", one)


ONLY_IN_THE_COMMIT = (_key_only_in_the_commit, _key_and_file_only_in_the_commit)

NOT_COMMITTED = [
    pytest.param(_untracked, id="file-never-committed"),
    pytest.param(_changed, id="file-changed"),
    pytest.param(_staged, id="change-staged"),
    pytest.param(_hidden_change, id="change-that-git-status-hides"),
    pytest.param(_key_not_committed, id="key-not-committed"),
    pytest.param(_other_file_committed, id="commit-names-another-file"),
    pytest.param(_link_to_a_changed_file, id="target-of-a-link-changed"),
    pytest.param(_key_only_in_the_commit, id="key-only-in-the-commit"),
    pytest.param(_replaced_file, id="git-replaces-the-file"),
    pytest.param(_replaced_commit, id="git-replaces-the-commit"),
    pytest.param(_replaced_configuration, id="git-replaces-the-configuration"),
    pytest.param(
        _key_and_file_only_in_the_commit,
        id="key-and-file-only-in-the-commit",
    ),
]


@pytest.mark.parametrize("prepare", NOT_COMMITTED)
def test_proof_generate_needs_committed_rules(tmp_path: Path, capsys, prepare) -> None:
    """Proof generate refuses rules that the last commit does not name or does not hold.

    The last commit of a case does not hold the rules as they judge: the file is not in it,
    or it changed since, also if the change is staged, if git hides it, or if a symbolic
    link leads to the changed file. Or ``git replace`` makes git show the present file, the
    present configuration or another commit in the place of the committed one. In other
    cases, the last commit does not name the file, or it names another one. Or only
    the last commit names a file, and the rules of affirmatrix judge now.
    :cmd:`proof generate` ends with status 2, names the file, and makes no package. After a
    commit of everything, the same command makes the package.

    :verifies: SEG-SREQ-518
    :test-id: SEG-TS-712
    """
    opened = support.judged_case(tmp_path, capsys)
    prepare(opened.case)

    answer = support.judge(capsys, opened, "generate")
    assert answer.status == 2, answer.text
    assert RULES_FILE in answer.text
    assert "commit" in answer.text
    assert support.packages(opened.case) == []

    git(opened.case, "update-index", "--no-assume-unchanged", "affirmatrix.yaml")
    if prepare is _hidden_change:
        git(opened.case, "update-index", "--no-assume-unchanged", RULES_FILE)
    _show_what_is_committed(opened.case)
    affirmed_edges.commit_case(opened.case)
    assert support.generate(capsys, opened).is_dir()


@pytest.mark.parametrize("prepare", NOT_COMMITTED)
def test_proof_check_says_that_the_rules_are_not_committed(tmp_path: Path, capsys, prepare) -> None:
    """Proof check names rules that are not committed, and still gives the verdict.

    The last commit of a case does not name or not hold the rules as they judge, or only the
    last commit names a file, in the same ways as for :cmd:`proof generate`.
    :cmd:`proof check` gives the verdict of the rules that the case has now, and ends with
    status 0. It names the file on the error output, so that the JSON report holds only the
    report of the gate. After a commit of everything, the report is the same, and the error
    output is empty.

    :verifies: SEG-SREQ-519
    :test-id: SEG-TS-713
    """
    opened = support.judged_case(tmp_path, capsys)
    prepare(opened.case)

    draft = support.judge(capsys, opened, "check", "--json")
    assert draft.status == 0, draft.text
    judged = {condition for _, condition, _ in support.findings(draft.document)}
    own = prepare not in ONLY_IN_THE_COMMIT
    assert judged == {support.JUDGED if own else str(Condition.SKIPPED_OUTCOME)}
    assert RULES_FILE in draft.err
    assert "commit" in draft.err

    if prepare is _hidden_change:
        git(opened.case, "update-index", "--no-assume-unchanged", RULES_FILE)
    _show_what_is_committed(opened.case)
    affirmed_edges.commit_case(opened.case)
    committed = support.judge(capsys, opened, "check", "--json")
    assert (committed.status, committed.document) == (0, draft.document)
    assert committed.err == ""


# ── What a package holds ─────────────────────────────────────────────────────

#: A line end of another system, and no line end after the last line.
UNUSUAL = LENIENT.replace("\n", "\r\n", 2).encode("utf-8") + "% für später".encode()


def test_a_package_holds_every_file_of_rules_byte_for_byte(tmp_path: Path, capsys) -> None:
    """A package holds the two files of rules that judged it, byte for byte.

    A case names no rules. Its package holds four documents and the files ``core.lp`` and
    ``verdict.lp``, which are equal to the files of affirmatrix. Then the project brings
    rules with line ends of two systems, signs outside ASCII and no line end after the last
    line. In the new package, ``verdict.lp`` has the bytes of this file, and ``core.lp`` is
    still the one of affirmatrix.

    :verifies: SEG-SREQ-520
    :test-id: SEG-TS-714
    """
    opened = support.judged_case(tmp_path, capsys)
    names = {f"{document}.jsonld" for document in DOCUMENTS} | {CORE, VERDICT}

    package = support.generate(capsys, opened)
    assert {path.name for path in package.iterdir()} == names
    for file in (CORE, VERDICT):
        assert (package / file).read_bytes() == support.rules_of_affirmatrix(file)

    support.bring_rules(opened.case, UNUSUAL)
    package = support.generate(capsys, opened)
    assert {path.name for path in package.iterdir()} == names
    assert (package / VERDICT).read_bytes() == UNUSUAL
    assert (package / CORE).read_bytes() == support.rules_of_affirmatrix(CORE)


def test_a_package_says_whose_rules_judged_it(tmp_path: Path, capsys) -> None:
    """The manifest of a package says for each file of rules whose rules they are.

    The package of a case without rules of its own says that both files are the rules of
    affirmatrix. Then the project brings rules. The new package says that ``verdict.lp``
    holds the rules of the case, and ``core.lp`` still those of affirmatrix.

    :verifies: SEG-SREQ-521
    :test-id: SEG-TS-715
    """
    opened = support.judged_case(tmp_path, capsys)
    package = support.generate(capsys, opened)
    assert support.sources(package) == {CORE: "affirmatrix", VERDICT: "affirmatrix"}

    support.bring_rules(opened.case, LENIENT)
    package = support.generate(capsys, opened)
    assert support.sources(package) == {CORE: "affirmatrix", VERDICT: "case"}


def test_packages_that_other_rules_judged_have_other_identifiers(tmp_path: Path, capsys) -> None:
    """Two packages with different rules have different snapshot identifiers.

    A project judges one scope at one time with two files of rules. The second file has only
    one more comment, so the evidence and the findings are equal. The two packages have
    different snapshot identifiers and the same design root. With the first file again, the
    identifier is the first one again.

    :verifies: SEG-SREQ-522
    :test-id: SEG-TS-716
    """
    opened = support.judged_case(tmp_path, capsys)
    support.bring_rules(opened.case, LENIENT)
    first = support.generate(capsys, opened)
    kept = first.rename(tmp_path / "first")

    support.bring_rules(opened.case, LENIENT + "% one more line\n")
    second = support.generate(capsys, opened)
    assert second.name != first.name
    assert independent_root(second) == independent_root(kept)
    for document in ("execution_coverage_record", "coverage_report"):
        assert read(second, document) == read(kept, document)

    support.bring_rules(opened.case, LENIENT)
    assert support.generate(capsys, opened).name == first.name


def test_a_package_records_the_state_of_each_design_edge(tmp_path: Path, capsys) -> None:
    """A package records the state of each of its design edges, and the design root does not.

    Nobody has affirmed the links from the implementations in a case. So these links are
    pending, some links above them are suspect, and the others are active. The rules of the
    project accept that. The manifest of the package lists each edge of the design set one
    time, with the state that :cmd:`graph status` reports for it. Then a person affirms the
    pending links. The new package records all edges as active, and its design root is the
    same.

    :verifies: SEG-SREQ-523
    :test-id: SEG-TS-717
    """
    opened = support.judged_case(tmp_path, capsys, unaffirmed="Implements")
    support.bring_rules(opened.case, LENIENT)
    package = support.generate(capsys, opened)

    design = read(package, "design_consistency_proof")
    edges = {(edge["from"], edge["to"], edge["kind"]) for edge in design["designEdges"]}
    status = support.ask(capsys, "graph", "status", "--json", *opened.args()).document
    reported = {(one["from"], one["to"], one["kind"]): one["state"] for one in status["edges"]}
    recorded = _edge_states(package)
    assert recorded == {edge: reported[edge] for edge in edges}
    assert set(recorded.values()) == {"pending", "transitivelySuspect", "active"}
    assert {kind for (_, _, kind), state in recorded.items() if state == "pending"} == {
        "Implements"
    }

    act = ["--kind", "Implements", "--role", "reviewer", "--reason", "Read."]
    revision = ["--revision", OTHER_REVISION]
    affirmed = support.ask(capsys, "edge", "affirm", *opened.args(), *act, *revision)
    assert affirmed.status == 0
    affirmed_edges.commit_case(opened.case)
    package = support.generate(capsys, opened)
    assert _edge_states(package) == dict.fromkeys(edges, "active")
    assert read(package, "design_consistency_proof")["root"] == design["root"]


def _edge_states(package: Path) -> dict[tuple[str, str, str], str]:
    listed = read(package, "evidence_manifest").get("designEdgeStates")
    assert listed is not None, "the manifest records no state of an edge"
    states = {(one["from"], one["to"], one["kind"]): one["state"] for one in listed}
    assert len(states) == len(listed)
    return states


def test_proof_show_reports_whose_rules_judged_a_package(tmp_path: Path, capsys) -> None:
    """Proof show names each file of rules and whose rules they are, or that none is recorded.

    :cmd:`proof show` reads three packages: one that the rules of affirmatrix judged, one
    that the rules of the case judged, and one of an earlier version, which holds no rules.
    The JSON report names the two files of the first two packages with their source. The
    text report has one line for each file, with the file and the source. For the third
    package, the JSON report has ``null``, and the text says ``not recorded``.

    :verifies: SEG-SREQ-529
    :test-id: SEG-TS-718
    """
    opened = support.judged_case(tmp_path, capsys)
    of_affirmatrix = support.generate(capsys, opened)
    support.bring_rules(opened.case, LENIENT)
    of_the_case = support.generate(capsys, opened)

    def shown(package: Path) -> tuple[list[dict[str, str]] | None, str]:
        show = ("proof", "show", *opened.args(), str(package))
        listed = support.ask(capsys, *show, "--json").document["rules"]
        return listed, support.ask(capsys, *show).out

    for package, source in ((of_affirmatrix, "affirmatrix"), (of_the_case, "case")):
        entries, text = shown(package)
        assert entries is not None, "the report names no rules"
        listed = {one["file"]: one["source"] for one in entries}
        assert listed == {CORE: "affirmatrix", VERDICT: source}
        for file, whose in listed.items():
            (line,) = [line for line in text.splitlines() if file in line]
            assert whose in line

    entries, text = shown(golden_copy(tmp_path))
    assert entries is None
    (line,) = [line for line in text.splitlines() if line.startswith("rules:")]
    assert "not recorded" in line


# ── A finding that names a waiver ────────────────────────────────────────────


@pytest.mark.parametrize("entry", ["blocks", "note"])
@pytest.mark.parametrize("waiver", ["absent", "expired"])
def test_a_finding_that_names_a_valid_waiver_needs_one(entry: str, waiver: str) -> None:
    """The gate gives no report if a finding names a valid waiver and no such waiver exists.

    The rules of a project say for each failed outcome that a valid waiver excuses it. For an
    outcome with a valid waiver, the gate reports this. For an outcome without a waiver, or
    with a waiver that has expired, the gate refuses the rules with an error.

    :verifies: SEG-SREQ-504
    :test-id: SEG-TS-719
    """
    reason = str(Condition.EXCUSED_FAILING_OUTCOME)
    rules = "\n".join(
        [
            'satisfied(Item) :- node(Item, "Requirement").',
            'blocks(Item, "an error") :- result(Item, "error").',
            f'{entry}(Outcome, "{reason}") :- result(Outcome, "failed").',
        ]
    )
    day = rules_support.EVALUATION_DATE

    def gate(*expiries):
        nodes, links = rules_support.covered("SREQ-1", TestResult.FAILED)
        for number, expiry in enumerate(expiries):
            nodes.append(rules_support.waiver(f"WVR-{number}", expiry))
            links.append(
                rules_support.link("Excuses", f"WVR-{number}", "SREQ-1/outcome", LinkState.PENDING)
            )
        return rules_support.gate(rules_support.build(nodes, links), rules=rules)

    report = gate(day)
    found = rules_support.blocking(report) + rules_support.informing(report)
    assert found == [(reason, "SREQ-1/outcome")]

    with pytest.raises(satisfaction.RulesError):
        gate(*([] if waiver == "absent" else [day.replace(year=day.year - 1)]))
