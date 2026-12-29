"""Shared pytest fixtures for the command-line and configuration test modules."""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable, Iterator
from datetime import date
from functools import cached_property
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import drift, gates, graph, proof, satisfaction
from affirmatrix.graph import Graph
from affirmatrix.records import EdgeRecord, NodeRecord, RecordSource

from . import python_rules, python_states

WOULD_BE_STORE = Path(__file__).resolve().parents[1] / "fixtures" / "would_be_store"


class _Replayed:
    """A record source that asks another one at most once for each stream."""

    def __init__(self, source: RecordSource) -> None:
        self._source = source

    @cached_property
    def _nodes(self) -> tuple[NodeRecord, ...]:
        return tuple(self._source.nodes())

    @cached_property
    def _edges(self) -> tuple[EdgeRecord, ...]:
        return tuple(self._source.edges())

    def nodes(self) -> Iterator[NodeRecord]:
        return iter(self._nodes)

    def edges(self) -> Iterator[EdgeRecord]:
        return iter(self._edges)


@pytest.fixture(autouse=True)
def _every_state_is_derived_two_times(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compare each derivation of the suspect detector with the rules in Python.

    The comparison covers each derivation that a test or a command asks for in this
    process: the nodes, the edges with their order, states and hashes, and the vanished
    edges. If one side refuses, the other one must refuse with the same text.
    """
    derive = drift.derive

    def compared(
        *, recorded: RecordSource, current: RecordSource, earlier: Iterable[EdgeRecord] = ()
    ) -> drift.Derivation:
        inputs = {
            "recorded": _Replayed(recorded),
            "current": _Replayed(current),
            "earlier": tuple(earlier),
        }
        try:
            derivation = derive(**inputs)
        except (drift.DriftError, graph.GraphError) as error:
            with pytest.raises(type(error)) as refusal:
                python_states.derive(**inputs)
            assert str(refusal.value) == str(error)
            raise
        assert derivation == python_states.derive(**inputs), "core.lp and Python disagree"
        return derivation

    monkeypatch.setattr(drift, "derive", compared)


@pytest.fixture(autouse=True)
def _every_verdict_is_judged_two_times(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compare each verdict and each report of the package gate with the rules in Python.

    The comparison covers every graph that a test or a command evaluates in this process
    with the starter rules. It compares the whole report, as the JSON document. If
    the two answers differ, the evaluation fails.
    """
    evaluate = satisfaction.evaluate

    def compared(graph: Graph, rules: satisfaction.Rules | str) -> satisfaction.Verdict:
        verdict = evaluate(graph, rules)
        if _of_affirmatrix(rules):
            assert verdict == python_rules.evaluate(graph), "verdict.lp and Python disagree"
        return verdict

    package_gate = gates.package_gate

    def compared_gate(
        graph: Graph,
        *,
        evaluation_date: date,
        current_revision: str,
        rules: satisfaction.Rules | str,
    ) -> gates.CoverageReport:
        inputs = {"evaluation_date": evaluation_date, "current_revision": current_revision}
        report = package_gate(graph, **inputs, rules=rules)
        if _of_affirmatrix(rules):
            expected = python_rules.report_document(graph, **inputs)
            assert proof.coverage_report_document(report) == expected
        return report

    monkeypatch.setattr(satisfaction, "evaluate", compared)
    monkeypatch.setattr(gates, "package_gate", compared_gate)


def _of_affirmatrix(rules: satisfaction.Rules | str) -> bool:
    """Whether these are the starter rules. A case holds its own copy, so the content decides."""
    content = rules.encode("utf-8", "surrogatepass") if isinstance(rules, str) else rules.content
    return content == satisfaction.starter_rules().content


@pytest.fixture
def would_be_store_copy(tmp_path: Path) -> Path:
    """A private copy of the would-be store fixture, safe for a test to mutate.

    The drift-detection exercise depends on editing content between two
    reads; a shared, checked-in fixture must never be the thing a test
    edits, so every test that needs to mutate content gets its own copy
    under ``tmp_path``.
    """
    target = tmp_path / "would_be_store"
    shutil.copytree(WOULD_BE_STORE, target)
    return target


TOOLBOX_EVIDENCE = Path(__file__).resolve().parents[1] / "fixtures" / "toolbox_evidence"
RUN_BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "run_bundles"
CLEAN_BUNDLE = RUN_BUNDLES / "clean"


@pytest.fixture
def composed_config(tmp_path: Path) -> Callable[..., Path]:
    """A factory for the configuration of ``tmp_path/case`` over the toolbox evidence fixture.

    It returns the path of the project layer. Nothing is copied and nothing under
    the fixture is written. The repository is the fixture's ``sources`` tree, where
    the extractor finds the C files Doxygen names, and the source directory of the
    requirements is a path under it that need not exist. ``runs`` are the
    verification runs to declare, by name.
    """

    def write(
        *,
        repository: Path | None = None,
        source: Path | None = None,
        requirements: bool = True,
        content: bool = True,
        implementations: bool = True,
        runs: dict[str, Path | None] | None = None,
    ) -> Path:
        evidence = TOOLBOX_EVIDENCE
        block: dict = {}
        if requirements:
            block["requirements"] = {
                "export": str(evidence / "needs" / "requirement-specification" / "needs.json"),
                "types": ["requirement", "top_requirement"],
                "source-folder": str(
                    source or evidence / "sources" / "doc" / "requirement-specification"
                ),
            }
        if content:
            block["specifications"] = {
                "export": str(evidence / "needs" / "test-specification" / "needs.json"),
                "doxygen": str(evidence / "xml" / "dox-safe-data-testspec"),
            }
        if content and implementations:
            block["implementations"] = {
                "export": str(evidence / "needs" / "api-traceability" / "needs.json"),
                "doxygen": str(evidence / "xml" / "dox-safe-data-api"),
            }
        return case_configuration.write(
            tmp_path / "case",
            repositories={"toolbox": repository or evidence / "sources"},
            repository="toolbox",
            runs=runs,
            tested="toolbox",
            **block,
        )

    return write
