"""Verification suite for the conditions of the package gate, as rules in a program.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Every
graph is built in memory from literal records.

The first six tests give the gate rules of their own, or change the file of the
rules in a copy of the package. These rules use no name of the inputs, because
these names can still change. They use only the entry points, and names of their
own. One of them also uses ``state``, which is no input of these rules. The other
tests ask what the starter rules report.
"""

from __future__ import annotations

from datetime import date, timedelta
from importlib import resources
from pathlib import Path

import pytest

from affirmatrix import graph, records, satisfaction
from affirmatrix.gates import Condition
from affirmatrix.records import LinkState, TestResult

from . import rules_support as support

GAP = Condition.COVERAGE_GAP
UNREADY = Condition.UNREADY_EDGE
EMPTY = Condition.EMPTY_DESIGN_SET
SKIPPED = Condition.SKIPPED_OUTCOME
STALE = Condition.STALE_OUTCOME
UNWAIVED = Condition.UNWAIVED_FAILING_OUTCOME
EXCUSED = Condition.EXCUSED_FAILING_OUTCOME
#: A reason that states no fact of affirmatrix, so the gate does not compare it with the graph.
OWN = "a reason of the project"

#: The three forms of an item in a finding, and the same items in the report.
REQUIREMENT_ITEM = '"SREQ-COVERED"'
LINK_ITEM = 'link("SREQ-COVERED", "Refines", "SYS-1")'
SCOPE_ITEM = "scope"
LINK_SUBJECT = "SREQ-COVERED -> SYS-1 (Refines)"
SCOPE_SUBJECT = "the scope"


def _model(*findings: tuple[str, str, str]) -> str:
    """Rules that give exactly these findings: the entry point, the item and the reason.

    The entry points ``satisfied`` and ``blocks`` always have a rule, also if no finding
    blocks.
    """
    rules = [
        'chosen("nothing").',
        "satisfied(Item) :- chosen(Item).",
        'blocks(Item, "never") :- satisfied(Item), not chosen(Item).',
    ]
    return "\n".join(rules + [f'{entry}({item}, "{reason}").' for entry, item, reason in findings])


def _mixed_graph() -> graph.Graph:
    """A parent with a pending link from a covered child, and two leaves with a finding.

    The starter rules report the pending link, the leaf without evidence
    and the skipped outcome with its leaf.
    """
    covered_nodes, covered_links = support.covered("SREQ-COVERED")
    skipped_nodes, skipped_links = support.covered("SREQ-SKIPPED", TestResult.SKIPPED)
    pending = support.link("Refines", "SREQ-COVERED", "SYS-1", LinkState.PENDING)
    return support.build(
        [
            support.requirement("SYS-1"),
            support.requirement("SREQ-UNCOVERED"),
            *covered_nodes,
            *skipped_nodes,
        ],
        [pending, *covered_links, *skipped_links],
    )


ASK_THE_GATE = """
import json
from specification import rules_support, test_gate_rules
report = rules_support.gate(test_gate_rules._mixed_graph())
print(json.dumps([rules_support.blocking(report), rules_support.informing(report)]))
"""


# ── The rules in the file, and the entry points ─────────────────────────────


def test_the_file_of_the_rules_of_satisfaction_decides_the_findings_of_the_gate(
    tmp_path: Path,
) -> None:
    """The file verdict.lp of the package decides what blocks and what only informs.

    A graph has a parent with a pending Refines link from a covered child, a
    leaf without evidence, and a leaf whose only outcome was skipped. The test
    asks the package gate for its report on this graph three times:

    - With the installed package, and without the argument for the rules.
    - With the installed package, and with the text of its file
      ``satisfaction/verdict.lp`` as the argument for the rules.
    - With a copy of the package, and without the argument for the rules. In
      the copy, other rules replace the content of ``verdict.lp``. These rules
      give one blocking finding on the covered child, and one note on its
      outcome.

    The first two reports are equal. They list the pending link and the two
    leaves as blocking, and the skipped outcome as information. The report of
    the copy lists only the two findings of the other rules: the first one as
    blocking, and the second one as information.

    :verifies: SEG-SREQ-501
    :test-id: SEG-TS-654
    """
    rules = resources.files("affirmatrix.satisfaction").joinpath("verdict.lp").read_text("utf-8")
    built = _mixed_graph()

    report = support.gate(built)
    assert support.blocking(report) == sorted(
        [(UNREADY, LINK_SUBJECT), (GAP, "SREQ-UNCOVERED"), (GAP, "SREQ-SKIPPED")]
    )
    assert support.informing(report) == [(SKIPPED, "SREQ-SKIPPED/outcome")]
    assert support.gate(built, rules=rules) == report

    other_rules = _model(("blocks", REQUIREMENT_ITEM, GAP), ("note", '"SREQ-COVERED/outcome"', OWN))
    assert support.ask_a_copy(tmp_path, other_rules, ASK_THE_GATE) == [
        [[GAP, "SREQ-COVERED"]],
        [[OWN, "SREQ-COVERED/outcome"]],
    ]


