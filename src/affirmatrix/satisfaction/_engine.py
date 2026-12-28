"""The rules engine: a graph as facts, and the answer that rules give for them.

This is the only module that imports clingo (ADR-0021). It knows nothing about
satisfaction. It translates a graph into facts, gives the facts and the text of the
rules to clingo, and returns the items for which the rules derive a name.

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
from typing import TYPE_CHECKING, NamedTuple

from affirmatrix.graph import Graph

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


class Fact(NamedTuple):
    """One input of the rules, for example ``node("SREQ-1", "Requirement")``."""

    name: str
    arguments: tuple[str, ...]


def facts_of(graph: Graph) -> Iterator[Fact]:
    """The whole graph as facts, with the names that ``verdict.lp`` describes."""
    for local_id in sorted(graph.node_ids()):
        node = graph.node(local_id)
        yield Fact("node", (local_id, node.kind))
        if node.result is not None:
            yield Fact("result", (local_id, node.result.value))
    for edge in graph.edges:
        yield Fact("link", (edge.from_id, edge.kind, edge.to_id, edge.state.value))


def derive(
    rules: str, facts: Iterable[Fact], names: Collection[str]
) -> Mapping[str, frozenset[str]]:
    """For each of ``names``, the items for which the rules derive it.

    An item is a string, so ``satisfied("SREQ-1")`` gives the item ``SREQ-1``. A
    statement with another number of arguments, or with an argument that is not a
    string, names no item and is left out.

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


def _add_facts(control: clingo.Control, facts: Iterable[Fact]) -> None:
    import clingo

    with control.backend() as backend:
        for fact in facts:
            arguments = [clingo.String(_checked_text(value)) for value in fact.arguments]
            backend.add_rule([backend.add_atom(clingo.Function(fact.name, arguments))])


def _only_answer(control: clingo.Control, names: Collection[str]) -> Mapping[str, frozenset[str]]:
    """The items of the one answer. No answer, or a second one, is an error."""
    answers = []
    with control.solve(yield_=True) as models:
        for model in models:
            answers.append({name: _items(control, model, name) for name in names})
    if len(answers) != 1:
        found = "more than one answer" if answers else "no answer"
        raise RulesError(f"the rules must give exactly one answer, and they give {found}")
    return answers[0]


def _items(control: clingo.Control, model: clingo.Model, name: str) -> frozenset[str]:
    import clingo

    arguments = (
        atom.symbol.arguments[0]
        for atom in control.symbolic_atoms.by_signature(name, 1)
        if model.is_true(atom.literal)
    )
    return frozenset(
        argument.string for argument in arguments if argument.type is clingo.SymbolType.String
    )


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


__all__ = ["Fact", "RulesError", "derive", "facts_of"]
