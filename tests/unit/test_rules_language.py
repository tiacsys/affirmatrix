"""Developer tests of the check of a file of rules (``satisfaction/_language.py``).

The acceptance tests refuse each construct one by one. These tests attack the check: with
programs that are made at random, and with texts that this module and clingo could read in
two different ways.
"""

from __future__ import annotations

import random
import re
from importlib import resources

import pytest

from affirmatrix import _rules, satisfaction
from affirmatrix.satisfaction import RulesError, _language

GOOD = 'satisfied(I) :- node(I, "Requirement").\nblocks(I, "x") :- result(I, "error").\n'


def refused(text: str) -> str:
    with pytest.raises(RulesError) as error:
        _language.check(GOOD + text, "f.lp")
    return str(error.value)


def accepted(text: str) -> bool:
    try:
        _language.check(text, "f.lp")
    except RulesError:
        return False
    return True


# ── The two readers of the text ─────────────────────────────────────────────

PIECES = [
    *("%", "%*", "*%", "*", "\n", '"', "\\", '\\"', "\\n", " ", ".", "a", "b.", "a(X)", ":-", ","),
    *("#program p.", "#show.", '"#x"', "% #x\n", "%* #x *%", "ü", "\r", "\t", "(", ")", ";", "_"),
]


def test_a_statement_with_a_sharp_never_passes_the_first_step() -> None:
    """The first step finds ``#`` also where comments and texts hide it for a quick reader.

    clingo opens an included file while it parses. So the first step has to see each ``#``
    that clingo sees. If this step accepts a text, clingo finds no statement with ``#`` in it.
    """
    chance = random.Random(41)
    seen = 0
    for _ in range(40_000):
        text = "".join(chance.choices(PIECES, k=chance.randint(1, 12)))
        try:
            _language._check_signs(text, "f.lp")
        except RulesError:
            continue
        try:
            statements = _rules.parsed(text, "f.lp")
        except RulesError as error:
            assert "#" not in str(error)
            continue
        kinds = [one.ast_type.name for one in statements[1:]]
        assert set(kinds) <= {"Rule", "Comment"}, text
        seen += "#" in text
    assert seen > 200


@pytest.mark.parametrize(
    "text",
    [
        '%* a *% #include "x".',
        '%* % *% \n *% #include "x".',
        '%* %* *% *% #include "x".',
        '%\n#include "x".',
        'a("\\""). #include "x".',
        'a("%*"). #include "x". % *%',
        'a("\\\\"). #include "x".',
    ],
)
def test_an_include_after_a_comment_or_a_text_is_found(text: str) -> None:
    assert "#include" in refused(text)


def test_the_word_in_a_comment_or_in_a_text_is_no_include() -> None:
    _language.check(
        GOOD + '% #include "x".\n%* #include "x". *%\n%* % *% #show.\n*%\nnote(scope, "#include").',
        "f.lp",
    )


# ── What clingo reads as something else ─────────────────────────────────────


@pytest.mark.parametrize(
    "number", ["2147483648", "4294967297", "9" * 5000], ids=["next", "2**32 + 1", "long"]
)
def test_a_number_that_clingo_changes_is_refused(number: str) -> None:
    """clingo makes 1 of 4294967297 without a message. A reader sees another number."""
    assert "larger than 2147483647" in refused(f"day({number}).")


def test_the_largest_number_keeps_its_value() -> None:
    found = _rules.derive("day(2147483647).", [], ("day",))
    assert found["day"] == {(2147483647,)}
    _language.check(GOOD + "day(2147483647).", "f.lp")


@pytest.mark.parametrize("number", ["0x10", "0b1", "0o7", "007", "1a", "٣"])
def test_a_number_in_another_form_is_refused(number: str) -> None:
    assert "line 3" in refused(f"day({number}).")


@pytest.mark.parametrize(
    "term",
    ["f(" * 200_000 + ")" * 200_000, "1+" * 200_000, "-" * 200_000],
    ids=["brackets", "sums", "signs"],
)
def test_a_very_deep_term_is_refused_and_does_not_crash(term: str) -> None:
    assert len(refused(f"a({term}1).")) < 300


@pytest.mark.parametrize("text", ["scope()", "'x'", "a'", "#sup", "link", '("a",)', "()"])
def test_an_argument_that_looks_plain_is_refused(text: str) -> None:
    assert "line 3" in refused(f"a({text}).")


def test_a_message_names_the_line_of_the_part_and_not_of_the_rule() -> None:
    assert refused("a(X) :-\n  node(X, _),\n  X != f(X).").startswith("f.lp, line 5: f(X)")


# ── A closed list ───────────────────────────────────────────────────────────


class _Unknown:
    """A part of a program that no version of clingo has yet."""

    class ast_type:  # noqa: N801
        name = "SomethingNew"

    class location:  # noqa: N801
        class begin:  # noqa: N801
            line = 7

        end = None

    def __str__(self) -> str:
        return "something new"


def test_a_statement_of_a_later_clingo_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed = _rules.parsed
    monkeypatch.setattr(_language, "parsed", lambda *given: [*parsed(*given), _Unknown()])
    with pytest.raises(RulesError, match=r"f\.lp, line 7: something new is no rule"):
        _language.check(GOOD + "% another text\n", "f.lp")


class _With:
    """A part of a program in which some attributes are replaced."""

    def __init__(self, part: object, **replaced: object) -> None:
        self.__dict__.update(replaced)
        self._part = part

    def __getattr__(self, name: str) -> object:
        return getattr(self._part, name)

    def __str__(self) -> str:
        return str(self._part)