def test_exactly_the_findings_that_the_rules_derive_with_blocks_are_blocking() -> None:
    """The blocking findings are exactly the ones that the rules derive with blocks.

    The starter rules block a graph because of a pending link and two
    leaves. The test gives the gate rules of its own. They derive ``blocks`` for
    a covered requirement, for the pending link and for the whole scope, and
    they derive no ``note``. The report lists these three findings as blocking,
    and no other finding. The report is blocked. Then the test gives rules that
    derive no finding. The report for the same graph is empty and not blocked.

    :verifies: SEG-SREQ-502
    :test-id: SEG-TS-655
    """
    built = _mixed_graph()

    report = support.gate(
        built,
        rules=_model(
            ("blocks", REQUIREMENT_ITEM, GAP),
            ("blocks", LINK_ITEM, UNREADY),
            ("blocks", SCOPE_ITEM, OWN),
        ),
    )
    assert support.blocking(report) == sorted(
        [(GAP, "SREQ-COVERED"), (UNREADY, LINK_SUBJECT), (OWN, SCOPE_SUBJECT)]
    )
    assert support.informing(report) == []
    assert report.blocked

    silent = support.gate(built, rules=_model())
    assert silent.diagnostics == ()
    assert not silent.blocked


def test_exactly_the_findings_that_the_rules_derive_with_note_are_informational() -> None:
    """The informational findings are exactly the ones that the rules derive with note.

    A graph has a skipped outcome, which the starter rules report as
    information. The test gives the gate rules of its own. They derive ``note``
    for the passed outcome of another leaf, for a pending link and for the whole
    scope, and they derive no ``blocks``. The report lists these three findings
    as information, and no other finding. The report is not blocked.

    :verifies: SEG-SREQ-503
    :test-id: SEG-TS-656
    """
    report = support.gate(
        _mixed_graph(),
        rules=_model(
            ("note", '"SREQ-COVERED/outcome"', OWN),
            ("note", LINK_ITEM, UNREADY),
            ("note", SCOPE_ITEM, OWN),
        ),
    )

    assert support.informing(report) == sorted(
        [(OWN, "SREQ-COVERED/outcome"), (UNREADY, LINK_SUBJECT), (OWN, SCOPE_SUBJECT)]
    )
    assert support.blocking(report) == []
    assert not report.blocked


def test_the_same_reason_blocks_with_one_model_and_informs_with_another() -> None:
    """The same reason blocks under one set of rules, and only informs under another.

    A graph has one leaf, and its one outcome failed. No waiver excuses the
    outcome. The test gives the gate two sets of rules. Both give one finding on
    this outcome, with the reason that no valid waiver excuses it. The first set
    derives the finding with ``blocks``, and the second set with ``note``. The
    first report lists the finding as blocking, and the report is blocked. The
    second report lists the same finding as information, and the report is not
    blocked.

    :verifies: SEG-SREQ-502
    :verifies: SEG-SREQ-503
    :test-id: SEG-TS-657
    """
    built = support.build(*support.covered("SREQ-1", TestResult.FAILED))
    finding = (UNWAIVED, "SREQ-1/outcome")

    strict = support.gate(built, rules=_model(("blocks", '"SREQ-1/outcome"', UNWAIVED)))
    assert (support.blocking(strict), support.informing(strict)) == ([finding], [])
    assert strict.blocked

    lenient = support.gate(built, rules=_model(("note", '"SREQ-1/outcome"', UNWAIVED)))
    assert (support.blocking(lenient), support.informing(lenient)) == ([], [finding])
    assert not lenient.blocked


