"""The rules engine of satisfaction and of the package gate, and the comparison with Python.

The first part compares the rules in ``verdict.lp`` with the rules in Python
(``python_rules``) on generated graphs, on the fixture stores and on the case of this
project, if the checkout has it. The fixture in ``conftest.py`` compares the two for
every other graph that a developer test evaluates. The second part covers what the
engine does with identifiers and with rules that it cannot use. ``test_gate_findings``
compares the reports of the package gate on the same graphs.
"""

from __future__ import annotations

import random
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from affirmatrix import _rules, config, graph, records, satisfaction
from affirmatrix.case import AffirmationStore
from affirmatrix.records import LinkState, TestResult
from affirmatrix.satisfaction._facts import facts_of
from affirmatrix.sources.composed import from_config
from affirmatrix.sources.store import StoreLoader

from . import python_rules
from .test_satisfaction import build, covered_leaf, edge, refines, requirement

REPOSITORY = Path(__file__).resolve().parents[2]
CASE = REPOSITORY / "case"
WOULD_BE_STORE = REPOSITORY / "tests" / "fixtures" / "would_be_store"
RUN_BUNDLE = REPOSITORY / "tests" / "fixtures" / "run_bundles" / "clean"

GENERATED_GRAPHS = 1_500

#: The day and the revision for which the gate judges the generated graphs. The waivers
#: expire around this day, also in another month and in another year.
TODAY = date(2026, 3, 1)
REVISION = "r1"
EXPIRIES = (
    date(2025, 12, 31),
    date(2026, 2, 28),
    TODAY,
    date(2026, 3, 2),
    date(2026, 11, 1),
    date(2027, 1, 1),
)


def _judged_the_same(built: graph.Graph) -> satisfaction.Verdict:
    verdict = satisfaction.evaluate(built, rules=satisfaction.starter_rules())
    assert verdict == python_rules.evaluate(built)
    return verdict


# ── The rules in the file and the rules in Python ───────────────────────────


def _node(local_id: str, kind: str, chance: random.Random, disorder: float) -> records.NodeRecord:
    names = {
        "Requirement": ("contentHash",),
        "Implementation": ("apiHash", "bodyHash"),
        "TestSpecification": ("specHash", "implHash"),
        "TestOutcome": ("contentHash",),
        "Waiver": ("contentHash",),
    }[kind]
    anchor = records.ContentAnchor(b"\x01" * 32, "repository", "a.txt", "file")
    fields: dict = {}
    if kind == "TestOutcome":
        result = TestResult.PASSED
        if chance.random() < min(1, 4 * disorder):
            result = chance.choices(tuple(TestResult), weights=(6, 1, 1, 2))[0]
        revision = REVISION if chance.random() >= disorder else chance.choice(("r0", "R1"))
        fields = {"result": result, "revision": revision}
    if kind == "Waiver":
        fields = {"expiry": chance.choice(EXPIRIES), "approver": "A. Reviewer"}
    return records.NodeRecord(local_id, kind, dict.fromkeys(names, anchor), **fields)


