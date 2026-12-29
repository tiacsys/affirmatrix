"""The satisfaction evaluator — requirement coverage by transitive closure.

A pure, deterministic, side-effect-free predicate over the typed graph, behind
one interface: evaluation repeats (SEG-SREQ-009) and leaves the graph unchanged
(SEG-SREQ-010).

**The rules are in the file** ``verdict.lp`` **beside this module** (ADR-0021).
:func:`evaluate` gives the graph and the text of this file to the rules engine
and reads the answer. No Python code here decides a verdict.

:func:`leaf_satisfied` and :func:`non_leaf_satisfied` state the leaf and
non-leaf rules (SEG-SREQ-006, SEG-SREQ-007) a second time, in Python. They are
not the source of the verdict. The package gate still asks them which
requirement has a gap of its own, and the developer tests compare them with
the rules in the file. They leave this package when the gate also uses the
rules.

Coverage is evaluated over the whole graph, never a partial scope
(SEG-SREQ-008): a parent cannot be declared satisfied while a child sits
outside the window being examined. The answer is a :class:`Verdict` — a value,
not a view — mapping every requirement to satisfied or not, alongside the
outcomes that were discarded on the way there.

Two boundaries worth stating, because the prototype crossed both:

* **Staleness is not a satisfaction concern.** A stale outcome is *discarded*
  when a package is generated, and blocks only if its removal opens a gap; it
  is not a coverage gap here.
* **An outcome counts as evidence only if it both confirms a specification and
  witnesses an implementation**; an incomplete outcome is discarded, not
  failed. Discarding is not forgiving — it becomes a gap wherever it leaves a
  specification uncovered — and it is not silent: every discarded outcome is
  named in the verdict.

A skipped outcome is absence of evidence. It does not cover a specification
and it does not fail one. The leaf rule leaves it out before it judges the
outcomes that remain (SEG-SREQ-006).

The evaluator assumes an acyclic refines relation, and the graph builder
refuses every other one (SEG-SREQ-004). The rules do not find a cycle: they
could report all requirements of a cycle as satisfied.

Iteration-0 backlog item B12 (SEG-SYS-002 and its decomposition).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib import resources
from types import MappingProxyType

from affirmatrix.graph import Graph
from affirmatrix.records import EdgeRecord, LinkState, TestResult
from affirmatrix.satisfaction._engine import RulesError, derive, facts_of

_REQUIREMENT = "Requirement"
_WAIVER = "Waiver"
_REFINES = "Refines"
_VERIFIES = "Verifies"
_IMPLEMENTS = "Implements"
_CONFIRMS = "Confirms"
_WITNESSES = "Witnesses"
_EXCUSES = "Excuses"

_RULES_FILE = "verdict.lp"
_SATISFIED = "satisfied"
_DISCARDED = "discarded"


@dataclass(frozen=True, slots=True)
class Verdict:
    """One evaluation's answer for every requirement in the graph.

    ``satisfaction`` maps each requirement's local identifier to its verdict —
    every requirement node, never a subset (SEG-SREQ-008). It carries no
    per-requirement reasons: attributing a gap to the leaf where coverage is
    missing is the gate evaluator's report to build, and a second telling of
    it here could disagree with the first.

    ``discarded_outcomes`` names every outcome set aside as incomplete, so the
    gap a discard opens is visible in the verdict rather than inferred from a
    leaf that went unsatisfied for no stated reason.
    """

    satisfaction: Mapping[str, bool]
    discarded_outcomes: frozenset[str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "satisfaction", MappingProxyType(dict(self.satisfaction)))
        object.__setattr__(self, "discarded_outcomes", frozenset(self.discarded_outcomes))

    def is_satisfied(self, local_id: str) -> bool:
        """This requirement's verdict, or ``KeyError`` if there is no such requirement.

        Raising is deliberate: answering ``False`` for an identifier the graph
        never held would make a typo indistinguishable from a real gap.
        """
        return self.satisfaction[local_id]


def evaluate(graph: Graph, rules: str | None = None) -> Verdict:
    """Every requirement's satisfaction, decided over the whole graph.

    :implements: SEG-SREQ-008
    :implements: SEG-SREQ-009
    :implements: SEG-SREQ-010
    :implements: SEG-SREQ-499
    :implements: SEG-SREQ-500

    ``rules`` is the text of a program in the language of ``verdict.lp``.
    Without it, the rules of affirmatrix apply. A requirement is satisfied if
    the rules derive ``satisfied`` for it, and all others are not satisfied.
    ``satisfied`` for anything that is not a requirement of the graph is
    ignored. The discarded outcomes are the items for which the rules derive
    ``discarded``. Rules that do not define this name discard nothing.

    The function raises :class:`RulesError` if the rules cannot be evaluated,
    or if they do not give exactly one answer.

    The verdict lists the requirements in the order of their identifiers, so
    nothing depends on the order in which the engine finds them. A graph with
    no requirement nodes yields an empty verdict rather than a refusal: an
    empty scope is the gate evaluator's alarm to raise (SEG-SREQ-045).
    """
    answer = derive(
        _package_rules() if rules is None else rules,
        facts_of(graph),
        (_SATISFIED, _DISCARDED),
    )
    requirement_ids = sorted(node.local_id for node in graph.nodes_of_kind(_REQUIREMENT))
    return Verdict(
        satisfaction={local_id: local_id in answer[_SATISFIED] for local_id in requirement_ids},
        discarded_outcomes=answer[_DISCARDED],
    )


def _package_rules() -> str:
    """The rules of affirmatrix: the text of ``verdict.lp`` in the installed package.

    :implements: SEG-SREQ-006
    :implements: SEG-SREQ-007
    :implements: SEG-SREQ-355
    :implements: SEG-SREQ-498

    The file implements the leaf rule, the non-leaf rule and the rule for
    confirming outcomes. A marker can only stand in a docstring, so the markers
    stand here, at the one place where the file enters the program.
    """
    return resources.files(__name__).joinpath(_RULES_FILE).read_text(encoding="utf-8")


def leaf_satisfied(graph: Graph, local_id: str) -> bool:
    """The leaf rule: a requirement nothing refines is satisfied when, and
    only when, it carries at least one active verifies edge, at least one
    active implements edge, and every test specification named by a verifies
    edge has at least one confirming outcome whose result is not skipped, with
    every confirming outcome whose result is not skipped either passed or
    excused by a waiver.

    This is not the source of the verdict: :func:`evaluate` uses the rules in
    ``verdict.lp``. The package gate still calls this function, and the
    developer tests compare it with the rules.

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
    return all(_specification_confirmed(graph, spec_id) for spec_id in specifications)


