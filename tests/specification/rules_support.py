"""Shared helpers of the verification suites for the starter rules.

Not a specification. The modules that realize specifications import these
helpers: literal records for a small graph in memory, the report of the package
gate as plain values, and a way to ask a changed copy of the package.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import affirmatrix
from affirmatrix import gates, graph, records, satisfaction
from affirmatrix.records import LinkState, TestResult

EVALUATION_DATE = date(2026, 6, 1)
CURRENT_REVISION = "r1"
AFFIRMED = hashlib.sha256(b"an edge hash, not recomputed here").digest()

#: Every state of a link except active.
NOT_ACTIVE = tuple(state for state in LinkState if state is not LinkState.ACTIVE)

Records = tuple[list[records.NodeRecord], list[records.EdgeRecord]]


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


def requirement(local_id: str) -> records.NodeRecord:
    return _node(local_id, "Requirement", ("contentHash",))


def specification(local_id: str) -> records.NodeRecord:
    return _node(local_id, "TestSpecification", ("specHash", "implHash"))


def implementation(local_id: str) -> records.NodeRecord:
    return _node(local_id, "Implementation", ("apiHash", "bodyHash"))


def outcome(
    local_id: str, result: TestResult, revision: str = CURRENT_REVISION
) -> records.NodeRecord:
    return _node(local_id, "TestOutcome", ("contentHash",), result=result, revision=revision)


def waiver(local_id: str, expiry: date) -> records.NodeRecord:
    return _node(local_id, "Waiver", ("contentHash",), expiry=expiry, approver="A. Reviewer")


def link(
    kind: str, from_id: str, to_id: str, state: LinkState = LinkState.ACTIVE
) -> records.EdgeRecord:
    """One link. Nobody has affirmed a pending link, so it holds no hash."""
    affirmed = None if state is LinkState.PENDING else AFFIRMED
    return records.EdgeRecord(from_id, to_id, kind, state, affirmed)


def covered(local_id: str, result: TestResult = TestResult.PASSED) -> Records:
    """One requirement with a test, an implementation and one complete outcome.

    Their identifiers are the one of the requirement, with ``/spec``, ``/code``
    and ``/outcome`` at the end.
    """
    spec, code, run = f"{local_id}/spec", f"{local_id}/code", f"{local_id}/outcome"
    nodes = [requirement(local_id), specification(spec), implementation(code), outcome(run, result)]
    links = [
        link("Verifies", spec, local_id),
        link("Implements", code, local_id),
        link("Confirms", run, spec),
        link("Witnesses", run, code),
    ]
    return nodes, links


def in_state(
    links: Iterable[records.EdgeRecord], kind: str, to_id: str, state: LinkState
) -> list[records.EdgeRecord]:
    """The same links, with the ``kind`` links to ``to_id`` in another state."""
    return [
        link(kind, each.from_id, to_id, state) if (each.kind, each.to_id) == (kind, to_id) else each
        for each in links
    ]


def build(
    nodes: Iterable[records.NodeRecord], links: Iterable[records.EdgeRecord] = ()
) -> graph.Graph:
    return graph.build(_Source(nodes, links))


def gate(built: graph.Graph, **options: Any) -> gates.CoverageReport:
    """The report of the package gate. ``rules`` is the one option, instead of the starter rules."""
    options.setdefault("rules", satisfaction.starter_rules())
    return gates.package_gate(
        built, evaluation_date=EVALUATION_DATE, current_revision=CURRENT_REVISION, **options
    )


def blocking(report: gates.CoverageReport) -> list[tuple[str, str]]:
    """Each finding that blocks, as its condition and its subject, in a fixed order."""
    return sorted(
        (str(d.condition), d.subject) for d in report.diagnostics if d.severity.blocks_package
    )


def informing(report: gates.CoverageReport) -> list[tuple[str, str]]:
    """Each finding that only informs, as its condition and its subject, in a fixed order."""
    return sorted(
        (str(d.condition), d.subject) for d in report.diagnostics if not d.severity.blocks_package
    )


def ask_a_copy(
    folder: Path, rules: str, question: str, file: str = "satisfaction/verdict.lp"
) -> Any:
    """The answer of a copy of the package in which ``rules`` replaces the content of ``file``.

    ``question`` is Python code that prints its answer as JSON. A separate process
    runs it. PYTHONPATH comes before the installed packages, so the process imports
    the copy.
    """
    package = folder / "affirmatrix"
    shutil.copytree(Path(affirmatrix.__file__).parent, package)
    (package / file).write_text(rules, encoding="utf-8")

    tests = Path(__file__).resolve().parents[1]
    answer = subprocess.run(
        [sys.executable, "-c", f"import affirmatrix\nprint(affirmatrix.__file__)\n{question}"],
        cwd=folder,
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(folder), str(tests)])},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert answer.returncode == 0, answer.stderr
    imported, result = answer.stdout.split("\n", 1)
    assert Path(imported).samefile(package / "__init__.py")
    return json.loads(result)