@pytest.mark.parametrize("entry", ["blocks", "note"])
@pytest.mark.parametrize(
    ("item", "reason"),
    [
        ('"SREQ-ABSENT"', GAP),
        ('"SREQ-ABSENT"', "a reason of a project"),
        ('link("SYS-1", "Refines", "SREQ-COVERED")', "a reason of a project"),
        ("7", GAP),
    ],
    ids=["absent-item", "absent-item-with-own-reason", "absent-link", "number-as-item"],
)
def test_a_finding_that_the_report_cannot_show_stops_the_gate(
    entry: str, item: str, reason: str
) -> None:
    """The gate gives no report if the rules derive a finding that the report cannot show.

    The test gives the gate rules of its own, with one finding that the report
    can show. The gate gives a report. Then the test adds a second finding. Its
    item is an identifier or a link that the graph does not hold, or it is a
    number, and not an identifier, a link or the scope. In each case, the gate
    refuses the rules with an error and gives no report. This holds for a finding
    with ``blocks`` and for a finding with ``note``.

    :verifies: SEG-SREQ-504
    :test-id: SEG-TS-658
    """
    built = _mixed_graph()
    shown = (entry, REQUIREMENT_ITEM, GAP)
    assert len(support.gate(built, rules=_model(shown)).diagnostics) == 1

    with pytest.raises(satisfaction.RulesError):
        support.gate(built, rules=_model(shown, (entry, item, reason)))


def test_the_state_of_a_link_is_the_same_whatever_rules_the_gate_evaluates() -> None:
    """The gate reports the same state for a link with every set of rules.

    A graph has a parent and six children. The six Refines links are in the six
    states that a link can have. The test gives the gate two sets of rules. The first
    set derives ``blocks`` for each of the six links. The second set derives ``note``
    for each of them. It also derives ``state``, the entry point of the rules for the
    states of edges, and says there that each link is active. Both reports list the six
    links, and the detail of each finding is the state of the link in the graph. The
    report with the starter rules gives the same states for the five links that
    are not active.

    :verifies: SEG-SREQ-506
    :test-id: SEG-TS-693
    """
    children = {f"SREQ-{state}": state for state in LinkState}
    built = support.build(
        [support.requirement(name) for name in ("SYS-1", *children)],
        [support.link("Refines", name, "SYS-1", state) for name, state in children.items()],
    )
    items = [f'link("{name}", "Refines", "SYS-1")' for name in children]
    expected = {f"{name} -> SYS-1 (Refines)": state for name, state in children.items()}

    def reported(**rules: str) -> dict[str, str | None]:
        findings = support.gate(built, **rules).diagnostics
        return {d.subject: d.detail for d in findings if d.condition in (UNREADY, OWN)}

    strict = _model(*[("blocks", item, OWN) for item in items])
    assert reported(rules=strict) == expected

    claims = [f'state("{name}", "Refines", "SYS-1", "active").' for name in children]
    claims.append("satisfied(Item) :- state(Item, _, _, _).")  # An entry point needs each name.
    lenient = "\n".join([_model(*[("note", item, OWN) for item in items]), *claims])
    assert reported(rules=lenient) == expected

    not_active = {subject: state for subject, state in expected.items() if state != "active"}
    assert reported() == not_active


# ── Waivers ─────────────────────────────────────────────────────────────────

EXPIRED = support.waiver("WVR-EXPIRED", support.EVALUATION_DATE - timedelta(days=30))
ALSO_EXPIRED = support.waiver("WVR-OLD", support.EVALUATION_DATE - timedelta(days=300))
VALID = support.waiver("WVR-VALID", date(2099, 1, 1))


def _failed_leaf(*waivers: records.NodeRecord) -> graph.Graph:
    """One leaf whose outcome failed, and an Excuses link from each waiver, in this order."""
    nodes, links = support.covered("SREQ-1", TestResult.FAILED)
    excuses = [
        support.link("Excuses", waiver.local_id, "SREQ-1/outcome", LinkState.PENDING)
        for waiver in waivers
    ]
    return support.build([*nodes, *waivers], [*links, *excuses])


@pytest.mark.parametrize(
    "waivers",
    [
        pytest.param((VALID, EXPIRED), id="valid-first"),
        pytest.param((EXPIRED, VALID), id="expired-first"),
    ],
)
def test_one_valid_waiver_excuses_a_failure_beside_an_expired_one(
    waivers: tuple[records.NodeRecord, ...],
) -> None:
    """One valid waiver excuses a failing outcome, also if an expired waiver names it too.

    A graph has one leaf, and its one outcome failed. Two waivers have an Excuses
    link to this outcome. One waiver has expired, and the other one has not. The
    package gate reports the outcome as excused, with the severity information.
    The report has no other finding, and it is not blocked. The order of the two
    links does not change the report.

    :verifies: SEG-SREQ-129
    :verifies: SEG-SREQ-061
    :test-id: SEG-TS-659
    """
    report = support.gate(_failed_leaf(*waivers))

    assert support.informing(report) == [(EXCUSED, "SREQ-1/outcome")]
    assert support.blocking(report) == []
    assert not report.blocked


