"""Verification suite for the rules of satisfaction, as a program that a person can read.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The
tests build small graphs in memory from literal records. They ask the
satisfaction evaluator for its verdict, with the starter rules or with
rules of their own, and they compare the verdict with an answer written here.

The tests use no name of the inputs of the rules, because these names can still
change. They use only the entry point ``satisfied``, with the local identifier
of the requirement as a string.

One test changes the file of the rules. It does this in a copy of the package,
which a separate Python process imports.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterable, Iterator
from importlib import resources
from pathlib import Path

import pytest

import affirmatrix
from affirmatrix import graph, records, satisfaction
from affirmatrix.records import LinkState, TestResult

AFFIRMED = hashlib.sha256(b"an edge hash, not recomputed here").digest()
LEVELS = 5_000

#: Rules in two steps, so that ``satisfied`` is a result and not only a given fact. Rules need
#: a rule for ``blocks`` too. This one never gives a finding.
ONLY_THE_UNCOVERED_LEAF = """
chosen("SREQ-UNCOVERED").
satisfied(Item) :- chosen(Item).
blocks(Item, "nobody chose this requirement") :- satisfied(Item), not chosen(Item).
"""

#: Says which package it imported, and the verdict of this package on the mixed graph.
ASK_THE_COPY = """
import json
import affirmatrix
from affirmatrix import satisfaction
from specification.test_satisfaction_rules import _mixed_graph
verdict = satisfaction.evaluate(_mixed_graph(), satisfaction.starter_rules())
print(json.dumps([affirmatrix.__file__, dict(verdict.satisfaction)]))
"""


class _Source:
    def __init__(
        self, nodes: Iterable[records.NodeRecord], edges: Iterable[records.EdgeRecord]
    ) -> None:
        self._nodes, self._edges = tuple(nodes), tuple(edges)

    def nodes(self) -> Iterator[records.NodeRecord]:
        return iter(self._nodes)

    def edges(self) -> Iterator[records.EdgeRecord]:
        return iter(self._edges)


def _node(local_id: str, kind: str, names: tuple[str, ...], **fields) -> records.NodeRecord:
    anchors = {
        name: records.ContentAnchor(
            digest=hashlib.sha256(name.encode("utf-8")).digest(),
            repository="the-source-repo",
            path="pkg/module.py",
            locator="file",
        )
        for name in names
    }
    return records.NodeRecord(local_id, kind, anchors, **fields)


def _requirement(local_id: str) -> records.NodeRecord:
    return _node(local_id, "Requirement", ("contentHash",))


def _edge(kind: str, from_id: str, to_id: str) -> records.EdgeRecord:
    return records.EdgeRecord(from_id, to_id, kind, LinkState.ACTIVE, AFFIRMED)


def _covered_leaf(
    local_id: str, result: TestResult = TestResult.PASSED
) -> tuple[list[records.NodeRecord], list[records.EdgeRecord]]:
    """One requirement with a test, an implementation and one complete outcome."""
    spec, code, outcome = f"{local_id}/spec", f"{local_id}/code", f"{local_id}/outcome"
    nodes = [
        _requirement(local_id),
        _node(spec, "TestSpecification", ("specHash", "implHash")),
        _node(code, "Implementation", ("apiHash", "bodyHash")),
        _node(outcome, "TestOutcome", ("contentHash",), result=result, revision="r1"),
    ]
    edges = [
        _edge("Verifies", spec, local_id),
        _edge("Implements", code, local_id),
        _edge("Confirms", outcome, spec),
        _edge("Witnesses", outcome, code),
    ]
    return nodes, edges


def _mixed_graph() -> graph.Graph:
    """Two trees and one leaf: one tree is satisfied, the other tree and the leaf are not."""
    passed_nodes, passed_edges = _covered_leaf("SREQ-PASSED")
    failed_nodes, failed_edges = _covered_leaf("SREQ-FAILED", TestResult.FAILED)
    nodes = [
        _requirement("SYS-GOOD"),
        _requirement("SYS-BAD"),
        _requirement("SREQ-UNCOVERED"),
        *passed_nodes,
        *failed_nodes,
    ]
    edges = [
        _edge("Refines", "SREQ-PASSED", "SYS-GOOD"),
        _edge("Refines", "SREQ-PASSED", "SYS-BAD"),
        _edge("Refines", "SREQ-FAILED", "SYS-BAD"),
        *passed_edges,
        *failed_edges,
    ]
    return graph.build(_Source(nodes, edges))


def _chain(bottom: str, *, covered: bool) -> graph.Graph:
    """One requirement on each of ``LEVELS`` levels; only the lowest one can have evidence."""
    names = [f"SREQ-{level}" for level in range(LEVELS - 1)] + [bottom]
    leaf_nodes, leaf_edges = _covered_leaf(bottom) if covered else ([_requirement(bottom)], [])
    nodes = [_requirement(name) for name in names[:-1]] + leaf_nodes
    edges = [
        _edge("Refines", child, parent) for parent, child in zip(names, names[1:], strict=False)
    ]
    return graph.build(_Source(nodes, edges + leaf_edges))


def _verdict_of_a_copy(folder: Path, rules: str) -> dict[str, bool]:
    """The verdict of a copy of the package in which ``rules`` replaces verdict.lp."""
    package = folder / "affirmatrix"
    shutil.copytree(Path(affirmatrix.__file__).parent, package)
    (package / "satisfaction" / "verdict.lp").write_text(rules, encoding="utf-8")

    # PYTHONPATH comes before the installed packages, so the process imports the copy.
    tests = Path(__file__).resolve().parents[1]
    answer = subprocess.run(
        [sys.executable, "-c", ASK_THE_COPY],
        cwd=folder,
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(folder), str(tests)])},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert answer.returncode == 0, answer.stderr
    imported, satisfied = json.loads(answer.stdout)
    assert Path(imported).samefile(package / "__init__.py")
    return satisfied


def test_the_file_of_the_package_holds_the_rules_that_decide_satisfaction(tmp_path: Path) -> None:
    """The file verdict.lp of the package holds the rules that decide satisfaction.

    A graph has a parent with one satisfied child, a parent with one satisfied
    and one unsatisfied child, and a leaf without evidence. The test evaluates
    this graph three times:

    - With the starter rules of the installed package.
    - With the text of its file ``satisfaction/verdict.lp``.
    - With the starter rules of a copy of the package. In the copy, other rules
      replace the content of ``verdict.lp``. These rules derive ``satisfied``
      only for the leaf without evidence.

    The first two verdicts report the first parent and its child as satisfied,
    and all other requirements as not satisfied. The verdict of the copy
    reports only the leaf without evidence as satisfied.

    :verifies: SEG-SREQ-498
    :test-id: SEG-TS-650
    """
    rules = resources.files("affirmatrix.satisfaction").joinpath("verdict.lp").read_text("utf-8")
    built = _mixed_graph()
    expected = {
        "SYS-GOOD": True,
        "SREQ-PASSED": True,
        "SYS-BAD": False,
        "SREQ-FAILED": False,
        "SREQ-UNCOVERED": False,
    }

    assert satisfaction.evaluate(built, rules=satisfaction.starter_rules()).satisfaction == expected
    assert satisfaction.evaluate(built, rules=rules).satisfaction == expected
    assert _verdict_of_a_copy(tmp_path, ONLY_THE_UNCOVERED_LEAF) == {
        name: name == "SREQ-UNCOVERED" for name in expected
    }


def test_only_the_requirement_that_the_rules_derive_is_satisfied() -> None:
    """Exactly the requirement for which the rules derive satisfied is satisfied.

    A graph has five requirements. The starter rules satisfy two of
    them, and they do not satisfy a leaf without evidence. The test evaluates
    the graph with rules of its own, which derive the entry point ``satisfied``
    for this leaf only. The verdict reports this leaf as satisfied. It reports
    the other four requirements as not satisfied.

    :verifies: SEG-SREQ-499
    :test-id: SEG-TS-651
    """
    verdict = satisfaction.evaluate(_mixed_graph(), rules=ONLY_THE_UNCOVERED_LEAF)

    assert verdict.satisfaction == {
        "SREQ-UNCOVERED": True,
        "SYS-GOOD": False,
        "SREQ-PASSED": False,
        "SYS-BAD": False,
        "SREQ-FAILED": False,
    }


@pytest.mark.parametrize("covered", [True, False], ids=["covered", "uncovered"])
def test_every_requirement_in_a_chain_of_5000_levels_gets_the_correct_answer(
    covered: bool,
) -> None:
    """Every requirement in a chain with 5,000 levels gets the correct answer.

    A graph has 5,000 requirements in one chain. Each one, except the highest,
    refines the requirement one level higher. The test evaluates two such
    graphs. In the first graph, the lowest requirement has a test, an
    implementation and a passed outcome, and the verdict reports all 5,000
    requirements as satisfied. In the second graph, the lowest requirement has
    no evidence, and the verdict reports all 5,000 requirements as not
    satisfied.

    :verifies: SEG-SREQ-500
    :test-id: SEG-TS-652
    """
    verdict = satisfaction.evaluate(
        _chain("SREQ-LOWEST", covered=covered), rules=satisfaction.starter_rules()
    )

    assert len(verdict.satisfaction) == LEVELS
    assert set(verdict.satisfaction.values()) == {covered}


@pytest.mark.parametrize("refiner", ["absent", "no-requirement"])
def test_a_refiner_that_is_absent_or_no_requirement_is_an_unsatisfied_child(refiner: str) -> None:
    """A refining node that is absent or no requirement counts as an unsatisfied child.

    A parent has one satisfied child, and the verdict reports the parent as
    satisfied. Then the test adds a second active Refines link to the parent.
    In one case, the link comes from a node that is not in the graph. In the
    other case, it comes from an implementation. In each case, the verdict
    reports the parent as not satisfied, and the first child as satisfied.

    :verifies: SEG-SREQ-007
    :test-id: SEG-TS-653
    """
    nodes, edges = _covered_leaf("SREQ-PASSED")
    nodes.append(_requirement("SYS-1"))
    edges.append(_edge("Refines", "SREQ-PASSED", "SYS-1"))
    before = satisfaction.evaluate(
        graph.build(_Source(nodes, edges)), rules=satisfaction.starter_rules()
    )

    if refiner == "no-requirement":
        nodes.append(_node(refiner, "Implementation", ("apiHash", "bodyHash")))
    edges.append(_edge("Refines", refiner, "SYS-1"))
    after = satisfaction.evaluate(
        graph.build(_Source(nodes, edges)), rules=satisfaction.starter_rules()
    )

    assert before.satisfaction == {"SYS-1": True, "SREQ-PASSED": True}
    assert after.satisfaction == {"SYS-1": False, "SREQ-PASSED": True}