@pytest.mark.parametrize("place", ["head", "atom of a head", "condition", "atom", "argument"])
def test_a_new_part_of_a_rule_is_refused_at_each_place(place: str) -> None:
    (_, rule) = _rules.parsed("a(X) :- node(X, _).", "f.lp")
    unknown = _Unknown()
    condition = rule.body[0]
    symbol = condition.atom.symbol
    new_argument = _With(condition.atom, symbol=_With(symbol, arguments=[unknown]))
    changed = {
        "head": lambda: _With(rule, head=unknown),
        "atom of a head": lambda: _With(rule, head=_With(rule.head, atom=unknown)),
        "condition": lambda: _With(rule, body=[unknown]),
        "atom": lambda: _With(rule, body=[_With(condition, atom=unknown)]),
        "argument": lambda: _With(rule, body=[_With(condition, atom=new_argument)]),
    }[place]()
    _language._check_statement(rule, "f.lp", [], [])
    with pytest.raises(RulesError, match="f.lp, line"):
        _language._check_statement(changed, "f.lp", [], [])


# ── Programs at random ──────────────────────────────────────────────────────

NAMES = ["node", "link", "result", "satisfied", "blocks", "note", "p", "q", "r", "scope", "state"]
TERMS = ["X", "Y", "Z", "_", "_X", '"a"', '"Requirement"', "0", "7", "scope", "X+1", "1..3", "-X"]
TERMS += ['link(X,"Refines",Y)', 'link("a",Y,Z)', "f(X)", "(X;Y)", "(X,Y)", "|X|", "@f(X)", "c"]
HEADS = ["{ %s }", "%s ; p", "not %s", "-%s", "%s : q(X)", "#false", ""]
CONDITIONS = ["#count { X : %s } > 1", "not not %s", "%s : q(X)", "#true", "X = Y + 1", "1 < X < 3"]


def _program(chance: random.Random, odd: float) -> str:
    """Some rules. ``odd`` is the share of parts that the language does not have."""

    def term() -> str:
        return chance.choice(TERMS if chance.random() < odd else TERMS[:10])

    def atom() -> str:
        name = chance.choice(NAMES)
        usual = {"link": 4, "satisfied": 1, "p": 1, "q": 1, "r": 3, "scope": 0}.get(name, 2)
        count = chance.randint(0, 4) if chance.random() < odd else usual
        return f"{name}({','.join(term() for _ in range(count))})" if count else name

    def condition() -> str:
        if chance.random() < odd:
            return chance.choice(CONDITIONS).replace("%s", atom())
        if chance.random() < 0.2:
            return f"{term()} {chance.choice(['=', '!=', '<', '<=', '>', '>='])} {term()}"
        return chance.choice(["", "", "not "]) + atom()

    rules = [GOOD]
    for _ in range(chance.randint(1, 5)):
        head = atom()
        if chance.random() < odd:
            head = chance.choice(HEADS).replace("%s", head)
        body = ", ".join(condition() for _ in range(chance.randint(0, 3)))
        rules.append(f"{head} :- {body}." if body else f"{head}.")
    return "\n".join(rules)


#: The values of a graph, and nothing else can come out of an accepted program.
FACTS = [
    *(_rules.Term("node", (name, "Requirement")) for name in "abc"),
    _rules.Term("result", ("b", "failed")),
    _rules.Term("link", ("a", "Refines", "b", "active")),
    _rules.Term("link", ("b", "Refines", "c", "pending")),
]


def test_accepted_programs_end_and_make_no_new_value() -> None:
    """clingo evaluates each accepted program, and says nothing but the number of answers.

    The values in each answer come from the facts and from the text of the program. That is
    why the number of statements has a limit, and why each program ends.
    """
    chance = random.Random(7)
    judged = 0
    for number in range(30_000):
        text = _program(chance, odd=0.0 if number % 3 else 0.05)
        if not accepted(text):
            continue
        judged += 1
        values = set(re.findall(r'"([^"]*)"|\b([0-9]+)\b', text))
        plain = {a or int(b) for a, b in values} | {_rules.Term("scope")}
        plain |= {value for fact in FACTS for value in fact.arguments}
        try:
            answer = _rules.derive(text, FACTS, ("satisfied", "blocks", "note", "p", "q", "r"))
        except RulesError as error:
            assert "exactly one answer" in str(error), text
            continue
        for name, statements in answer.items():
            for arguments in statements:
                match arguments:
                    case (_rules.Term("link", ends), reason) if name in ("blocks", "note"):
                        arguments = (*ends, reason)
                assert set(arguments) <= plain, text
    assert judged > 300


ODD_PARTS = re.compile(r"[#{}|@+&~]|-[a-zX]|\.\.|:(?!-)|not not|\([^()\"]*;|f\(|\(\(|< X <|\bc\b")


def test_no_accepted_program_holds_a_part_from_outside_the_language() -> None:
    chance = random.Random(11)
    judged = 0
    for _ in range(20_000):
        text = _program(chance, odd=0.03)
        if accepted(text):
            judged += 1
            assert not ODD_PARTS.search(text), text
    assert judged > 100


# ── The rules of affirmatrix ────────────────────────────────────────────────


def test_the_rules_of_affirmatrix_pass_the_check() -> None:
    assert satisfaction.rules_for(None).text


def test_the_documented_inputs_are_the_inputs_of_the_check() -> None:
    """The file of the rules describes each input, with the same number of arguments."""
    text = resources.files("affirmatrix.satisfaction").joinpath("verdict.lp").read_text("utf-8")
    part = text.split("% INPUTS\n")[1].split("% ANSWERS\n")[0]
    described = re.findall(r"^%   (\w+)\(([^)]*)\)$", part, flags=re.MULTILINE)
    assert {name: values.count(",") + 1 for name, values in described} == _language.INPUTS
