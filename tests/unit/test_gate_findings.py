"""The findings of the package gate: the comparison with Python, and findings without a place.

The first part compares whole reports. The rules in ``verdict.lp`` give one, and the rules
in Python (``python_rules``) give the other. The fixture in ``conftest.py`` does the same
for each other graph that a developer test gives to the gate. The second part pins
behaviour that no requirement states. The third part covers findings that the report
cannot show.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from affirmatrix import config, gates, graph, proof, satisfaction
from affirmatrix.case import AffirmationStore
from affirmatrix.records import LinkState, TestResult
from affirmatrix.sources.composed import from_config
from affirmatrix.sources.store import StoreLoader

from . import python_rules
from .test_gates import excuses, failing_leaf_fixture, waiver
from .test_satisfaction import build, covered_leaf, edge, outcome, refines, requirement
from .test_satisfaction_engine import (
    CASE,
    GENERATED_GRAPHS,
    REVISION,
    RUN_BUNDLE,
    TODAY,
    WOULD_BE_STORE,
    _affirmed,
    _generated,
)

INPUTS = {"evaluation_date": TODAY, "current_revision": REVISION}


def _document(built: graph.Graph, **inputs: object) -> dict:
    return dict(
        proof.coverage_report_document(
            gates.package_gate(built, rules=satisfaction.starter_rules(), **(inputs or INPUTS))
        )
    )


# ── The rules in the file and the rules in Python ───────────────────────────


def test_generated_graphs_get_the_same_report_from_both_rules() -> None:
    chance = random.Random(11)
    blocked = 0
    conditions: Counter[str] = Counter()
    for _ in range(GENERATED_GRAPHS):
        built = _generated(chance)
        document = _document(built)
        assert document == python_rules.report_document(built, **INPUTS)
        blocked += document["blocked"]
        conditions.update({finding["condition"] for finding in document["diagnostics"]})

    # The comparison says little if nearly all reports are equal or a condition is rare.
    assert 0.2 < blocked / GENERATED_GRAPHS < 0.9
    assert set(conditions) == set(gates.Condition)
    assert min(conditions.values()) >= 10


def test_the_former_gate_differs_only_for_an_expired_waiver_before_a_valid_one() -> None:
    """The one difference on purpose, on one graph and on the generated graphs.

    The former gate read only the first waiver that it found. The rules accept any valid
    waiver. So the former gate blocked for an outcome with an expired waiver before a
    valid one. For every other outcome, the two reports are equal.
    """
    nodes, edges = failing_leaf_fixture()
    expired = waiver("WVR-OLD", expiry=date(2026, 2, 28))
    valid = waiver("WVR-NEW", expiry=date(2026, 3, 2))
    links = [excuses("WVR-OLD", "run-1/TS-1"), excuses("WVR-NEW", "run-1/TS-1")]
    inputs = {"evaluation_date": TODAY, "current_revision": nodes[-1].revision}

    def former(built: graph.Graph, **given: object) -> dict:
        return python_rules.report_document(built, first_waiver_only=True, **given)

    expired_first = build([*nodes, expired, valid], [*edges, *links])
    valid_first = build([*nodes, expired, valid], [*edges, *reversed(links)])
    assert _document(expired_first, **inputs)["excusedOutcomes"] == ["run-1/TS-1"]
    assert former(expired_first, **inputs)["unwaivedOutcomes"] == ["run-1/TS-1"]
    assert former(valid_first, **inputs) == _document(valid_first, **inputs)

    chance = random.Random(11)
    different = 0
    for _ in range(GENERATED_GRAPHS):
        built = _generated(chance)
        new, old = _document(built), former(built, **INPUTS)
        moved = set(new["excusedOutcomes"]) - set(old["excusedOutcomes"])
        for outcome_id in moved:
            dates = [
                built.node(link.from_id).expiry
                for link in built.incoming(outcome_id, "Excuses")
                if link.from_id in built.node_ids() and built.node(link.from_id).kind == "Waiver"
            ]
            assert dates[0] < TODAY <= max(dates)
        assert set(old["unwaivedOutcomes"]) == set(new["unwaivedOutcomes"]) | moved
        assert set(old["excusedOutcomes"]) == set(new["excusedOutcomes"]) - moved
        of_waivers = {"unwaivedOutcomes", "excusedOutcomes", "diagnostics", "blocked"}
        assert all(new[name] == old[name] for name in new.keys() - of_waivers)
        if not moved:
            assert new == old
        different += bool(moved)
    assert different >= 10


def test_the_absent_ends_and_the_witnesses_only_add_what_blocks() -> None:
    """The two other corrections let no graph pass that the former gate blocked.

    A coverage gap can go: a requirement with an absent child is now a parent, and it
    needs no test of its own. The broken link to this child then blocks in its place.
    """
    chance = random.Random(11)
    counts: Counter[str] = Counter()
    for _ in range(GENERATED_GRAPHS):
        built = _generated(chance)
        new = _document(built)
        old = python_rules.report_document(built, absent_ends_cut=True, any_ends=True, **INPUTS)
        assert new["blocked"] or not old["blocked"]
        assert all(link in new["unreadyEdges"] for link in old["unreadyEdges"])
        assert old["unwaivedOutcomes"] == new["unwaivedOutcomes"]
        broken = {
            link["to"]
            for link in new["unreadyEdges"]
            if link["kind"] == "Refines" and link["from"] not in built.node_ids()
        }
        gone = set(old["coverageGaps"]) - set(new["coverageGaps"])
        assert gone <= broken
        counts["different"] += new != old
        counts["gap replaced"] += bool(gone)
        counts["blocks only now"] += new["blocked"] and not old["blocked"]
    assert min(counts[name] for name in ("different", "gap replaced", "blocks only now")) >= 5


@pytest.mark.parametrize("built_by", [graph.build, _affirmed], ids=["pending", "affirmed"])
def test_the_stores_get_the_same_report_from_both_rules(
    built_by: Callable[..., graph.Graph], composed_config: Callable[..., Path]
) -> None:
    project = composed_config(runs={"clean": RUN_BUNDLE})
    for source in (StoreLoader(root=WOULD_BE_STORE), from_config(config.load(project.parent))):
        built = built_by(source)
        for revision in {node.revision for node in built.nodes_of_kind("TestOutcome")} | {"other"}:
            inputs = {"evaluation_date": TODAY, "current_revision": revision}
            assert _document(built, **inputs) == python_rules.report_document(built, **inputs)


@pytest.mark.skipif(
    not CASE.is_dir(),
    reason="The case of this project is not in this checkout: it is on a branch of its own.",
)
def test_the_case_of_this_project_gets_the_same_report_from_both_rules() -> None:
    built = graph.build(AffirmationStore(root=CASE))
    assert _document(built) == python_rules.report_document(built, **INPUTS)


# ── Behaviour that no requirement states ────────────────────────────────────


@pytest.mark.parametrize("state", [state for state in LinkState if state is not LinkState.ACTIVE])
def test_a_refines_link_that_is_not_active_also_makes_a_child(state: LinkState) -> None:
    """The parent needs no test of its own, although nobody has affirmed the child."""
    nodes, edges = covered_leaf("CHILD")
    built = build(
        [requirement("PARENT"), *nodes], [*edges, edge("Refines", "CHILD", "PARENT", state)]
    )
    report = gates.package_gate(
        built, evaluation_date=TODAY, current_revision="r1", rules=satisfaction.starter_rules()
    )
    assert report.coverage_gaps == frozenset()
    assert [link.state for link in report.unready_edges] == [state]
    assert satisfaction.evaluate(built, rules=satisfaction.starter_rules()).is_satisfied("PARENT")


@pytest.mark.parametrize(
    ("today", "blocked"),
    [
        (date(2025, 12, 31), False),
        (date(2026, 1, 1), False),
        (date(2026, 1, 2), True),
        (date(2026, 11, 1), True),
    ],
)
def test_a_waiver_is_valid_on_its_last_day(today: date, blocked: bool) -> None:
    nodes, edges = failing_leaf_fixture()
    built = build(
        [*nodes, waiver("WVR-1", expiry=date(2026, 1, 1))],
        [*edges, excuses("WVR-1", "run-1/TS-1")],
    )
    revision = built.node("run-1/TS-1").revision
    report = gates.package_gate(
        built, evaluation_date=today, current_revision=revision, rules=satisfaction.starter_rules()
    )
    assert report.blocked is blocked


@pytest.mark.parametrize("claimed", list(LinkState))
def test_a_strong_link_with_an_absent_end_is_broken_whatever_its_record_says(
    claimed: LinkState,
) -> None:
    nodes, edges = covered_leaf("R")
    for link in (edge("Implements", "GONE", "R", claimed), edge("Refines", "R", "GONE", claimed)):
        built = build(nodes, [*edges, link])
        report = gates.package_gate(
            built, evaluation_date=TODAY, current_revision="r1", rules=satisfaction.starter_rules()
        )
        (unready,) = report.unready_edges
        assert (unready.from_id, unready.to_id) == (link.from_id, link.to_id)
        assert unready.state is LinkState.BROKEN
        assert report.blocked


def test_an_active_link_from_an_absent_implementation_covers_nothing() -> None:
    nodes, edges = covered_leaf("R")
    without_code = [link for link in edges if link.kind != "Implements"]
    built = build(nodes, [*without_code, edge("Implements", "GONE", "R")])
    assert not satisfaction.evaluate(built, rules=satisfaction.starter_rules()).is_satisfied("R")


@pytest.mark.parametrize("confirmed", ["GONE", "R/impl"], ids=["absent", "no test"])
def test_an_outcome_must_confirm_a_test_in_the_graph(confirmed: str) -> None:
    """Satisfaction and the gate agree: the outcome is no evidence, and the leaf has a gap.

    The leaf has a "Verifies" link from the node that the outcome confirms, so an outcome
    that confirms any node would be sufficient.
    """
    nodes, edges = covered_leaf("R")
    moved = [link for link in edges if link.kind != "Confirms"]
    moved += [edge("Confirms", "R/outcome", confirmed), edge("Verifies", confirmed, "R")]
    built = build(nodes, moved)

    verdict = satisfaction.evaluate(built, rules=satisfaction.starter_rules())
    report = gates.package_gate(
        built, evaluation_date=TODAY, current_revision="r1", rules=satisfaction.starter_rules()
    )

    assert verdict.discarded_outcomes == report.discarded_outcomes == {"R/outcome"}
    assert not verdict.is_satisfied("R")
    assert report.coverage_gaps == {"R"}


def test_an_absent_test_is_not_confirmed_by_an_outcome_that_is_evidence_for_another() -> None:
    nodes, edges = covered_leaf("R")
    absent = [edge("Confirms", "R/outcome", "GONE"), edge("Verifies", "GONE", "R")]
    built = build(nodes, [*edges, *absent])
    report = gates.package_gate(
        built, evaluation_date=TODAY, current_revision="r1", rules=satisfaction.starter_rules()
    )
    assert not satisfaction.evaluate(built, rules=satisfaction.starter_rules()).is_satisfied("R")
    assert report.coverage_gaps == {"R"}


def test_an_evidence_link_with_an_absent_end_gives_no_finding() -> None:
    nodes, edges = covered_leaf("R")
    dangling = [
        edge("Confirms", "GONE", "R/spec"),
        edge("Witnesses", "GONE", "R/impl"),
        edge("Excuses", "GONE", "R/outcome"),
    ]
    built = build(nodes, [*edges, *dangling])
    report = gates.package_gate(
        built, evaluation_date=TODAY, current_revision="r1", rules=satisfaction.starter_rules()
    )
    assert report.diagnostics == ()


def test_only_a_requirement_has_a_gap() -> None:
    """A "Refines" link to an implementation is wrong, but it gives no coverage gap."""
    nodes, edges = covered_leaf("R")
    wrong = [
        edge("Refines", "R", "R/impl"),
        edge("Implements", "R/spec", "R/impl", LinkState.PENDING),
    ]
    built = build(nodes, [*edges, *wrong])
    report = gates.package_gate(
        built, evaluation_date=TODAY, current_revision="r1", rules=satisfaction.starter_rules()
    )
    assert report.coverage_gaps == frozenset()
    assert [link.to_id for link in report.unready_edges] == ["R/impl"]


# ── What the report can show, and what it cannot ────────────────────────────

SOME_GRAPH = build(
    [requirement("R"), requirement("S"), outcome("O", result=TestResult.PASSED)],
    [refines("S", "R")],
)


#: The entry points that rules must have. They find nothing in ``SOME_GRAPH``.
NOTHING = """
    satisfied(Item) :- node(Item, "Requirement").
    blocks(Item, "never") :- result(Item, "error").
