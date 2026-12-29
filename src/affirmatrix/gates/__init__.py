"""The gate evaluator — reporting a guarded action as blocked.

While any condition of a gate is unmet, the action that gate guards is blocked
(SEG-SYS-006). Iteration 0 implements the **package gate** only, whose output
is the coverage report: structural gaps reported at the leaf where coverage is
actually missing rather than up the ancestor chain, the worklist of every
in-scope strong edge that is not active — including pending and broken, which
affirmation cannot resolve — a stale-outcomes listing, a skipped-outcomes
listing, and the overall status.

The commit gate and the release gate are deferred past iteration 0: the commit
gate's conditions are all extraction conditions and record production is
deferred, and the release gate needs a sealed package and a release to check.

The gate judges and reports; it does not enforce. It takes the graph the
caller built as its scope and does no scope collection of its own — walking
strong edges to decide what is reachable is the proof generator's item
(SEG-SREQ-036). Every finding becomes a
:class:`~affirmatrix.diagnostics.Diagnostic`.

**The conditions are rules in the file** ``verdict.lp`` **of**
:mod:`affirmatrix.satisfaction` (ADR-0021, SEG-SREQ-501). The rules derive
``blocks(Item, Reason)`` for a finding that blocks, and ``note(Item, Reason)`` for a
finding that only informs. This module gives the rules the graph, the current
revision and the day, and puts each finding in its place in the report. It decides no
condition and no severity. A finding with ``blocks`` is a warning: it blocks the
package, never a commit. A finding with ``note`` is information. If the report has no
place for a finding, the gate gives no report (SEG-SREQ-504).

**The rules of a project** have reasons of their own. Such a reason is the condition of
its finding, unchanged (SEG-SREQ-517). It can stand for each item of the graph, each
link and the whole scope. The eight typed findings of the report stay for the conditions of
affirmatrix, and a finding of a project is only among the diagnostics.

**The closed condition vocabulary (SEG-SREQ-064, SEG-SREQ-065).** Each file of rules has a
closed set of reasons, because a reason is a text in the file. With the rules of
affirmatrix, every diagnostic carries one of eight fixed :class:`Condition`
values — never an occurrence-specific sentence built on the fly. Anything
that varies from one occurrence of the same condition to the next — which
state an edge is in, say — travels on
:attr:`~affirmatrix.diagnostics.Diagnostic.detail` instead, kept apart so the
condition itself stays a member of a set a reader can enumerate once and
recognise everywhere. Not every finding has such a detail to give: the stale
finding names only the outcome, because the two revisions being compared
live elsewhere already — the recorded one on the outcome record, the current
one in the caller's own input — and repeating either here would be a second
telling of a fact this report does not otherwise hold. The set lives here,
in the component the two requirements name, rather than in
:mod:`affirmatrix.diagnostics`: that module is shared, occurrence-free
vocabulary with no component's conditions in it, never a requirement
subject, and declaring a gate's own closed set there would make it one.

**Links with an absent end.** A strong link with an end that is absent from the graph
is broken, whatever its record says, and it blocks (SEG-SREQ-043). An evidence link with
an absent end is left out before the rules run: it is no evidence, and nobody can affirm
it.

**Staleness (SEG-SREQ-063, SEG-SREQ-067).** :func:`package_gate` takes the current
revision of the implementation repository as an explicit keyword, exactly like
``evaluation_date``: an external input, never read from the graph. The rules leave
an outcome of another revision out of everything else, so it is reported once, as
the stale finding. This is more than SEG-SREQ-063 says, which speaks only of the
specification that the outcome confirms.

**SEG-SREQ-059, only half realized.** A waiver is valid only when unexpired
*and* its approver is authorised. The rules check only the first half. The
second needs a roster of authorised approvers that does not exist yet, so
SEG-SREQ-059 carries no ``:implements:`` marker: it would claim a check that
nothing here performs. Until then, an unexpired waiver from an unauthorised
approver excuses an outcome.

Iteration-0 backlog item B15.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from typing import NamedTuple

from affirmatrix import satisfaction, taxonomy
from affirmatrix.diagnostics import Diagnostic, Severity
from affirmatrix.graph import Graph
from affirmatrix.records import EdgeRecord, LinkState, NodeRecord, TestResult
from affirmatrix.satisfaction import Rules, RulesError, Term, Value

_REQUIREMENT = "Requirement"
_TEST_OUTCOME = "TestOutcome"
_WAIVER = "Waiver"
_EXCUSES = "Excuses"
_CONFIRMS, _TEST_SPECIFICATION = "Confirms", "TestSpecification"
_WITNESSES, _IMPLEMENTATION = "Witnesses", "Implementation"

#: The entry points of the rules, and the item that stands for the whole scope.
_BLOCKS = "blocks"
_NOTE = "note"
_LINK = "link"
_SCOPE = Term("scope")


class Condition(StrEnum):
    """Every condition that the rules of affirmatrix can report (SEG-SREQ-064).

    One member per gate condition, occurrence-independent by construction —
    the varying part of an occurrence, an edge's own state, lives on
    :attr:`~affirmatrix.diagnostics.Diagnostic.detail` instead (SEG-SREQ-065);
    not every condition has such a detail to give. Declared here, not in
    :mod:`affirmatrix.diagnostics`: see the module docstring for why owning
    the set is this component's, not the shared vocabulary's.
    """

    UNREADY_EDGE = "strong edge not active"
    COVERAGE_GAP = "the requirement's own coverage is incomplete"
    EMPTY_DESIGN_SET = "the design set is empty"
    UNWAIVED_FAILING_OUTCOME = "failing outcome is not excused by a valid waiver"
    EXCUSED_FAILING_OUTCOME = "failing outcome is excused by a valid waiver"
    DISCARDED_OUTCOME = "outcome discarded as incomplete evidence"
    SKIPPED_OUTCOME = "outcome was skipped"
    STALE_OUTCOME = "outcome's recorded revision differs from the current revision"


#: The places of the report, in the order in which it lists the findings: the condition,
#: and the kind of node that its item must be. Two conditions have no node as item.
_NODE_KINDS: dict[Condition, str | None] = {
    Condition.UNREADY_EDGE: None,
    Condition.COVERAGE_GAP: _REQUIREMENT,
    Condition.EMPTY_DESIGN_SET: None,
    Condition.UNWAIVED_FAILING_OUTCOME: _TEST_OUTCOME,
    Condition.DISCARDED_OUTCOME: _TEST_OUTCOME,
    Condition.EXCUSED_FAILING_OUTCOME: _TEST_OUTCOME,
    Condition.SKIPPED_OUTCOME: _TEST_OUTCOME,
    Condition.STALE_OUTCOME: _TEST_OUTCOME,
}
_CONDITIONS = frozenset(_NODE_KINDS)
#: The severity of a finding in a report that nobody took from the rules.
_USUAL_SEVERITY = {
    condition: Severity.WARNING
    if condition
    in (
        Condition.UNREADY_EDGE,
        Condition.COVERAGE_GAP,
        Condition.EMPTY_DESIGN_SET,
        Condition.UNWAIVED_FAILING_OUTCOME,
    )
    else Severity.INFO
    for condition in _NODE_KINDS
}
_POSITIONS = {condition: position for position, condition in enumerate(_NODE_KINDS)}


class Finding(NamedTuple):
    """One finding of the rules: the condition, and the item on which it was found.

    The condition is a member of :class:`Condition` or a reason of a project. The item is a
    link, nothing for the whole scope, or the identifier of a node.
    """

    condition: Condition | str
    item: str | EdgeRecord | None = None

    @property
    def subject(self) -> str:
        """The item, as a diagnostic names it."""
        if self.item is None:
            return "the scope"
        if isinstance(self.item, EdgeRecord):
            return f"{self.item.from_id} -> {self.item.to_id} ({self.item.kind})"
        return self.item

    @property
    def detail(self) -> str:
        """What varies between two findings with this condition: the state of a link.

        :implements: SEG-SREQ-065
        """
        return self.item.state.value if isinstance(self.item, EdgeRecord) else ""

    @property
    def order(self) -> tuple[int, str, tuple[str, ...]]:
        """The place in the report: by condition, then by kind and ends, or by identifier.

        The reasons of a project come last, in the order of their texts.
        """
        item = (self.item or "",)
        if isinstance(self.item, EdgeRecord):
            item = (self.item.kind, self.item.from_id, self.item.to_id)
        if isinstance(self.condition, Condition):
            return _POSITIONS[self.condition], "", item
        return len(_POSITIONS), self.condition, (*item, self.detail)


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """The package gate's report: eight typed findings, those of a project, and severities.

    ``severities`` holds what the rules gave: a finding under ``blocks`` is a warning, and
    a finding under ``note`` is information. The findings with a reason of a project are
    only here. A finding of the eight fields that is not in it has the usual
    severity of its condition. That is only for a report that is built by hand:
    :func:`package_gate` gives the severity of every finding.
    """

    unready_edges: tuple[EdgeRecord, ...]
    coverage_gaps: frozenset[str]
    stale_outcomes: frozenset[str]
    discarded_outcomes: frozenset[str]
    unwaived_outcomes: frozenset[str]
    excused_outcomes: frozenset[str]
    skipped_outcomes: frozenset[str]
    design_set_empty: bool
    severities: frozenset[tuple[Finding, Severity]] = frozenset()

    @property
    def findings(self) -> tuple[Finding, ...]:
        """Every finding, in the order of the report."""
        edges = (Finding(Condition.UNREADY_EDGE, edge) for edge in self.unready_edges)
        whole = [Finding(Condition.EMPTY_DESIGN_SET)] if self.design_set_empty else []
        items = {
            Condition.COVERAGE_GAP: self.coverage_gaps,
            Condition.UNWAIVED_FAILING_OUTCOME: self.unwaived_outcomes,
            Condition.DISCARDED_OUTCOME: self.discarded_outcomes,
            Condition.EXCUSED_FAILING_OUTCOME: self.excused_outcomes,
            Condition.SKIPPED_OUTCOME: self.skipped_outcomes,
            Condition.STALE_OUTCOME: self.stale_outcomes,
        }
        named = (Finding(condition, item) for condition in items for item in items[condition])
        others = {one for one, _ in self.severities if not isinstance(one.condition, Condition)}
        return tuple(sorted((*edges, *whole, *named, *others), key=lambda finding: finding.order))

    @property
    def diagnostics(self) -> tuple[Diagnostic, ...]:
        """Every finding, as one flat sequence of diagnostics in the order of the report.

        :implements: SEG-SREQ-064

        Every condition is one member of :class:`Condition` or one reason in the rules of a
        project, and whatever varies by occurrence is in ``detail`` (SEG-SREQ-065).
        If the rules give one finding under both entry points, it is listed two times, first
        as a warning.
        """
        return tuple(
            Diagnostic(severity, finding.condition, finding.subject, finding.detail)
            for finding in self.findings
            for severity in self._severities_of(finding)
        )

    def _severities_of(self, finding: Finding) -> list[Severity]:
        given = [
            severity
            for severity in (Severity.WARNING, Severity.INFO)
            if (finding, severity) in self.severities
        ]
        return given or [_USUAL_SEVERITY[finding.condition]]

    @property
    def blocked(self) -> bool:
        """Whether this scope is blocked: any diagnostic whose severity blocks the package.

        :implements: SEG-SREQ-042
        """
        return any(diagnostic.severity.blocks_package for diagnostic in self.diagnostics)


def package_gate(
    graph: Graph,
    *,
    evaluation_date: date,
    current_revision: str,
    rules: Rules | str | None = None,
) -> CoverageReport:
    """Evaluate the package gate over a scope, judging and reporting only.

    :implements: SEG-SREQ-502
    :implements: SEG-SREQ-503
    :implements: SEG-SREQ-504

    ``graph`` is the scope the caller built; the gate does no scope collection
    of its own (SEG-SREQ-036).

    ``evaluation_date`` is the caller-supplied "today" a waiver's expiry is
    judged against (SEG-SREQ-059's expiry half), and ``current_revision`` is the
    current revision of the implementation repository, against which the revision of
    every test outcome is compared. Both are required and never defaulted: a gate that
    read the clock or a repository itself could not repeat its own verdict on a later
    call over the same graph.

    ``rules`` is as for :func:`affirmatrix.satisfaction.evaluate`. Raises
    :class:`~affirmatrix.satisfaction.RulesError` if the rules are refused, if
    they do not give exactly one answer, or if they derive a finding that the report
    cannot show, or one with a reason of affirmatrix that is not true. Raises
    ``ValueError`` if one of the two inputs is ``None``: without a revision, no outcome is
    stale for the rules, and an old result would count as evidence.
    """
    if current_revision is None or evaluation_date is None:
        raise ValueError("the package gate needs a current revision and an evaluation date")
    judged = _judged(graph)
    answer = satisfaction.derive(
        judged,
        (_BLOCKS, _NOTE),
        rules=rules,
        current_revision=current_revision,
        evaluation_date=evaluation_date,
    )
    severities = frozenset(
        (finding, severity)
        for entry, severity in ((_BLOCKS, Severity.WARNING), (_NOTE, Severity.INFO))
        for arguments in answer[entry]
        for finding in _shown(judged, entry, arguments)
    )
    found = {finding for finding, _ in severities}
    for finding in sorted(found, key=lambda one: (one.condition, one.subject)):
        if not _is_true(judged, finding, evaluation_date, current_revision):
            raise RulesError(
                f"the rules give the finding {str(finding.condition)!r} for {finding.subject}, "
                "and this is not true. A reason of affirmatrix states a fact about the graph. "
                "Choose a text of your own for something else"
            )

    def items(condition: Condition) -> frozenset[str]:
        return frozenset(finding.item for finding in found if finding.condition is condition)

    return CoverageReport(
        unready_edges=tuple(
            sorted(
                (e for e in judged.edges if Finding(Condition.UNREADY_EDGE, e) in found),
                key=lambda edge: (edge.kind, edge.from_id, edge.to_id),
            )
        ),
        coverage_gaps=items(Condition.COVERAGE_GAP),
        stale_outcomes=items(Condition.STALE_OUTCOME),
        discarded_outcomes=items(Condition.DISCARDED_OUTCOME),
        unwaived_outcomes=items(Condition.UNWAIVED_FAILING_OUTCOME),
        excused_outcomes=items(Condition.EXCUSED_FAILING_OUTCOME),
        skipped_outcomes=items(Condition.SKIPPED_OUTCOME),
        design_set_empty=Finding(Condition.EMPTY_DESIGN_SET) in found,
        severities=severities,
    )


def _is_true(graph: Graph, finding: Finding, evaluation_date: date, current_revision: str) -> bool:
    """Whether the graph confirms the fact that the reason of the finding states.

    :implements: SEG-SREQ-554

    A project decides whether a finding blocks, but it cannot say something false with the
    words of affirmatrix. A coverage gap is a judgement, and so is each reason of a project.
    """
    condition, item = finding.condition, finding.item
    if condition is Condition.UNREADY_EDGE:
        strong = item.kind in taxonomy.propagating_edge_kinds()
        return strong and item.state is not LinkState.ACTIVE
    if condition is Condition.EMPTY_DESIGN_SET:
        return not graph.nodes_of_kind(_REQUIREMENT)
    if _NODE_KINDS.get(condition) != _TEST_OUTCOME:
        return True
    outcome = graph.node(item)
    if condition is Condition.STALE_OUTCOME:
        return outcome.revision != current_revision
    if condition is Condition.SKIPPED_OUTCOME:
        return outcome.result is TestResult.SKIPPED
    if condition is Condition.DISCARDED_OUTCOME:
        return not (
            _leads_to(graph, item, _CONFIRMS, _TEST_SPECIFICATION)
            and _leads_to(graph, item, _WITNESSES, _IMPLEMENTATION)
        )
    failing = outcome.result in (TestResult.FAILED, TestResult.ERROR)
    excused = excusing_waiver(graph, item, evaluation_date) is not None
    return failing and excused is (condition is Condition.EXCUSED_FAILING_OUTCOME)


def _leads_to(graph: Graph, from_id: str, edge_kind: str, node_kind: str) -> bool:
    ends = (_kind_of(graph, edge.to_id) for edge in graph.outgoing(from_id, edge_kind))
    return node_kind in ends


def excusing_waiver(graph: Graph, outcome_id: str, evaluation_date: date) -> NodeRecord | None:
    """The waiver that excuses this outcome on this day, or ``None``.

    Of several valid waivers, it is the one with the smallest identifier, so the answer does
    not depend on the order of the links. An expired waiver excuses nothing.
    """
    for waiver_id in sorted({edge.from_id for edge in graph.incoming(outcome_id, _EXCUSES)}):
        try:
            waiver = graph.node(waiver_id)
        except KeyError:
            continue
        if waiver.kind == _WAIVER and waiver.expiry >= evaluation_date:
            return waiver
    return None


def _judged(graph: Graph) -> Graph:
    """The graph that the rules judge: see "Links with an absent end" in the module docstring."""
    strong = taxonomy.propagating_edge_kinds()
    return graph.with_edges(
        replace(edge, state=LinkState.BROKEN) if graph.has_absent_end(edge) else edge
        for edge in graph.edges
        if edge.kind in strong or not graph.has_absent_end(edge)
    )


def _shown(graph: Graph, entry: str, arguments: tuple[Value, ...]) -> list[Finding]:
    """The findings of the report for one statement of the rules.

    A statement for which the report has no place is an error, never left out.
    """
    found = _found(graph, arguments)
    if not found:
        raise RulesError(
            f"the report of the package gate cannot show the finding {Term(entry, arguments)}. "
            "A finding needs an item of the graph and a reason that fits this item"
        )
    return found


def _found(graph: Graph, arguments: tuple[Value, ...]) -> list[Finding]:
    """The findings for one statement of the rules, or none if the report has no place for it.

    :implements: SEG-SREQ-506
    :implements: SEG-SREQ-517

    The state of a link comes from the graph, whatever the rules say about it. One link can
    have several records, because the graph builder does not refuse a repeated link. A
    finding is then shown for each record. An unready edge is shown for the records that are
    not active.
    """
    if len(arguments) != 2 or not isinstance(arguments[1], str) or not arguments[1]:
        return []
    item, reason = arguments
    if reason not in _CONDITIONS:
        if item == _SCOPE:
            return [Finding(reason)]
        if isinstance(item, Term):
            return [Finding(reason, edge) for edge in _records_of_link(graph, item)]
        return [Finding(reason, item)] if _kind_of(graph, item) else []
    condition = Condition(reason)
    if condition is Condition.EMPTY_DESIGN_SET:
        return [Finding(condition)] if item == _SCOPE else []
    if condition is Condition.UNREADY_EDGE:
        edges = _records_of_link(graph, item)
        unready = [edge for edge in edges if edge.state is not LinkState.ACTIVE]
        return [Finding(condition, edge) for edge in unready or edges]
    return [Finding(condition, item)] if _kind_of(graph, item) == _NODE_KINDS[condition] else []


def _kind_of(graph: Graph, item: Value) -> str | None:
    try:
        return graph.node(item).kind
    except KeyError:
        return None


def _records_of_link(graph: Graph, item: Value) -> list[EdgeRecord]:
    if not isinstance(item, Term) or item.name != _LINK or len(item.arguments) != 3:
        return []
    from_id, kind, to_id = item.arguments
    return [edge for edge in graph.outgoing(from_id, kind) if edge.to_id == to_id]


__all__ = ["Condition", "CoverageReport", "Finding", "excusing_waiver", "package_gate"]
