"""The rules engine: facts and the text of rules, and the answer that they give.

This is the only module that imports clingo (ADR-0021). It knows nothing about links or
requirements. :mod:`affirmatrix.drift` uses it for the rules in ``core.lp``, and
:mod:`affirmatrix.satisfaction` for the rules in ``verdict.lp``. Each of them makes its
own facts and reads its own answer.

* **The facts are symbols, not text.** An identifier can hold a quotation mark or a
  backslash. Nothing parses it, so it cannot change the program.
* **clingo is imported when rules are evaluated**, not when this module is imported.
  A command that needs no rules does not pay for it.
* **No output of clingo reaches the user.** clingo writes its messages to standard
  error by default. Here they go into a list, and each of them becomes a
  :class:`RulesError`.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    import clingo
    from clingo.ast import AST

#: The first option suppresses only one message: that no rule derives a name. This is
#: normal, for example for ``result`` in a graph without outcomes. The second option asks
#: for two answers, so that rules with more than one answer are found. The third option is
#: necessary for this: rules can ask for a best answer, for example with ``#minimize``, and
#: clingo then stops after the best one.
_CLINGO_OPTIONS = ("--warn=no-atom-undefined", "--models=2", "--opt-mode=ignore")

#: The place at the start of a message of the parser.
_PLACE = re.compile(r"^<string>:([0-9]+):[-0-9:]+: (?:error: )?")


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


#: The message for rules that need too much memory.
NO_MEMORY = "the rules need more memory than there is"


def engine_version() -> str:
    """The version of clingo, as clingo itself gives it."""
    import clingo

    return clingo.__version__


def written(value: Value) -> str:
    """The value as a message shows it: a text has quotation marks."""
    return repr(value) if isinstance(value, str) else str(value)


def derive(
    rules: str, facts: Iterable[Term], names: Collection[str]
) -> Mapping[str, frozenset[tuple[Value, ...]]]:
    """For each of ``names``, the arguments with which the rules derive it.

    The arguments can have any number and any form, and the caller decides which of them it
    accepts. The function does not check the text of the rules. A text from outside this
    package needs a check first, because ``#program`` and ``#show`` can hide a rule, and a
    calculation can go on for ever. :mod:`affirmatrix.satisfaction` makes this check.

    A message of clingo is an error, also if clingo gives an answer. An example is an
    operation that is not defined for a value, such as ``X + 1`` for a string. clingo
    leaves out the rule for this value, and the answer can be wrong.
    """
    import clingo

    messages: list[str] = []

    def keep(code: clingo.MessageCode, message: str) -> None:
        messages.append(message)

    control = clingo.Control(_CLINGO_OPTIONS, logger=keep)
    try:
        _add_facts(control, facts)
        control.add(checked_text(rules))
        control.ground()
        answer = _only_answer(control, names)
    except RuntimeError as error:
        raise RulesError(_explained(messages or [str(error)])) from error
    except MemoryError as error:
        raise RulesError(NO_MEMORY) from error
    if messages:
        raise RulesError(_explained(messages))
    return answer


def parsed(rules: str, file: str) -> list[AST]:
    """The statements of the rules, as clingo reads them. Nothing is evaluated.

    A message of clingo is an error, and it names ``file``. The caller makes sure that the
    text includes no other file: clingo opens such a file here.
    """
    from clingo.ast import parse_string

    messages: list[str] = []
    statements: list[AST] = []
    try:
        parse_string(
            checked_text(rules),
            statements.append,
            logger=lambda _, message: messages.append(message),
        )
    except RuntimeError as error:
        messages = messages or [str(error)]
    except MemoryError as error:
        raise RulesError(f"{file}: {NO_MEMORY}") from error
    if messages:
        found = _PLACE.sub(r"line \1: ", messages[0].strip())
        raise RulesError(f"{file}, {found}")
    return statements


def _add_facts(control: clingo.Control, facts: Iterable[Term]) -> None:
    import clingo

    with control.backend() as backend:
        for fact in facts:
            arguments = [
                clingo.Number(value)
                if isinstance(value, int)
                else clingo.String(checked_text(value))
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


def checked_text(text: str) -> str:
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


__all__ = [
    "NO_MEMORY",
    "RulesError",
    "Term",
    "Value",
    "checked_text",
    "derive",
    "parsed",
    "written",
]
