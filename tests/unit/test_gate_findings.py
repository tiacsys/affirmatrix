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
    return dict(proof.coverage_report_document(gates.package_gate(built, **(inputs or INPUTS))))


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
    report = gates.package_gate(built, evaluation_date=TODAY, current_revision="r1")
    assert report.coverage_gaps == frozenset()
    assert [link.state for link in report.unready_edges] == [state]
    assert satisfaction.evaluate(built).is_satisfied("PARENT")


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
    report = gates.package_gate(built, evaluation_date=today, current_revision=revision)
    assert report.blocked is blocked


def test_a_broken_link_to_an_absent_node_is_no_finding() -> None:
    """The gate judges only links with two ends in the graph, as it did before."""
    nodes, edges = covered_leaf("R")
    built = build(nodes, [*edges, edge("Implements", "GONE", "R", LinkState.BROKEN)])
    report = gates.package_gate(built, evaluation_date=TODAY, current_revision="r1")
    assert report.unready_edges == ()


def test_only_a_requirement_has_a_gap() -> None:
    """A "Refines" link to an implementation is wrong, but it gives no coverage gap."""
    nodes, edges = covered_leaf("R")
    wrong = [
        edge("Refines", "R", "R/impl"),
        edge("Implements", "R/spec", "R/impl", LinkState.PENDING),
    ]
    built = build(nodes, [*edges, *wrong])
    report = gates.package_gate(built, evaluation_date=TODAY, current_revision="r1")
    assert report.coverage_gaps == frozenset()
    assert [link.to_id for link in report.unready_edges] == ["R/impl"]


# ── What the report can show, and what it cannot ────────────────────────────

SOME_GRAPH = build(
    [requirement("R"), requirement("S"), outcome("O", result=TestResult.PASSED)],
    [refines("S", "R")],
)


def _with_rules(rules: str) -> gates.CoverageReport:
    return gates.package_gate(SOME_GRAPH, **INPUTS, rules=rules)


GAP = '"the requirement\'s own coverage is incomplete"'
UNREADY = '"strong edge not active"'
EMPTY = '"the design set is empty"'
SKIPPED = '"outcome was skipped"'


@pytest.mark.parametrize("entry", ["blocks", "note"])
@pytest.mark.parametrize(
    "arguments",
    [
        '"R", "a reason that nobody knows"',
        '"R", 7',
        '"R", scope',
        f"7, {GAP}",
        f"scope, {GAP}",
        f'"GONE", {GAP}',
        f'"O", {GAP}',
        f'"R", {SKIPPED}',
        f'link("S", "Refines", "R"), {SKIPPED}',
        f'"R", {UNREADY}',
        f'link("R", "Refines", "S"), {UNREADY}',
        f'link("S", "Verifies", "R"), {UNREADY}',
        f'link("S", "Refines"), {UNREADY}',
        f"link(1, 2, 3), {UNREADY}",
        f'edge("S", "Refines", "R"), {UNREADY}',
        f'"scope", {EMPTY}',
        f'"R", {EMPTY}',
        f'("R", "S"), {GAP}',
        f"#sup, {GAP}",
        '"R"',
        f'"R", {GAP}, "more"',
    ],
)
def test_a_finding_that_the_report_cannot_show_is_an_error(entry: str, arguments: str) -> None:
    """A correct finding beside it does not hide the one that has no place."""
    with pytest.raises(satisfaction.RulesError, match=rf"cannot show the finding {entry}\("):
        _with_rules(f'{entry}({arguments}). blocks("R", {GAP}).')


def test_a_finding_without_arguments_is_an_error() -> None:
    with pytest.raises(satisfaction.RulesError, match="cannot show the finding blocks"):
        _with_rules("blocks.")


def test_the_rules_decide_whether_a_condition_blocks() -> None:
    link = 'link("S", "Refines", "R")'
    report = _with_rules(f'note({link}, {UNREADY}). note("R", {GAP}). blocks("O", {SKIPPED}).')
    assert [(d.severity.value, d.condition, d.subject) for d in report.diagnostics] == [
        ("info", "strong edge not active", "S -> R (Refines)"),
        ("info", "the requirement's own coverage is incomplete", "R"),
        ("warning", "outcome was skipped", "O"),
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
    report = gates.package_gate(build([requirement("R"), requirement("S")], records), **INPUTS)
    assert [record.state for record in report.unready_edges] == [states[0], states[2]]
