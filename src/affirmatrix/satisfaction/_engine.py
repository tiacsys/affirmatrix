"""The rules engine: a graph as facts, and the answer that rules give for them.

This is the only module that imports clingo (ADR-0021). It knows nothing about
satisfaction or the gate. It translates a graph into facts, gives the facts and the text
of the rules to clingo, and returns what the rules derive for a name.

* **The facts are symbols, not text.** An identifier can hold a quotation mark or a
  backslash. Nothing parses it, so it cannot change the program.
* **clingo is imported when rules are evaluated**, not when this module is imported.
  A command that needs no verdict does not pay for it.
* **No output of clingo reaches the user.** clingo writes its messages to standard
  error by default. Here they go into a list, and each of them becomes a
  :class:`RulesError`.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping
from datetime import date
from typing import TYPE_CHECKING, NamedTuple

from affirmatrix.graph import Graph
from affirmatrix.records import LinkState

if TYPE_CHECKING:
    import clingo

#: The first option suppresses only one message: that no rule derives a name. This is
#: normal, for example for ``result`` in a graph without outcomes. The second option asks
#: for two answers, so that rules with more than one answer are found. The third option is
#: necessary for this: rules can ask for a best answer, for example with ``#minimize``, and
#: clingo then stops after the best one.
_CLINGO_OPTIONS = ("--warn=no-atom-undefined", "--models=2", "--opt-mode=ignore")


class RulesError(Exception):
    """Rules or identifiers that clingo cannot use, or rules without exactly one answer."""


#: One value in a statement: a text, a number, or a name with arguments.
type Value = str | int | Term


class Term(NamedTuple):
    """A name with arguments, for example ``node("SREQ-1", "Requirement")``.

    A fact is one, and so is an argument such as ``link("A", "Refines", "B")``. A
    constant such as ``scope`` is a name without arguments.
    """

    name: str
    arguments: tuple[Value, ...] = ()

    def __str__(self) -> str:
        if not self.arguments:
            return self.name
        return f"{self.name}({', '.join(map(written, self.arguments))})"


def written(value: Value) -> str:
    """The value as a message shows it: a text has quotation marks."""
    return repr(value) if isinstance(value, str) else str(value)


def facts_of(
    graph: Graph, *, current_revision: str | None = None, evaluation_date: date | None = None
) -> Iterator[Term]:
    """The whole graph as facts, with the names that ``verdict.lp`` describes.

    A link with an end that is absent from the graph is broken, also if its record says
    something else.
    """
    for local_id in sorted(graph.node_ids()):
        node = graph.node(local_id)
        yield Term("node", (local_id, node.kind))
        if node.result is not None:
            yield Term("result", (local_id, node.result.value))
        if node.revision is not None:
            yield Term("revision", (local_id, node.revision))
        if node.expiry is not None:
            yield Term("expiry", (local_id, _day(node.expiry)))
    for edge in graph.edges:
        state = LinkState.BROKEN if graph.has_absent_end(edge) else edge.state
        yield Term("link", (edge.from_id, edge.kind, edge.to_id, state.value))
    if current_revision is not None:
        yield Term("current_revision", (current_revision,))
    if evaluation_date is not None:
        yield Term("evaluation_date", (_day(evaluation_date),))


def _day(day: date) -> int:
    """The day as a number that grows with time: 28 December 2026 is 20261228.

    A number has an order that a reader of the rules knows. For two texts, the order is a
    choice of clingo.
    """
    return day.year * 10_000 + day.month * 100 + day.day


def derive(
    rules: str, facts: Iterable[Term], names: Collection[str]
) -> Mapping[str, frozenset[tuple[Value, ...]]]:
    """For each of ``names``, the arguments with which the rules derive it.

    The arguments can have any number and any form, and the caller decides which of them it
    accepts. The function does not check the text of the rules. A text with ``#program`` or
    ``#show`` can hide a rule, and the answer then does not tell the caller.

    A message of clingo is an error, also if clingo gives an answer. An example is an
    operation that is not defined for a value, such as ``X + 1`` for a string. clingo
    leaves out the rule for this value, and the answer can be wrong.
    """
    import clingo

    messages: list[str] = []

    def keep(code: clingo.MessageCode, message: str) -> None:
        messages.append(message)

    control = clingo.Control(_CLINGO_OPTIONS, logger=keep)
    _add_facts(control, facts)
    try:
        control.add(_checked_text(rules))
        control.ground()
        answer = _only_answer(control, names)
    except RuntimeError as error:
        raise RulesError(_explained(messages or [str(error)])) from error
    if messages:
        raise RulesError(_explained(messages))
    return answer


def _add_facts(control: clingo.Control, facts: Iterable[Term]) -> None:
    import clingo

    with control.backend() as backend:
        for fact in facts:
            arguments = [
                clingo.Number(value)
                if isinstance(value, int)
                else clingo.String(_checked_text(value))
                for value in fact.arguments
            ]
            backend.add_rule([backend.add_atom(clingo.Function(fact.name, arguments))])


def _only_answer(
    control: clingo.Control, names: Collection[str]
) -> Mapping[str, frozenset[tuple[Value, ...]]]:
    """The statements of the one answer. No answer, or a second one, is an error."""
    answers = []
    with control.solve(yield_=True) as models:
        for model in models:
            answers.append({name: _statements(control, model, name) for name in names})
    if len(answers) != 1:
        found = "more than one answer" if answers else "no answer"
        raise RulesError(f"the rules must give exactly one answer, and they give {found}")
    return answers[0]


def _statements(
    control: clingo.Control, model: clingo.Model, name: str
) -> frozenset[tuple[Value, ...]]:
    return frozenset(
        tuple(map(_value, atom.symbol.arguments))
        for signature, arity, positive in control.symbolic_atoms.signatures
        if signature == name and positive
        for atom in control.symbolic_atoms.by_signature(name, arity)
        if model.is_true(atom.literal)
    )


def _value(symbol: clingo.Symbol) -> Value:
    import clingo

    if symbol.type is clingo.SymbolType.String:
        return symbol.string
    if symbol.type is clingo.SymbolType.Number:
        return symbol.number
    if symbol.type is clingo.SymbolType.Function:
        return Term("-" * symbol.negative + symbol.name, tuple(map(_value, symbol.arguments)))
    return Term(str(symbol))


def _checked_text(text: str) -> str:
    """The text, if clingo can read all of it.

    clingo reads a text up to the first NUL character and ignores the rest without a
    message. Two identifiers could become one in this way. A surrogate character that
    stands alone, as ``\\ud800`` in a JSON file, has no form in UTF-8, which clingo needs.
    """
    if "\0" in text:
        raise RulesError(f"the rules engine cannot read a NUL character: {text[:80]!r}")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        raise RulesError(
            f"the rules engine cannot read a character that is not valid in UTF-8: {text[:80]!r}"
        ) from error
    return text


def _explained(messages: Iterable[str]) -> str:
    """The messages of clingo as one text. clingo calls the text of the rules ``<block>``."""
    lines = "\n".join(message.strip() for message in messages).replace("<block>:", "line ")
    return f"the rules cannot be evaluated:\n{lines}"


__all__ = ["RulesError", "Term", "Value", "derive", "facts_of", "written"]