def non_leaf_satisfied(graph: Graph, local_id: str, child_satisfaction: Mapping[str, bool]) -> bool:
    """The non-leaf rule: a requirement something refines is satisfied when,
    and only when, every requirement refining it is satisfied and every
    verifies or implements edge it carries is active, regardless of whether
    the outcomes of the specifications those edges name have passed.

    This is not the source of the verdict: :func:`evaluate` uses the rules in
    ``verdict.lp``. The package gate still calls this function, and the
    developer tests compare it with the rules.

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


def _specification_confirmed(graph: Graph, spec_id: str) -> bool:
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
    confirming = [
        edge.from_id
        for edge in graph.incoming(spec_id, _CONFIRMS)
        if _is_evidence(graph, edge.from_id) and not _skipped(graph, edge.from_id)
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


def _is_evidence(graph: Graph, outcome_id: str) -> bool:
    """Whether an outcome is complete: it confirms a specification *and*
    witnesses an implementation.

    Presence of both edges, whatever their state: the evidence edges are
    machine-derived rather than affirmed, and suspicion deliberately stops at
    the evidence boundary, so an activeness test here would demand
    affirmations nothing in the process produces.
    """
    return bool(graph.outgoing(outcome_id, _CONFIRMS)) and bool(
        graph.outgoing(outcome_id, _WITNESSES)
    )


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


__all__ = ["RulesError", "Verdict", "evaluate", "leaf_satisfied", "non_leaf_satisfied"]
