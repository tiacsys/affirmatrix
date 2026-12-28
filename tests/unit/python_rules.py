"""The rules of ``verdict.lp`` in Python, for a comparison.

The rules in ``verdict.lp`` decide what is satisfied and what blocks a proof (ADR-0021).
This module decides both a second time without them. Its code is the code that decided
before the rules were a program, and the developer tests compare the two answers. The
module never asks the rules engine, so an error in one of the two shows as a difference.

**Three differences are on purpose.** The former code had these defects, and this module
corrects them as the rules do. Each has a keyword that brings the former answer back.

- ``first_waiver_only``: the former gate read only the first waiver that it found for a
  failing outcome. An expired first waiver hid a valid second one, and the answer depended
  on the order of the links. Now any valid waiver is sufficient.
- ``absent_ends_cut``: the former gate left out every link with an absent end. So a strong
  link to or from an absent node did not block. Now such a link is broken, whatever its
  record says. The gate still leaves out the evidence links with an absent end.
- ``any_ends``: the former code accepted a "Confirms" link and a "Witnesses" link to any
  node, also to an absent one. Now they must lead to a test specification and to an
  implementation in the graph.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date

from affirmatrix import satisfaction
from affirmatrix.graph import Graph
from affirmatrix.records import EdgeRecord, LinkState, TestResult

_WAIVER = "Waiver"
_REFINES = "Refines"
_VERIFIES = "Verifies"
_IMPLEMENTS = "Implements"
_CONFIRMS = "Confirms"
_WITNESSES = "Witnesses"
_EXCUSES = "Excuses"
_STRONG = frozenset({_REFINES, _VERIFIES, _IMPLEMENTS})


def evaluate(graph: Graph) -> satisfaction.Verdict:
    """The verdict for every requirement, and the outcomes that are not complete."""
    graph = _with_broken_links(graph)
    requirement_ids = frozenset(node.local_id for node in graph.nodes_of_kind("Requirement"))
    verdicts: dict[str, bool] = {}
    for root_id in sorted(requirement_ids):
        _judge_subtree(graph, root_id, requirement_ids, verdicts)
    return satisfaction.Verdict(satisfaction=verdicts, discarded_outcomes=_discarded(graph))


def _judge_subtree(
    graph: Graph, root_id: str, requirement_ids: frozenset[str], verdicts: dict[str, bool]
) -> None:
    """Judge one requirement and everything under it, children first, without recursion."""
    stack = [root_id]
    while stack:
        current = stack[-1]
        if current in verdicts:
            stack.pop()
            continue
        refiners = {edge.from_id for edge in graph.incoming(current, "Refines")}
        waiting = sorted((refiners & requirement_ids) - verdicts.keys())
        if waiting:
            stack.extend(waiting)
            continue
        stack.pop()
        if refiners:
            verdicts[current] = non_leaf_satisfied(graph, current, verdicts)
        else:
            verdicts[current] = leaf_satisfied(graph, current)


def _with_broken_links(graph: Graph, *, leave_out: frozenset[str] = frozenset()) -> Graph:
    """The graph in which each link with an absent end is broken, or left out by its kind."""
    present = graph.node_ids()
    links = []
    for link in graph.edges:
        if link.from_id not in present or link.to_id not in present:
            if link.kind in leave_out:
                continue
            link = replace(link, state=LinkState.BROKEN)
        links.append(link)
    return graph.with_edges(links)


def _discarded(graph: Graph, *, any_ends: bool = False) -> frozenset[str]:
    """Every outcome that does not both confirm a test and witness an implementation."""
    return frozenset(
        node.local_id
        for node in graph.nodes_of_kind("TestOutcome")
        if not _is_evidence(graph, node.local_id, any_ends)
    )


def leaf_satisfied(graph: Graph, local_id: str, *, any_ends: bool = False) -> bool:
    """The leaf rule: a requirement nothing refines is satisfied when, and
    only when, it carries at least one active verifies edge, at least one
    active implements edge, and every test specification named by a verifies
    edge has at least one confirming outcome whose result is not skipped, with
    every confirming outcome whose result is not skipped either passed or
    excused by a waiver.

    Every specification a verifies edge names is a verifying specification,
    whatever the edge's state: the state gates whether the edge counts as
    coverage, not whether the specification it names owes evidence. Releasing
    a specification because its edge went suspect would let suspicion quietly
    shrink what the leaf must show.

    The outcome clause is a universal with an existence obligation, not the
    existential it used to be: a specification with no confirming outcome at
    all never satisfies vacuously, and one passing outcome sitting beside an
    unwaived failing one no longer satisfies either — every confirming
    outcome must clear the bar itself. "Confirming" still means what the
    discard rule below already means by it: an outcome counts only once it
    both confirms this specification and witnesses an implementation: an
    incomplete outcome is discarded, not counted either way, so it neither
    satisfies nor fails a specification it hangs off. A skipped outcome is
    left out the same way, before the existence test and before the universal.
    It does not satisfy a specification, and it does not fail one. A waiver
    does not change this, because a waiver excuses a failing outcome and no
    other.
    """
    verifying = graph.incoming(local_id, _VERIFIES)
    if not _any_active(verifying):
        return False
    if not _any_active(graph.incoming(local_id, _IMPLEMENTS)):
        return False
    specifications = {edge.from_id for edge in verifying}
    return all(_specification_confirmed(graph, spec_id, any_ends) for spec_id in specifications)


def non_leaf_satisfied(graph: Graph, local_id: str, child_satisfaction: Mapping[str, bool]) -> bool:
    """The non-leaf rule: a requirement something refines is satisfied when,
    and only when, every requirement refining it is satisfied and every
    verifies or implements edge it carries is active, regardless of whether
    the outcomes of the specifications those edges name have passed.

    The children's verdicts are taken as given, which is what keeps this a
    predicate rather than a traversal. A refiner absent from those verdicts —
    a node that is not a requirement, say — counts as unsatisfied, never as
    skipped: a parent must not come out green because one of its declared
    children could not be judged.
    """
    children = _refiners(graph, local_id)
    if not all(child_satisfaction.get(child, False) for child in children):
        return False
    direct = graph.incoming(local_id, _VERIFIES) + graph.incoming(local_id, _IMPLEMENTS)
    return all(_active(edge) for edge in direct)


def _refiners(graph: Graph, local_id: str) -> frozenset[str]:
    """The nodes that declare themselves refinements of this requirement."""
    return frozenset(edge.from_id for edge in graph.incoming(local_id, _REFINES))


def _any_active(edges: Iterable[EdgeRecord]) -> bool:
    return any(_active(edge) for edge in edges)


def _active(edge: EdgeRecord) -> bool:
    """Whether this edge counts as coverage: active, and nothing else.

    Every other state fails the same test the same way — pending blocks
    satisfaction exactly like suspicion, by not being active.
    """
    return edge.state is LinkState.ACTIVE


def _specification_confirmed(graph: Graph, spec_id: str, any_ends: bool) -> bool:
    """Whether this specification's evidence satisfies the leaf rule.

    At least one evidence-valid outcome that was not skipped must confirm this
    specification. Every one that does must either have passed or be excused
    by a waiver. A skipped outcome is not counted at all.
    The universal closes the hole the old existential left open: one passing
    outcome beside an unwaived failing one no longer satisfies, and a
    specification with no confirming outcome at all never satisfies
    vacuously — an empty ``all()`` would otherwise answer ``True``, so the
    existence check comes first and stands on its own.
    """
    if not any_ends and not _of_kind(graph, spec_id, "TestSpecification"):
        return False
    confirming = [
        edge.from_id
        for edge in graph.incoming(spec_id, _CONFIRMS)
        if _is_evidence(graph, edge.from_id, any_ends) and not _skipped(graph, edge.from_id)
    ]
    if not confirming:
        return False
    return all(
        _passing(graph, outcome_id) or _excused(graph, outcome_id) for outcome_id in confirming
    )


def _excused(graph: Graph, outcome_id: str) -> bool:
    """Whether a waiver excuses this outcome.

    Presence, not state: the excusing edge (``Excuses``, Waiver to
    TestOutcome, per ``case/schema/edge-excuses.schema.json``) is evidence,
    like ``Confirms`` and ``Witnesses``, and can never be affirmed active — so
    excusal reads as a Waiver record reached through an incoming excusing
    edge, whatever that edge's own recorded state happens to be. An excusing
    edge whose Waiver record is absent from the graph excuses nothing: the
    waiver itself must be present, not merely declared.
    """
    return any(
        _waiver_present(graph, edge.from_id) for edge in graph.incoming(outcome_id, _EXCUSES)
    )


def _waiver_present(graph: Graph, local_id: str) -> bool:
    """Whether a Waiver record with this identifier is actually in the graph."""
    try:
        node = graph.node(local_id)
    except KeyError:
        return False
    return node.kind == _WAIVER


def _is_evidence(graph: Graph, outcome_id: str, any_ends: bool) -> bool:
    """Whether this outcome confirms a specification and witnesses an implementation.

    Either edge alone is an incomplete outcome. It is discarded rather than counted
    against anything. Both must be in the graph, and each must be of its kind.

    The state of the two edges does not matter. Nobody affirms them, so a test for
    active would demand affirmations that nothing in the process produces.
    """
    if any_ends:
        return bool(
            graph.outgoing(outcome_id, _CONFIRMS) and graph.outgoing(outcome_id, _WITNESSES)
        )
    return any(
        _of_kind(graph, edge.to_id, "TestSpecification")
        for edge in graph.outgoing(outcome_id, _CONFIRMS)
    ) and any(
        _of_kind(graph, edge.to_id, "Implementation")
        for edge in graph.outgoing(outcome_id, _WITNESSES)
    )


def _of_kind(graph: Graph, local_id: str, kind: str) -> bool:
    return local_id in graph.node_ids() and graph.node(local_id).kind == kind


def _passing(graph: Graph, outcome_id: str) -> bool:
    """Whether this outcome records a pass.

    An outcome the graph has no node for — a confirms edge dangling from an
    absent record — is a claim with no result to read, and not passing.
    """
    try:
        node = graph.node(outcome_id)
    except KeyError:
        return False
    return node.result is TestResult.PASSED


def _skipped(graph: Graph, outcome_id: str) -> bool:
    """Whether this outcome records a skip.

    An outcome the graph has no node for has no result to read, so it is not
    a skip. It stays among the confirming outcomes and fails as not passing,
    exactly as before.
    """
    try:
        node = graph.node(outcome_id)
    except KeyError:
        return False
    return node.result is TestResult.SKIPPED


# ── The package gate ────────────────────────────────────────────────────────


def report_document(
    graph: Graph,
    *,
    evaluation_date: date,
    current_revision: str,
    first_waiver_only: bool = False,
    absent_ends_cut: bool = False,
    any_ends: bool = False,
) -> dict[str, object]:
    """The whole report of the package gate, in the form of its JSON document."""
    stale = {
        outcome.local_id
        for outcome in graph.nodes_of_kind("TestOutcome")
        if outcome.revision != current_revision
    }
    every_kind = frozenset(link.kind for link in graph.edges)
    corrected = _with_broken_links(
        graph, leave_out=every_kind if absent_ends_cut else every_kind - _STRONG
    )
    judged = _without(corrected, stale)
    requirements = judged.nodes_of_kind("Requirement")
    unready = sorted(
        (
            edge
            for edge in judged.edges
            if edge.kind in _STRONG and edge.state is not LinkState.ACTIVE
        ),
        key=lambda edge: (edge.kind, edge.from_id, edge.to_id),
    )
    gaps = sorted(
        node.local_id for node in requirements if not _covered(judged, node.local_id, any_ends)
    )
    failing = {
        outcome.local_id
        for outcome in judged.nodes_of_kind("TestOutcome")
        if outcome.result in (TestResult.FAILED, TestResult.ERROR)
    }
    excused = {
        outcome_id
        for outcome_id in failing
        if _validly_excused(judged, outcome_id, evaluation_date, first_waiver_only)
    }
    skipped = {
        outcome.local_id
        for outcome in judged.nodes_of_kind("TestOutcome")
        if outcome.result is TestResult.SKIPPED
    }
    found = [
        ("warning", "strong edge not active", f"{e.from_id} -> {e.to_id} ({e.kind})", e.state.value)
        for e in unready
    ]
    whole = [] if requirements else ["the scope"]
    for severity, condition, subjects in (
        ("warning", "the requirement's own coverage is incomplete", gaps),
        ("warning", "the design set is empty", whole),
        ("warning", "failing outcome is not excused by a valid waiver", failing - excused),
        (
            "info",
            "outcome discarded as incomplete evidence",
            _discarded(judged, any_ends=any_ends),
        ),
        ("info", "failing outcome is excused by a valid waiver", excused),
        ("info", "outcome was skipped", skipped),
        ("info", "outcome's recorded revision differs from the current revision", stale),
    ):
        found += [(severity, condition, subject, "") for subject in sorted(subjects)]
    return {
        "unreadyEdges": [
            {"from": e.from_id, "to": e.to_id, "kind": e.kind, "state": e.state.value}
            for e in unready
        ],
        "coverageGaps": gaps,
        "staleOutcomes": sorted(stale),
        "discardedOutcomes": sorted(_discarded(judged, any_ends=any_ends)),
        "unwaivedOutcomes": sorted(failing - excused),
        "excusedOutcomes": sorted(excused),
        "skippedOutcomes": sorted(skipped),
        "designSetEmpty": not requirements,
        "diagnostics": [
            dict(zip(("severity", "condition", "subject", "detail"), finding, strict=True))
            for finding in found
        ],
        "blocked": any(severity == "warning" for severity, *_ in found),
    }


def _without(graph: Graph, stale: set[str]) -> Graph:
    """The graph without the stale outcomes and their links."""
    ends = {end for link in graph.edges for end in (link.from_id, link.to_id)}
    return graph.restricted_to((graph.node_ids() | ends) - stale)


def _covered(graph: Graph, local_id: str, any_ends: bool) -> bool:
    """Whether the own links of a requirement are sufficient, with all its children satisfied."""
    refiners = _refiners(graph, local_id)
    if refiners:
        return non_leaf_satisfied(graph, local_id, dict.fromkeys(refiners, True))
    return leaf_satisfied(graph, local_id, any_ends=any_ends)


def _validly_excused(
    graph: Graph, outcome_id: str, evaluation_date: date, first_waiver_only: bool
) -> bool:
    waivers = [
        graph.node(edge.from_id)
        for edge in graph.incoming(outcome_id, _EXCUSES)
        if _waiver_present(graph, edge.from_id)
    ]
    if first_waiver_only:
        waivers = waivers[:1]
    return any(waiver.expiry >= evaluation_date for waiver in waivers)