"""


def _with_rules(rules: str) -> gates.CoverageReport:
    return gates.package_gate(SOME_GRAPH, **INPUTS, rules=NOTHING + rules)


GAP = '"the requirement\'s own coverage is incomplete"'
UNREADY = '"strong edge not active"'
EMPTY = '"the design set is empty"'
SKIPPED = '"outcome was skipped"'


@pytest.mark.parametrize("entry", ["blocks", "note"])
@pytest.mark.parametrize(
    "arguments",
    [
        '"GONE", "a reason of the project"',
        '7, "a reason of the project"',
        'link("R", "Refines", "S"), "a reason of the project"',
        'link(1, "Refines", 3), "a reason of the project"',
        f"7, {GAP}",
        f"scope, {GAP}",
        f'"GONE", {GAP}',
        f'"O", {GAP}',
        f'"R", {SKIPPED}',
        f'link("S", "Refines", "R"), {SKIPPED}',
        f'"R", {UNREADY}',
        f'link("R", "Refines", "S"), {UNREADY}',
        f'link("S", "Verifies", "R"), {UNREADY}',
        f'link(1, "Refines", 3), {UNREADY}',
        f'"scope", {EMPTY}',
        f'"R", {EMPTY}',
    ],
)
def test_a_finding_that_the_report_cannot_show_is_an_error(entry: str, arguments: str) -> None:
    """A correct finding beside it does not hide the one that has no place."""
    with pytest.raises(satisfaction.RulesError, match=rf"cannot show the finding {entry}\("):
        _with_rules(f'{entry}({arguments}). blocks("R", {GAP}).')


def test_the_rules_decide_whether_a_condition_blocks() -> None:
    link = 'link("S", "Refines", "R")'
    discarded = '"outcome discarded as incomplete evidence"'
    report = _with_rules(f'note({link}, {UNREADY}). note("R", {GAP}). blocks("O", {discarded}).')
    assert [(d.severity.value, d.condition, d.subject) for d in report.diagnostics] == [
        ("info", "strong edge not active", "S -> R (Refines)"),
        ("info", "the requirement's own coverage is incomplete", "R"),
        ("warning", "outcome discarded as incomplete evidence", "O"),
    ]
    assert report.blocked


def test_one_finding_under_both_entry_points_is_listed_two_times() -> None:
    report = _with_rules(f'note("R", {GAP}). blocks("R", {GAP}).')
    assert [d.severity.value for d in report.diagnostics] == ["warning", "info"]
    assert report.coverage_gaps == {"R"}


def test_an_unready_link_with_two_records_lists_each_record_that_is_not_active() -> None:
    states = [LinkState.PENDING, LinkState.ACTIVE, LinkState.BROKEN]
    link = refines("S", "R")
    records = [edge("Refines", link.from_id, link.to_id, state) for state in states]
    report = gates.package_gate(
        build([requirement("R"), requirement("S")], records),
        rules=satisfaction.starter_rules(),
        **INPUTS,
    )
    assert [record.state for record in report.unready_edges] == [states[0], states[2]]


def test_a_reason_of_a_project_is_shown_for_each_record_of_a_link() -> None:
    states = [LinkState.PENDING, LinkState.ACTIVE, LinkState.BROKEN]
    link = refines("S", "R")
    records = [edge("Refines", link.from_id, link.to_id, state) for state in states]
    built = build([requirement("R"), requirement("S")], records)
    rules = NOTHING + 'note(link(F, T, X), "seen") :- link(F, T, X, _).'
    report = gates.package_gate(built, **INPUTS, rules=rules)
    assert [d.detail for d in report.diagnostics] == ["active", "broken", "pending"]
    assert report.unready_edges == ()
    assert not report.blocked


def test_the_reasons_of_a_project_come_after_those_of_affirmatrix() -> None:
    report = _with_rules(
        f'note(scope, "b"). note("S", "a"). blocks("R", "a"). note(scope, "a"). note("R", {GAP}).'
    )
    assert [(d.condition, d.subject, d.severity.value) for d in report.diagnostics] == [
        ("the requirement's own coverage is incomplete", "R", "info"),
        ("a", "the scope", "info"),
        ("a", "R", "warning"),
        ("a", "S", "info"),
        ("b", "the scope", "info"),
    ]
    assert report.coverage_gaps == {"R"}