def test_a_failure_with_only_expired_waivers_blocks() -> None:
    """A failing outcome blocks if all of its waivers have expired.

    A graph has one leaf, and its one outcome failed. Two waivers have an Excuses
    link to this outcome, and both have expired. The package gate reports the
    outcome as a failure that no valid waiver excuses. This finding blocks. The
    report does not list the outcome as excused, and the report is blocked.

    :verifies: SEG-SREQ-060
    :test-id: SEG-TS-660
    """
    report = support.gate(_failed_leaf(EXPIRED, ALSO_EXPIRED))

    assert (UNWAIVED, "SREQ-1/outcome") in support.blocking(report)
    assert support.informing(report) == []
    assert report.blocked


def test_a_failure_whose_waiver_is_absent_from_the_graph_blocks() -> None:
    """A failing outcome blocks if the graph does not hold the waiver that excuses it.

    A graph has one leaf, and its one outcome failed. An Excuses link leads to
    this outcome, but the graph holds no waiver at the start of the link. The
    package gate reports the outcome as a failure that no valid waiver excuses.
    This finding blocks. The satisfaction evaluator reports the leaf as not
    satisfied.

    :verifies: SEG-SREQ-060
    :verifies: SEG-SREQ-006
    :test-id: SEG-TS-661
    """
    nodes, links = support.covered("SREQ-1", TestResult.FAILED)
    links.append(support.link("Excuses", "WVR-ABSENT", "SREQ-1/outcome", LinkState.PENDING))
    built = support.build(nodes, links)

    assert (UNWAIVED, "SREQ-1/outcome") in support.blocking(support.gate(built))
    assert not satisfaction.evaluate(built, rules=satisfaction.starter_rules()).is_satisfied(
        "SREQ-1"
    )


# ── The other conditions ────────────────────────────────────────────────────


@pytest.mark.parametrize("state", support.NOT_ACTIVE)
def test_the_gate_lists_each_strong_link_that_is_not_active(state: LinkState) -> None:
    """The gate lists each Refines, Verifies and Implements link that is not active.

    A graph has a parent and a covered child. The Refines link to the parent, and
    the Verifies link and the Implements link to the child, are in the same state,
    which is not active. The package gate lists each of the three links as a
    blocking finding, and the detail of each finding is the state. The same holds
    for every state that is not active. If the three links are active, then the
    report lists none of them.

    :verifies: SEG-SREQ-043
    :test-id: SEG-TS-662
    """
    nodes, links = support.covered("SREQ-1")
    nodes.append(support.requirement("SYS-1"))
    refines = support.link("Refines", "SREQ-1", "SYS-1")
    assert support.gate(support.build(nodes, [*links, refines])).diagnostics == ()

    for kind in ("Verifies", "Implements"):
        links = support.in_state(links, kind, "SREQ-1", state)
    refines = support.link("Refines", "SREQ-1", "SYS-1", state)
    report = support.gate(support.build(nodes, [*links, refines]))

    unready = [d for d in report.diagnostics if d.condition is UNREADY]
    assert sorted((d.subject, d.detail) for d in unready) == [
        ("SREQ-1 -> SYS-1 (Refines)", state),
        ("SREQ-1/code -> SREQ-1 (Implements)", state),
        ("SREQ-1/spec -> SREQ-1 (Verifies)", state),
    ]
    assert all(d.severity.blocks_package for d in unready)


def test_a_coverage_gap_is_reported_only_at_the_requirement_without_coverage() -> None:
    """A coverage gap is reported at the requirement that lacks coverage, and not above it.

    A graph has three levels of requirements. The lowest level has a covered leaf
    and a leaf without evidence. The package gate reports one coverage gap, at the
    leaf without evidence. It reports no finding at the two requirements above this
    leaf, although the satisfaction evaluator reports both as not satisfied.

    :verifies: SEG-SREQ-044
    :test-id: SEG-TS-663
    """
    nodes, links = support.covered("SREQ-COVERED")
    nodes += [support.requirement(name) for name in ("US-1", "SYS-1", "SREQ-UNCOVERED")]
    links += [
        support.link("Refines", "SYS-1", "US-1"),
        support.link("Refines", "SREQ-COVERED", "SYS-1"),
        support.link("Refines", "SREQ-UNCOVERED", "SYS-1"),
    ]
    built = support.build(nodes, links)

    report = support.gate(built)
    assert support.blocking(report) == [(GAP, "SREQ-UNCOVERED")]
    assert support.informing(report) == []

    verdict = satisfaction.evaluate(built, rules=satisfaction.starter_rules())
    assert not verdict.is_satisfied("US-1")
    assert not verdict.is_satisfied("SYS-1")


