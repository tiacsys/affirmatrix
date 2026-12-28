"""Shared pytest fixtures for the command-line and configuration test modules."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import gates, proof, satisfaction
from affirmatrix.graph import Graph

from . import python_rules

WOULD_BE_STORE = Path(__file__).resolve().parents[1] / "fixtures" / "would_be_store"


@pytest.fixture(autouse=True)
def _every_verdict_is_judged_two_times(monkeypatch: pytest.MonkeyPatch) -> None:
    """Compare each verdict and each report of the package gate with the rules in Python.

    The comparison covers every graph that a test or a command evaluates in this process
    with the rules of affirmatrix. It compares the whole report, as the JSON document. If
    the two answers differ, the evaluation fails.
    """
    evaluate = satisfaction.evaluate

    def compared(graph: Graph, rules: str | None = None) -> satisfaction.Verdict:
        verdict = evaluate(graph, rules)
        if rules is None:
            assert verdict == python_rules.evaluate(graph), "verdict.lp and Python disagree"
        return verdict

    package_gate = gates.package_gate

    def compared_gate(
        graph: Graph, *, evaluation_date: date, current_revision: str, rules: str | None = None
    ) -> gates.CoverageReport:
        inputs = {"evaluation_date": evaluation_date, "current_revision": current_revision}
        report = package_gate(graph, **inputs, rules=rules)
        if rules is None:
            expected = python_rules.report_document(graph, **inputs)
            assert proof.coverage_report_document(report) == expected
        return report

    monkeypatch.setattr(satisfaction, "evaluate", compared)
    monkeypatch.setattr(gates, "package_gate", compared_gate)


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