def _generated(chance: random.Random) -> graph.Graph:
    """A small random graph: any state and result, absent nodes, and several parents.

    ``disorder`` is the chance that one detail is not as it is in a complete graph.
    Some graphs have little of it, so that satisfied requirements also occur.
    """
    disorder = chance.choice((0.02, 0.1, 0.4))
    kinds: dict[str, str] = {}
    edges: list[records.EdgeRecord] = []

    def link(kind: str, from_id: str, to_id: str) -> None:
        state = LinkState.ACTIVE
        if chance.random() < disorder:
            state = chance.choice(tuple(LinkState))
        edges.append(edge(kind, from_id, to_id, state))

    names = [f"R{number}" for number in range(chance.randint(1, 7))]
    kinds.update(dict.fromkeys(names, "Requirement"))
    for position, name in enumerate(names):
        # A child refines only earlier requirements, so there is never a cycle.
        for parent in chance.sample(names[:position], k=min(position, chance.randint(0, 2))):
            link("Refines", name, parent)
        for number in range(chance.choice((0, 1, 1, 1, 2))):
            test, code = f"{name}/T{number}", f"{name}/C{number}"
            kinds[test], kinds[code] = "TestSpecification", "Implementation"
            if chance.random() >= disorder:
                link("Verifies", test, name)
            if chance.random() >= disorder:
                link("Implements", code, name)
            for run in range(chance.choice((1, 1, 2))):
                outcome = f"{test}/O{run}"
                kinds[outcome] = "TestOutcome"
                if chance.random() >= disorder:
                    link("Confirms", outcome, test)
                if chance.random() >= disorder:
                    link("Witnesses", outcome, code)
                for number in range(chance.choices((0, 1, 2, 3), weights=(6, 2, 2, 1))[0]):
                    waiver = chance.choices(("Waiver", "Implementation", None), (6, 1, 1))[0]
                    if waiver is not None:
                        kinds[f"{outcome}/W{number}"] = waiver
                    link("Excuses", f"{outcome}/W{number}", outcome)

    # Links between items that do not fit, and links from an item that is absent. The
    # sorted order of the items keeps the refines relation without a cycle.
    items = sorted([*kinds, "ABSENT"])
    for _ in range(chance.randint(0, 3)):
        if chance.random() < disorder:
            to_id, from_id = sorted(chance.sample(items, k=2))
            kind = chance.choice(("Verifies", "Implements", "Confirms", "Witnesses", "Excuses"))
            link(kind, from_id, to_id)
    if chance.random() < disorder:
        kinds["STRAY"] = "Implementation"
        link("Refines", chance.choice(("ABSENT", "STRAY")), chance.choice(names))
    if chance.random() < disorder:
        repeated = chance.choice(edges) if edges else None
        if repeated is not None:
            link(repeated.kind, repeated.from_id, repeated.to_id)
    if chance.random() < disorder / 10:
        kinds = {name: kind for name, kind in kinds.items() if kind != "Requirement"}

    absent = {name for name in kinds if chance.random() < disorder / 5}
    nodes = [
        _node(name, kind, chance, disorder) for name, kind in kinds.items() if name not in absent
    ]
    return build(nodes, edges)


def test_generated_graphs_get_the_same_verdict_from_both_rules() -> None:
    chance = random.Random(7)
    answers: list[bool] = []
    states: set[LinkState] = set()
    results: set[TestResult | None] = set()
    for _ in range(GENERATED_GRAPHS):
        built = _generated(chance)
        answers += _judged_the_same(built).satisfaction.values()
        states |= {link.state for link in built.edges}
        results |= {node.result for node in built.nodes_of_kind("TestOutcome")}

    # The comparison says little if nearly all answers are equal or a value is missing.
    assert 0.2 < sum(answers) / len(answers) < 0.8
    assert states == set(LinkState)
    assert results == set(TestResult)


def _affirmed(source: records.RecordSource) -> graph.Graph:
    """The graph of a source, as if a person had affirmed every link."""
    edges = (
        replace(link, state=LinkState.ACTIVE, edge_hash=b"\x01" * 32) for link in source.edges()
    )
    return build(source.nodes(), edges)


@pytest.mark.parametrize("built_by", [graph.build, _affirmed], ids=["pending", "affirmed"])
def test_the_would_be_store_gets_the_same_verdict_from_both_rules(
    built_by: Callable[[records.RecordSource], graph.Graph],
) -> None:
    _judged_the_same(built_by(StoreLoader(root=WOULD_BE_STORE)))


@pytest.mark.parametrize("built_by", [graph.build, _affirmed], ids=["pending", "affirmed"])
def test_the_toolbox_evidence_gets_the_same_verdict_from_both_rules(
    built_by: Callable[[records.RecordSource], graph.Graph], composed_config: Callable[..., Path]
) -> None:
    project = composed_config(runs={"clean": RUN_BUNDLE})
    _judged_the_same(built_by(from_config(config.load(project.parent))))


@pytest.mark.skipif(
    not CASE.is_dir(),
    reason="The case of this project is not in this checkout: it is on a branch of its own.",
)
@pytest.mark.parametrize("uncovered", [0, 1], ids=["all leaves covered", "one leaf uncovered"])
def test_the_case_of_this_project_gets_the_same_verdict_from_both_rules(uncovered: int) -> None:
    """The case holds requirements only, so the test adds evidence to its leaves."""
    recorded = AffirmationStore(root=CASE)
    nodes, edges = list(recorded.nodes()), list(recorded.edges())
    parents = {link.to_id for link in edges if link.kind == "Refines"}
    leaves = sorted(
        node.local_id
        for node in nodes
        if node.kind == "Requirement" and node.local_id not in parents
    )
    for leaf in leaves[uncovered:]:
        (_, *evidence), links = covered_leaf(leaf)
        nodes += evidence
        edges += links

    verdict = _judged_the_same(build(nodes, edges))

    assert all(verdict.satisfaction.values()) == (uncovered == 0)