@pytest.mark.parametrize("nodes", [(), (support.implementation("pkg.fn"),)], ids=["empty", "code"])
def test_a_scope_without_a_requirement_is_blocked(nodes: tuple[records.NodeRecord, ...]) -> None:
    """A scope without a requirement is blocked.

    A graph holds no requirement. In one case, it holds nothing. In the other
    case, it holds one implementation. The package gate reports one finding for
    the whole scope: the design set is empty. The finding blocks, and the report
    is blocked.

    :verifies: SEG-SREQ-045
    :test-id: SEG-TS-664
    """
    report = support.gate(support.build(nodes))

    assert support.blocking(report) == [(EMPTY, SCOPE_SUBJECT)]
    assert support.informing(report) == []
    assert report.blocked


def test_an_outcome_of_another_revision_neither_covers_nor_fails_a_test() -> None:
    """An outcome of another revision does not cover a test and does not fail it.

    A leaf has an active Verifies link and an active Implements link. The one
    outcome of its test specification passed, at another revision than the current
    one. The package gate reports a coverage gap at the leaf. Then the
    specification gets an outcome that passed at the current revision, and the
    result of the old outcome is failed. The report has no finding that blocks. In
    both cases, the old outcome is the only finding that informs.

    :verifies: SEG-SREQ-063
    :test-id: SEG-TS-670
    """
    nodes, links = support.covered("SREQ-1")
    others = [node for node in nodes if node.local_id != "SREQ-1/outcome"]
    current = support.outcome("run-2/TS-1", TestResult.PASSED)
    links_of_current = [
        support.link("Confirms", "run-2/TS-1", "SREQ-1/spec"),
        support.link("Witnesses", "run-2/TS-1", "SREQ-1/code"),
    ]
    old_passed = support.outcome("SREQ-1/outcome", TestResult.PASSED, "another-revision")
    old_failed = support.outcome("SREQ-1/outcome", TestResult.FAILED, "another-revision")

    alone = support.gate(support.build([*others, old_passed], links))
    assert support.blocking(alone) == [(GAP, "SREQ-1")]
    assert support.informing(alone) == [(STALE, "SREQ-1/outcome")]

    beside = support.gate(support.build([*others, old_failed, current], links + links_of_current))
    assert support.blocking(beside) == []
    assert support.informing(beside) == [(STALE, "SREQ-1/outcome")]


@pytest.mark.parametrize("result", [TestResult.FAILED, TestResult.ERROR])
def test_a_failing_outcome_that_is_not_complete_evidence_blocks(result: TestResult) -> None:
    """A failing outcome blocks, also if it witnesses no implementation.

    A covered leaf has one passed outcome. Its test specification gets a second
    outcome, which failed. This outcome has a Confirms link to the specification
    and no Witnesses link, so it is not complete evidence. No waiver excuses it.
    The package gate reports the second outcome as a failure that no valid waiver
    excuses, and this is the only finding that blocks. The same holds when the
    result is error.

    :verifies: SEG-SREQ-060
    :test-id: SEG-TS-671
    """
    nodes, links = support.covered("SREQ-1")
    nodes.append(support.outcome("run-2/TS-1", result))
    links.append(support.link("Confirms", "run-2/TS-1", "SREQ-1/spec"))

    report = support.gate(support.build(nodes, links))

    assert support.blocking(report) == [(UNWAIVED, "run-2/TS-1")]


@pytest.mark.parametrize("state", support.NOT_ACTIVE)
def test_one_active_implements_link_covers_a_leaf_beside_one_that_is_not_active(
    state: LinkState,
) -> None:
    """A leaf with one active Implements link has no coverage gap because of another one.

    A covered leaf has an active Implements link. It gets a second Implements
    link, from another implementation, and this link is not active. The
    satisfaction evaluator reports the leaf as satisfied. The package gate reports
    no coverage gap. The link that is not active is the only finding that blocks.
    This holds for every state that is not active.

    :verifies: SEG-SREQ-006
    :test-id: SEG-TS-672
    """
    nodes, links = support.covered("SREQ-1")
    nodes.append(support.implementation("pkg.second"))
    links.append(support.link("Implements", "pkg.second", "SREQ-1", state))
    built = support.build(nodes, links)

    assert satisfaction.evaluate(built, rules=satisfaction.starter_rules()).is_satisfied("SREQ-1")
    assert support.blocking(support.gate(built)) == [(UNREADY, "pkg.second -> SREQ-1 (Implements)")]
