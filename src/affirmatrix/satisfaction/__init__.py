"""The satisfaction evaluator — requirement coverage by transitive closure.

A pure, deterministic, side-effect-free predicate over the typed graph, behind
one interface: evaluation repeats (SEG-SREQ-009) and leaves the graph unchanged
(SEG-SREQ-010).

**The rules are in the file** ``verdict.lp`` **beside this module** (ADR-0021).
:func:`derive` gives a graph and the text of this file to the rules engine and
returns what the rules derive. No Python code here decides a verdict.
:func:`evaluate` reads from the answer what is satisfied, and the package gate
(:mod:`affirmatrix.gates`) reads what blocks a proof. The developer tests hold the
same rules in Python and compare the answers.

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

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date
from importlib import resources
from types import MappingProxyType

from affirmatrix import _rules
from affirmatrix._rules import RulesError, Term, Value, written
from affirmatrix.graph import Graph
from affirmatrix.satisfaction._facts import facts_of

_REQUIREMENT = "Requirement"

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
    answer = derive(graph, (_SATISFIED, _DISCARDED), rules=rules)
    satisfied = _identifiers(answer[_SATISFIED])
    requirement_ids = sorted(node.local_id for node in graph.nodes_of_kind(_REQUIREMENT))
    return Verdict(
        satisfaction={local_id: local_id in satisfied for local_id in requirement_ids},
        discarded_outcomes=_identifiers(answer[_DISCARDED]),
    )


def _identifiers(statements: Collection[tuple[Value, ...]]) -> frozenset[str]:
    """The items of the statements with exactly one argument that is a text."""
    return frozenset(
        arguments[0]
        for arguments in statements
        if len(arguments) == 1 and isinstance(arguments[0], str)
    )


def derive(
    graph: Graph,
    names: Collection[str],
    *,
    rules: str | None = None,
    current_revision: str | None = None,
    evaluation_date: date | None = None,
) -> Mapping[str, frozenset[tuple[Value, ...]]]:
    """For each of ``names``, the arguments with which the rules derive it for this graph.

    ``rules`` is the text of a program. Without it, the rules of affirmatrix apply. All
    names come from one run of the rules. The two last arguments are inputs that only
    the package gate gives. Raises :class:`RulesError` as :func:`evaluate` does.
    """
    facts = facts_of(graph, current_revision=current_revision, evaluation_date=evaluation_date)
    return _rules.derive(_package_rules() if rules is None else rules, facts, names)


def _package_rules() -> str:
    """The rules of affirmatrix: the text of ``verdict.lp`` in the installed package.

    :implements: SEG-SREQ-006
    :implements: SEG-SREQ-007
    :implements: SEG-SREQ-043
    :implements: SEG-SREQ-044
    :implements: SEG-SREQ-045
    :implements: SEG-SREQ-060
    :implements: SEG-SREQ-061
    :implements: SEG-SREQ-063
    :implements: SEG-SREQ-067
    :implements: SEG-SREQ-199
    :implements: SEG-SREQ-355
    :implements: SEG-SREQ-356
    :implements: SEG-SREQ-498
    :implements: SEG-SREQ-501

    The file implements the rules of satisfaction and the conditions of the package
    gate. A marker can only stand in a docstring, so the markers stand here, at the one
    place where the file enters the program.
    """
    return resources.files(__name__).joinpath(_RULES_FILE).read_text(encoding="utf-8")


__all__ = ["RulesError", "Term", "Value", "Verdict", "derive", "evaluate", "written"]
