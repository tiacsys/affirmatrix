"""The check of a file of rules before the rules engine evaluates it.

A project can bring its own rules. The language of clingo holds much more than rules
need: calculations that never end, statements that hide a rule, and programs in another
language. So this module knows a small language and refuses everything else
(SEG-SREQ-511). Both steps are closed lists. What a later version of clingo adds is not
on a list, and it is refused too.

1. :func:`_check_signs` reads the text sign by sign. It accepts names, variables, texts,
   whole numbers, comments and the few signs between them. All other statements of clingo
   start with ``#``, ``:~``, ``&`` or a bracket, and all calculations need a sign that
   is not on the list. This step comes first, because clingo opens an included file while it
   reads the text, and because a very long calculation makes clingo crash.
2. :func:`_check_statement` reads the program that clingo made from the text. It accepts
   rules with the one form of a head and the two forms of a condition.

The parts of the program are objects of ``clingo.ast``, whose kinds are compared by name:
only :mod:`affirmatrix._rules` imports clingo (ADR-0021).

Then :func:`_check_names` looks at the names of the whole program: the entry points, the
inputs and the names that nothing defines.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, NamedTuple

from affirmatrix._rules import RulesError, parsed

#: The inputs that ``verdict.lp`` describes, with the number of their arguments.
INPUTS = {
    "node": 2,
    "link": 4,
    "result": 2,
    "revision": 2,
    "expiry": 2,
    "current_revision": 1,
    "evaluation_date": 1,
}
#: The entry points, with the number of their arguments and their form in a message.
_ENTRY_POINTS = {
    "satisfied": (1, "satisfied(Item)"),
    "blocks": (2, "blocks(Item, Reason)"),
    "note": (2, "note(Item, Reason)"),
}
_REQUIRED = ("satisfied", "blocks")
_FINDINGS = frozenset({"blocks", "note"})
_LINK, _LINK_ARGUMENTS = "link", 3
_SCOPE = "scope"
_ANY = "_"
#: What stands before a condition, as clingo says it: nothing, or one ``not``.
_NO_SIGN, _NOT = 0, 1

#: The largest whole number of clingo. It makes another number of a larger one.
_LARGEST_NUMBER = 2**31 - 1
#: Brackets in brackets. The language needs two levels, and clingo crashes at very many.
_DEEPEST_BRACKET = 20
_LONGEST_QUOTE = 100

_COMMENT_START, _COMMENT_END = "%*", "*%"
_BLANKS = re.compile(r"[ \t\r\n]+")
_LINE_COMMENT = re.compile(r"%[^\n]*")
_IN_A_COMMENT = re.compile(r"%\*|\*%|%[^\n]*")
_NUMBER = re.compile(r"(?:0|[1-9][0-9]*)(?![A-Za-z0-9_'])")
_PLAIN = re.compile(
    r"""  "(?:[^\\"\n]|\\["\\n])*"      # a text, as clingo reads it
        | _*[A-Za-z][A-Za-z0-9_']*      # a name or a variable
        | _(?![A-Za-z0-9_'])            # any value
        | :- | <= | >= | != | [=<>]     # "if", and the comparisons
        | \.(?!\.) | [,;]
    """,
    re.VERBOSE,
)
_STATEMENT_WORD = re.compile(r"#[a-z]*")


class _Name(NamedTuple):
    """A name at a place of the program, with the number of its arguments."""

    name: str
    arguments: int
    line: int


@lru_cache(maxsize=16)
def check(text: str, file: str) -> None:
    """Refuse the rules in ``text`` unless they are in the language.

    :implements: SEG-SREQ-511
    :implements: SEG-SREQ-512
    :implements: SEG-SREQ-513
    :implements: SEG-SREQ-514

    ``file`` is the name of the file for the message. Raises
    :class:`~affirmatrix.satisfaction.RulesError` with the file, the line and the reason.
    The check does not evaluate the rules, and it does not judge whether they are good:
    rules that never block are accepted.
    """
    _check_signs(text, file)
    heads: list[_Name] = []
    conditions: list[_Name] = []
    for statement in parsed(text, file):
        _check_statement(statement, file, heads, conditions)
    _check_names(file, heads, conditions)


def _refuse(file: str, line: int, reason: str) -> RulesError:
    return RulesError(f"{file}, line {line}: {reason}")


# ---- The signs of the text ------------------------------------------------------


def _check_signs(text: str, file: str) -> None:
    """Refuse the first part of the text that no program of the language holds."""
    position, depth = 0, 0

    def refused(reason: str) -> RulesError:
        start = text.rfind("\n", 0, position) + 1
        line = text[start:].split("\n", 1)[0].strip()
        where = f" (in {_shortened(line)})"
        return _refuse(file, text.count("\n", 0, position) + 1, reason + where)

    while position < len(text):
        if blanks := _BLANKS.match(text, position):
            position = blanks.end()
        elif text.startswith(_COMMENT_START, position):
            end = _end_of_comment(text, position)
            if end is None:
                raise refused(f"nothing ends the comment that starts with {_COMMENT_START}")
            position = end
        elif comment := _LINE_COMMENT.match(text, position):
            position = comment.end()
        elif number := _NUMBER.match(text, position):
            if len(number[0]) > 10 or int(number[0]) > _LARGEST_NUMBER:
                raise refused(f"the number {number[0]} is larger than {_LARGEST_NUMBER}")
            position = number.end()
        elif plain := _PLAIN.match(text, position):
            if plain[0] == ".":
                depth = 0
            position = plain.end()
        elif text[position] in "()":
            depth += 1 if text[position] == "(" else -1
            if depth > _DEEPEST_BRACKET:
                raise refused("there are too many brackets in brackets")
            position += 1
        else:
            raise refused(_unknown_sign(text, position))


def _end_of_comment(text: str, start: int) -> int | None:
    """Where the comment on several lines ends that starts at ``start``.

    clingo reads a comment in a comment, and ``%`` hides the rest of its line there too.
    """
    depth = 0
    for part in _IN_A_COMMENT.finditer(text, start):
        depth += {_COMMENT_START: 1, _COMMENT_END: -1}.get(part[0], 0)
        if depth == 0:
            return part.end()
    return None


def _unknown_sign(text: str, position: int) -> str:
    sign = text[position]
    if sign == '"':
        return "a text in quotation marks does not end on its line, or it holds a wrong \\"
    if sign == "#":
        word = _STATEMENT_WORD.match(text, position)
        assert word is not None
        return f"{word[0]} is not in the language of the rules"
    if sign.isascii() and sign.isdigit():
        return "a number is not a plain whole number"
    shown = next((two for two in (":~", "..") if text.startswith(two, position)), sign)
    return f"the sign {shown!r} is not in the language of the rules"


# ---- The form of each statement -------------------------------------------------


def _check_statement(
    statement: Any, file: str, heads: list[_Name], conditions: list[_Name]
) -> None:
    """Refuse a statement that is no comment and no rule of the language.

    Adds the name in its head to ``heads``, and the names in its conditions to
    ``conditions``.
    """
    kind, place = statement.ast_type.name, statement.location
    if kind == "Comment":
        return
    if kind == "Program" and place.begin == place.end:
        return  # clingo starts each program with this statement. It is not in the text.
    line = place.begin.line

    def refused(part: Any, reason: str) -> RulesError:
        at = getattr(part, "location", place).begin.line
        return _refuse(file, at, f"{_shortened(str(part))} {reason}")

    if kind != "Rule":
        raise refused(statement, "is no rule. The language holds only rules and comments")

    head = statement.head
    if head.ast_type.name == "Disjunction":
        raise refused(head, "is a disjunction, or it has a condition. A rule has one plain head")
    if head.ast_type.name != "Literal" or head.sign != _NO_SIGN:
        raise refused(head, "is no plain head of a rule")
    if head.atom.ast_type.name == "BooleanConstant":
        raise refused(statement, "has no head, so it is a constraint and no rule")
    if head.atom.ast_type.name != "SymbolicAtom":
        raise refused(head, "is a comparison or an aggregate, and no head of a rule")
    named = _plain_name(head.atom.symbol, refused)
    heads.append(_Name(named.name, len(named.arguments), line))
    used = _variables_of_head(named, refused)

    bound: set[str] = set()
    for condition in statement.body:
        if condition.ast_type.name != "Literal":
            raise refused(condition, "is an aggregate, or a condition of a condition")
        atom = condition.atom
        if condition.sign not in (_NO_SIGN, _NOT):
            raise refused(condition, "has 'not not', which is not in the language")
        if atom.ast_type.name == "Comparison":
            if condition.sign != _NO_SIGN:
                raise refused(condition, "is a comparison with 'not', which is not in the language")
            if len(atom.guards) != 1:
                raise refused(condition, "compares more than two arguments")
            for term in (atom.term, atom.guards[0].term):
                used += _variables(term, refused)
        elif atom.ast_type.name == "SymbolicAtom":
            named = _plain_name(atom.symbol, refused)
            if named.name in _FINDINGS:
                raise refused(condition, "is a finding, and a finding can stand only in a head")
            conditions.append(
                _Name(named.name, len(named.arguments), condition.location.begin.line)
            )
            found = [one for term in named.arguments for one in _variables(term, refused)]
            if condition.sign == _NO_SIGN:
                bound.update(one.name for one in found)
            else:
                used += [one for one in found if one.name != _ANY]
        else:
            raise refused(condition, "is no condition of the language")
    for variable in used:
        if variable.name == _ANY or variable.name not in bound:
            raise refused(
                variable, "has no value here: no condition with a name and without 'not' gives one"
            )


def _plain_name(symbol: Any, refused) -> Any:
    """The name with its arguments, or a refusal of a pool and of a name with ``-``."""
    if symbol.ast_type.name == "Pool":
        raise refused(symbol, "is a pool of several statements, which is not in the language")
    if symbol.ast_type.name != "Function" or symbol.external or not symbol.name:
        raise refused(symbol, "is no plain name with its arguments")
    return symbol


def _variables_of_head(named: Any, refused) -> list[Any]:
    """The variables of a head, whose arguments follow the rules for its name."""
    arguments = list(named.arguments)
    if named.name not in _FINDINGS or not arguments:
        return [one for term in arguments for one in _variables(term, refused)]
    item, *rest = arguments
    if item.ast_type.name == "Function" and item.name == _LINK and not item.external:
        if len(item.arguments) != _LINK_ARGUMENTS:
            raise refused(item, "is no item: a link has the form link(From, Type, To)")
        arguments = list(item.arguments)
    else:
        arguments = [item]
    for reason in rest:
        if not _is_text(reason):
            raise refused(reason, "is no reason: a reason is a text in quotation marks")
    return [one for term in arguments for one in _variables(term, refused)]


def _is_text(term: Any) -> bool:
    return term.ast_type.name == "SymbolicTerm" and term.symbol.type.name == "String"


def _variables(term: Any, refused) -> list[Any]:
    """The argument if it is a variable, and nothing if it is one of the plain values."""
    if term.ast_type.name == "Variable":
        return [term]
    if term.ast_type.name == "SymbolicTerm":
        plain = term.symbol.type.name in ("String", "Number")
        if plain or str(term.symbol) == _SCOPE:
            return []
        raise refused(term, "is neither a text in quotation marks nor a variable")
    if term.ast_type.name == "Function" and term.name == _LINK:
        raise refused(term, "is no item of blocks or note here, and stands in a wrong place")
    if term.ast_type.name == "Pool":
        raise refused(term, "is a pool of several values, which is not in the language")
    raise refused(term, "is no argument: the language has no functions, tuples and calculations")


# ---- The names of the program ---------------------------------------------------


def _check_names(file: str, heads: list[_Name], conditions: list[_Name]) -> None:
    """Refuse a missing entry point, a second source of an input, and an unknown name."""
    defined = {(head.name, head.arguments) for head in heads}
    missing = [
        form
        for name, (arguments, form) in _ENTRY_POINTS.items()
        if name in _REQUIRED and (name, arguments) not in defined
    ]
    if missing:
        raise RulesError(f"{file}: there is no rule for {' and no rule for '.join(missing)}")
    for head in heads:
        if head.name in INPUTS:
            raise _refuse(file, head.line, f"{head.name} is an input, and no rule can define it")
        arguments, form = _ENTRY_POINTS.get(head.name, (head.arguments, ""))
        if head.arguments != arguments:
            raise _refuse(
                file,
                head.line,
                f"{head.name} with {head.arguments} arguments has no effect. The entry point is "
                f"{form}",
            )
    known = defined | set(INPUTS.items())
    for one in conditions:
        if (one.name, one.arguments) not in known:
            raise _refuse(file, one.line, _unknown_name(one, known))


def _unknown_name(one: _Name, known: set[tuple[str, int]]) -> str:
    others = sorted(arguments for name, arguments in known if name == one.name)
    if others:
        counts = " or ".join(map(str, others))
        return f"{one.name} has {one.arguments} arguments here, and it needs {counts}"
    return f"{one.name} is no input, and no rule defines it"


def _shortened(text: str) -> str:
    """The text on one line, without its end if it is long."""
    line = " ".join(text.split())
    return line if len(line) <= _LONGEST_QUOTE else f"{line[:_LONGEST_QUOTE]}..."


__all__ = ["INPUTS", "check"]
