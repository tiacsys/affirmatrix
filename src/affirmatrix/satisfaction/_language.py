"""The check of a file of rules before the rules engine evaluates it.

A project can bring its own rules. The language of clingo holds much more than rules
need: calculations that never end, statements that hide a rule, and programs in another
language. So this module knows a small language and refuses everything else
(SEG-SREQ-511). Steps 2 and 3 are closed lists. What a later version of clingo adds is not
on a list, and it is refused too.

1. :func:`_check_hidden_signs` refuses signs that a reader does not see, also in comments.
   A person has to judge these rules, and such a sign can make a line look different.
2. :func:`_check_signs` reads the text sign by sign. It accepts names, variables, texts,
   whole numbers, comments and the few signs between them. All other statements of clingo
   start with ``#``, ``:~``, ``&`` or a bracket, and all calculations need a sign that
   is not on the list. This step comes first, because clingo opens an included file while it
   reads the text, and because a very long calculation makes clingo crash.
3. :func:`_check_statement` reads the program that clingo made from the text. It accepts
   rules with the one form of a head and the two forms of a condition.

The parts of the program are objects of ``clingo.ast``, whose kinds are compared by name:
only :mod:`affirmatrix._rules` imports clingo (ADR-0021).

Then :func:`_check_names` looks at the names of the whole program: the entry points, the
inputs and the names that nothing defines. :func:`_check_circles` refuses a name that depends
on its own negation. Rules without such a name have exactly one answer for every graph.

A spelling error must not change a verdict without a message (SEG-SREQ-552, SEG-SREQ-553).
So :func:`_check_needed` refuses a name that no entry point needs, and :class:`_Values`
refuses an unknown type, state or result. :func:`_check_statement` refuses a variable that
stands only one time in its rule: it joins nothing, so it is most often a wrong name.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Hashable
from functools import lru_cache
from typing import Any, NamedTuple

from affirmatrix import taxonomy
from affirmatrix._rules import NO_MEMORY, RulesError, parsed
from affirmatrix.records import LinkState, TestResult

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

#: The places of the inputs that hold a type, a state or a result, and the values there.
_TYPE_OF_A_LINK = ("the type of a link", taxonomy.edge_kinds())
_KNOWN_VALUES: dict[Hashable, tuple[str, frozenset[str]]] = {
    ("node", 2, 1): ("the type of an item", taxonomy.node_kinds()),
    ("link", 4, 1): _TYPE_OF_A_LINK,
    ("link", 4, 3): ("the state of a link", frozenset(LinkState)),
    ("result", 2, 1): ("a result", frozenset(TestResult)),
}
#: The places of ``link(From, Type, To)``, the item of a finding.
_ITEM_PLACES = (("link", 4, 0), ("link", 4, 1), ("link", 4, 2))

_LONG_COMMENT = "%*"
_BLANKS = re.compile(r"[ \t\r\n]+")
_LINE_COMMENT = re.compile(r"%[^\n]*")
_NUMBER = re.compile(r"(?:0|[1-9][0-9]*)(?![A-Za-z0-9_'])")
_PLAIN = re.compile(
    r"""  "(?:[^\\"\n]|\\["\\])*"       # a text, with \" and \\ only
        | _*[A-Za-z][A-Za-z0-9_']*      # a name or a variable
        | _(?![A-Za-z0-9_'])            # any value
        | :- | <= | >= | != | [=<>]     # "if", and the comparisons
        | \.(?!\.) | [,;]
    """,
    re.VERBOSE,
)
_TEXT_WITH_ESCAPES = re.compile(r'"(?:[^\\"\n]|\\[^\n])*"')
_WRONG_ESCAPE = re.compile(r'(?:[^\\]|\\["\\])*(\\.)')
#: The kinds of signs that a reader does not see, or takes for a usual space: control signs,
#: format signs such as the ones for the direction of a text, the separators of lines and
#: paragraphs, and spaces.
_HIDDEN_KINDS = frozenset({"Cc", "Cf", "Zl", "Zp", "Zs"})
#: The signs of the Unicode property Default_Ignorable_Code_Point: a program shows nothing
#: for them. Python does not know this property. The empty Braille pattern is not among them.
_IGNORABLE = (
    *((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5)),
    *((0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164)),
    *((0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8)),
    *((0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF)),
)
_EMPTY_BRAILLE = 0x2800
#: Control signs have no name in Unicode. These ones are the most frequent.
_CONTROL_SIGNS = {"\r": "a carriage return without a line feed", "\0": "a NUL character"}

_STATEMENT_WORD = re.compile(r"#[a-z]*")


#: A name and the number of its arguments. Two names with another number are two names.
type _Signature = tuple[str, int]


class _Name(NamedTuple):
    """A name at a place of the program, with the number of its arguments."""

    name: str
    arguments: int
    line: int

    @property
    def signature(self) -> _Signature:
        return self.name, self.arguments


class _Use(NamedTuple):
    """A name in a condition, with the head of its rule."""

    head: _Name
    used: _Name
    negated: bool


@lru_cache(maxsize=16)
def check(text: str, file: str) -> None:
    """Refuse the rules in ``text`` unless they are in the language.

    :implements: SEG-SREQ-511
    :implements: SEG-SREQ-512
    :implements: SEG-SREQ-513
    :implements: SEG-SREQ-514
    :implements: SEG-SREQ-515
    :implements: SEG-SREQ-552

    ``file`` is the name of the file for the message. Raises
    :class:`~affirmatrix.satisfaction.RulesError` with the file, the line and the reason.
    The check does not evaluate the rules, and it does not judge whether they are good:
    rules that never block are accepted.
    """
    try:
        _check(text, file)
    except MemoryError as error:
        raise RulesError(f"{file}: {NO_MEMORY}") from error


def _check(text: str, file: str) -> None:
    _check_hidden_signs(text, file)
    _check_signs(text, file)
    heads: list[_Name] = []
    uses: list[_Use] = []
    values = _Values()
    for statement in parsed(text, file):
        if _check_statement(statement, file, heads, uses):
            values.add(statement)
    _check_names(file, heads, [use.used for use in uses])
    _check_circles(file, uses)
    values.check(file)
    _check_needed(file, heads, uses)


def _refuse(file: str, line: int, reason: str) -> RulesError:
    return RulesError(f"{file}, line {line}: {reason}")


# ---- The signs of the text ------------------------------------------------------


def _check_hidden_signs(text: str, file: str) -> None:
    """Refuse a sign that a reader does not see. The message never holds the sign itself."""
    for position, sign in enumerate(text):
        if " " <= sign <= "~" or sign in "\t\n":
            continue
        if sign == "\r" and text.startswith("\n", position + 1):
            continue
        if _is_hidden(sign):
            name = unicodedata.name(sign, "") or _CONTROL_SIGNS.get(sign, "it has no name")
            line = text.count("\n", 0, position) + 1
            raise _refuse(
                file, line, f"the file holds U+{ord(sign):04X} ({name}), which a reader cannot see"
            )


def _is_hidden(sign: str) -> bool:
    code = ord(sign)
    return (
        unicodedata.category(sign) in _HIDDEN_KINDS
        or code == _EMPTY_BRAILLE
        or any(first <= code <= last for first, last in _IGNORABLE)
    )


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
        elif text.startswith(_LONG_COMMENT, position):
            raise refused(
                f"a comment that starts with {_LONG_COMMENT} can go over several lines, and a "
                "reader can take a rule in it for a real one. Put % before each line"
            )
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


def _unknown_sign(text: str, position: int) -> str:
    sign = text[position]
    if sign == '"':
        if whole := _TEXT_WITH_ESCAPES.match(text, position):
            wrong = _WRONG_ESCAPE.match(whole[0])
            assert wrong is not None
            return f'{wrong[1]} is not in the language. A text can hold only \\" and \\\\'
        return "a text in quotation marks does not end on its line"
    if sign == "#":
        word = _STATEMENT_WORD.match(text, position)
        assert word is not None
        return f"{word[0]} is not in the language of the rules"
    if sign.isascii() and sign.isdigit():
        return "a number is not a plain whole number"
    shown = next((two for two in (":~", "..") if text.startswith(two, position)), sign)
    return f"the sign {shown!r} is not in the language of the rules"


# ---- The form of each statement -------------------------------------------------


def _check_statement(statement: Any, file: str, heads: list[_Name], uses: list[_Use]) -> bool:
    """Refuse a statement that is no comment and no rule of the language. True for a rule.

    Adds the name in its head to ``heads``, and the names in its conditions to
    ``uses``.
    """
    kind, place = statement.ast_type.name, statement.location
    if kind == "Comment":
        return False
    if kind == "Program" and place.begin == place.end:
        return False  # clingo starts each program with this statement. It is not in the text.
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

    given: list[Any] = []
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
            used_name = _Name(named.name, len(named.arguments), condition.location.begin.line)
            uses.append(_Use(heads[-1], used_name, condition.sign == _NOT))
            found = [one for term in named.arguments for one in _variables(term, refused)]
            found = [one for one in found if one.name != _ANY]
            if condition.sign == _NO_SIGN:
                given += found
            else:
                used += found
        else:
            raise refused(condition, "is no condition of the language")
    bound = {one.name for one in given}
    for variable in used:
        if variable.name == _ANY or variable.name not in bound:
            raise refused(
                variable, "has no value here: no condition with a name and without 'not' gives one"
            )
    times = Counter(one.name for one in given + used)
    for variable in given:
        if times[variable.name] == 1:
            raise refused(
                variable,
                "stands only one time in this rule, so it joins nothing and is often a wrong "
                "name. Write _ if the value does not matter",
            )
    return True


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
        if not reason.symbol.string.strip():
            raise refused(reason, "is an empty reason, and a reader sees nothing")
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


def _check_needed(file: str, heads: list[_Name], uses: list[_Use]) -> None:
    """Refuse a name that no entry point needs. It can be a misspelled entry point."""
    needs = _needs(uses)
    needed = {(name, arguments) for name, (arguments, _) in _ENTRY_POINTS.items()}
    open_names = list(needed)
    while open_names:
        new = needs.get(open_names.pop(), set()) - needed
        needed |= new
        open_names.extend(new)
    for head in heads:
        if head.signature not in needed:
            raise _refuse(
                file,
                head.line,
                f"the rule for {head.name} has no effect: no rule for satisfied, blocks or note "
                "needs this name",
            )


def _check_circles(file: str, uses: list[_Use]) -> None:
    """Refuse a name that depends on ``not`` of itself, directly or through other rules."""
    circle = _circles(_needs(uses))
    for head, used, negated in uses:
        if negated and circle[head.signature] == circle[used.signature]:
            raise _refuse(
                file,
                used.line,
                f"{head.name} depends on its own negation, through 'not {used.name}'",
            )


def _needs(uses: list[_Use]) -> dict[_Signature, set[_Signature]]:
    """The names that the rules for each name use."""
    needs: dict[_Signature, set[_Signature]] = {}
    for use in uses:
        needs.setdefault(use.head.signature, set()).add(use.used.signature)
    return needs


def _circles(needs: dict[_Signature, set[_Signature]]) -> dict[_Signature, int]:
    """The number of the circle of each name. Two names have the same one if each needs the other.

    These are the strongly connected components, found in one pass with the method of
    Tarjan. The function keeps its own list of open names, because Python cannot call itself
    as deep as a long chain of rules.
    """
    order: dict[_Signature, int] = {}
    lowest: dict[_Signature, int] = {}
    circle: dict[_Signature, int] = {}
    waiting: list[_Signature] = []
    for start in needs:
        if start in order:
            continue
        open_names = [(start, iter(needs[start]))]
        order[start] = lowest[start] = len(order)
        waiting.append(start)
        while open_names:
            name, others = open_names[-1]
            for other in others:
                if other not in order:
                    order[other] = lowest[other] = len(order)
                    waiting.append(other)
                    open_names.append((other, iter(needs.get(other, ()))))
                    break
                if other not in circle:
                    lowest[name] = min(lowest[name], order[other])
            else:
                open_names.pop()
                if open_names:
                    above = open_names[-1][0]
                    lowest[above] = min(lowest[above], lowest[name])
                if lowest[name] == order[name]:
                    while name not in circle:
                        circle[waiting.pop()] = order[name]
    return circle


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


# ---- The values of types, states and results ------------------------------------


class _Values:
    """Which arguments can hold the same value, over all rules, and which texts stand there.

    A place is an argument of a name, or a variable of one rule. Two places are joined if a
    variable stands in both, or if a rule compares them. So a text in
    ``strong("Refines")`` belongs to the type of a link, if some rule compares the argument
    of ``strong`` with this type.
    """

    def __init__(self) -> None:
        self._joined: dict[Hashable, Hashable] = {}
        self._texts: list[tuple[Hashable, Any]] = []
        self._inputs: dict[Hashable, Hashable] = {}
        self._helpers: dict[Hashable, Hashable] = {}
        self._rules = 0

    def add(self, statement: Any) -> None:
        """Take over the places and the texts of one rule."""
        self._rules += 1
        self._name(statement.head.atom.symbol)
        for condition in statement.body:
            atom = condition.atom
            if atom.ast_type.name == "SymbolicAtom":
                self._name(atom.symbol)
            else:
                self._pair(atom.term, atom.guards[0].term)

    def check(self, file: str) -> None:
        """Refuse a text that is no known value at a place of a type, a state or a result.

        :implements: SEG-SREQ-553
        """
        kinds: dict[Hashable, dict[str, frozenset[str]]] = {}
        for place, (kind, known) in _KNOWN_VALUES.items():
            kinds.setdefault(self._root(place), {})[kind] = known
        for place, term in self._texts:
            here = _KNOWN_VALUES.get(self._inputs.get(place, place))
            possible = dict([here]) if here else kinds.get(self._root(place), {})
            known = frozenset().union(*possible.values())
            if possible and not (_is_text(term) and term.symbol.string in known):
                shown = str(term)
                code = "" if shown.isascii() else f", in ASCII {ascii(term.symbol.string)},"
                raise _refuse(
                    file,
                    term.location.begin.line,
                    f"{shown}{code} is not {' or '.join(possible)}. "
                    f"{self._reason(place, ' or '.join(possible))}"
                    f"The known values are {', '.join(sorted(known))}",
                )

    def _reason(self, place: Hashable, kinds: str) -> str:
        """Why a text at this place has to be a known value, if no input stands there."""
        if place in _KNOWN_VALUES or place in self._inputs:
            return ""
        name, _, number = self._helpers.get(place, place)
        return (
            f"Argument {number + 1} of {name} also holds {kinds}. For a word of your own, use a "
            "name of its own. "
        )

    def _name(self, symbol: Any) -> None:
        for number, term in enumerate(symbol.arguments):
            if term.ast_type.name == "Function":  # link(From, Type, To) as the item of a finding
                for place, part in zip(_ITEM_PLACES, term.arguments, strict=True):
                    self._argument(place, part)
            else:
                self._argument((symbol.name, len(symbol.arguments), number), term)

    def _argument(self, place: Hashable, term: Any) -> None:
        if term.ast_type.name != "Variable":
            self._texts.append((place, term))
        elif term.name != _ANY:
            variable = (self._rules, term.name)
            self._join(place, variable)
            if place in _KNOWN_VALUES:
                self._inputs[variable] = place
            elif len(place) == len(_ITEM_PLACES[0]):
                self._helpers.setdefault(variable, place)

    def _pair(self, left: Any, right: Any) -> None:
        if left.ast_type.name == "Variable":
            self._argument((self._rules, left.name), right)
        elif right.ast_type.name == "Variable":
            self._argument((self._rules, right.name), left)

    def _root(self, place: Hashable) -> Hashable:
        while (above := self._joined.get(place, place)) != place:
            self._joined[place] = self._joined.get(above, above)
            place = above
        return place

    def _join(self, one: Hashable, other: Hashable) -> None:
        self._joined[self._root(one)] = self._root(other)


__all__ = ["INPUTS", "check"]