# ── Identifiers and answers ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    "local_id",
    [
        'a "quoted" name',
        "back\\slash",
        "line\nbreak",
        'x"). satisfied("y',
        "größe/名",
        "% note",
        "_",
    ],
)
def test_an_identifier_is_never_read_as_a_part_of_the_rules(local_id: str) -> None:
    nodes, edges = covered_leaf(local_id)
    verdict = satisfaction.evaluate(
        build([*nodes, requirement("y")], edges), rules=satisfaction.starter_rules()
    )
    assert verdict.satisfaction == {local_id: True, "y": False}


@pytest.mark.parametrize(
    ("local_id", "message"), [("a\0b", "NUL"), ("a\ud800b", "UTF-8")], ids=["nul", "surrogate"]
)
def test_an_identifier_that_clingo_cannot_read_is_refused(local_id: str, message: str) -> None:
    """clingo ends a text at a NUL character, so two identifiers could become one."""
    with pytest.raises(satisfaction.RulesError, match=message):
        satisfaction.evaluate(build([requirement(local_id)]), rules=satisfaction.starter_rules())


def test_the_verdict_lists_the_requirements_in_the_order_of_their_identifiers() -> None:
    names = ["R3", "R1", "R10", "R2"]
    verdict = satisfaction.evaluate(
        build([requirement(name) for name in names]), rules=satisfaction.starter_rules()
    )
    assert list(verdict.satisfaction) == sorted(names)


def test_satisfied_for_something_that_is_no_requirement_is_ignored() -> None:
    rules = 'satisfied("R"). satisfied("NOT-THERE"). satisfied(7). blocks("R", "why").'
    verdict = satisfaction.evaluate(build([requirement("R"), requirement("S")]), rules=rules)
    assert verdict.satisfaction == {"R": True, "S": False}
    assert verdict.discarded_outcomes == frozenset()


# ── Rules that the engine cannot use ────────────────────────────────────────

# The check of the language refuses most of these rules before the engine gets them. The
# engine must refuse them too, so these tests go around the check.


@pytest.mark.parametrize(
    ("rules", "message"),
    [
        ("satisfied(Item) :-\n  node(Item)) .", r"line 2:.*syntax error"),
        ("satisfied(Item) :- not node(Item, _).", "'Item' is unsafe"),
        ('#script (python)\nprint("ran")\n#end.', "python support not available"),
        ("a :- not b. b :- not a.", "more than one answer"),
        ('{satisfied("R")}. #minimize {1: satisfied("R")}.', "more than one answer"),
        ('{satisfied("R")}. #maximize {1: satisfied("R")}.', "more than one answer"),
        ('{satisfied("R")}. :~ satisfied("R"). [1]', "more than one answer"),
        ("a. :- a.", "no answer"),
        ("bad(Item) :- node(Item, _), Item + 1 > 0.", "operation undefined"),
        ('satisfied("R") :- not bad. bad :- X = 1 / 0.', "operation undefined"),
        ('satisfied("R") :- not bad. bad :- @check() = 1.', "function 'check' not found"),
        ('satisfied("R").\0 satisfied("S").', "NUL"),
        ('satisfied("\ud800").', "UTF-8"),
    ],
    ids=[
        "syntax",
        "unsafe",
        "script",
        "two answers",
        "minimize",
        "maximize",
        "weak constraint",
        "no answer",
        "operation",
        "division",
        "function",
        "nul",
        "surrogate",
    ],
)
def test_rules_that_cannot_be_used_raise_an_error_and_print_nothing(
    rules: str, message: str, capfd: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(satisfaction.RulesError, match=message):
        _rules.derive(rules, facts_of(build([requirement("R")])), ("satisfied",))
    assert capfd.readouterr() == ("", "")


def test_a_name_that_no_rule_derives_prints_nothing(capfd: pytest.CaptureFixture[str]) -> None:
    built = build([requirement("R"), requirement("S")], [refines("S", "R")])
    _rules.derive("satisfied(Item) :- unknown(Item).", facts_of(built), ("satisfied",))
    satisfaction.evaluate(built, rules=satisfaction.starter_rules())
    assert capfd.readouterr() == ("", "")


# ── The cost of the engine ──────────────────────────────────────────────────


def test_clingo_is_not_imported_until_rules_are_evaluated() -> None:
    """A command that needs no verdict does not pay for the import."""
    program = "import sys, affirmatrix.cli; sys.exit('clingo' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", program], check=False).returncode == 0
