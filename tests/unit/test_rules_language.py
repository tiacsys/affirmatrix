"""Developer tests of the check of a file of rules (``satisfaction/_language.py``).

The acceptance tests refuse each construct one by one. These tests attack the check: with
programs that are made at random, and with texts that this module and clingo could read in
two different ways.
"""

from __future__ import annotations

import random
import re
from importlib import resources
from itertools import pairwise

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
        '% a\n#include "x".',
        '% %* a\n#include "x".',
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
        GOOD + '% #include "x".\n% %* #include "x". *%\nnote(scope, "#include").',
        "f.lp",
    )


# ── Signs that a reader does not see ────────────────────────────────────────


@pytest.mark.parametrize("code", ["2028", "2029", "200B", "FEFF", "202E", "E0041", "0000", "0085"])
@pytest.mark.parametrize(
    "line",
    ["% a{}b", "p(1). % a{}b", 'note(scope, "a{}b").', "p(1).{}", 'p("x") :- p(1), "a{}" != "b".'],
    ids=["comment", "comment behind a rule", "reason", "between rules", "text"],
)
def test_a_hidden_sign_is_refused_and_named_and_not_printed(code: str, line: str) -> None:
    sign = chr(int(code, 16))
    message = refused(line.format(sign))
    assert f"f.lp, line 3: the file holds U+{code} (" in message
    assert message.isprintable()


def test_a_hidden_sign_is_named_before_another_error_that_would_print_it() -> None:
    message = refused("p(1+1). % \u202e")
    assert "U+202E (RIGHT-TO-LEFT OVERRIDE)" in message


def test_the_line_ends_of_windows_and_a_tab_are_accepted() -> None:
    assert accepted(f"{GOOD}%\ta comment\n".replace("\n", "\r\n"))
    assert "U+000D" in refused("p(1).\r\r\n")
    assert "U+000D" in refused("p(1).\r")


# ── A name that depends on its own negation ─────────────────────────────────


def test_the_message_names_the_line_of_the_not_in_the_circle() -> None:
    message = refused("p(1) :-\n q(1).\nq(X) :- node(X, _),\n not r(X), not p(X).\nr(1).")
    assert message == "f.lp, line 6: q depends on its own negation, through 'not p'"


def test_a_long_circle_is_found_without_deep_recursion() -> None:
    names = [f"n{i}" for i in range(3_000)]
    rules = [f"{a}(1) :- {b}(1)." for a, b in pairwise(names)] + ['note(scope, "x") :- n0(1).']
    assert "its own negation" in refused("\n".join([*rules, f"{names[-1]}(1) :- not n0(1)."]))
    assert accepted("\n".join([GOOD, *rules, f"{names[-1]}(1) :- n0(1)."]))


def test_the_circles_are_the_names_that_need_each_other() -> None:
    """The one pass gives the same answer as a slow search from each name."""
    chance = random.Random(3)
    for _ in range(500):
        names = [(f"n{one}", 1) for one in range(chance.randint(1, 9))]
        needs = {
            one: set(chance.sample(names, chance.randint(0, min(3, len(names))))) for one in names
        }

        def behind(name: tuple[str, int], needs=needs) -> set[tuple[str, int]]:
            found, waiting = {name}, [name]
            while waiting:
                new = needs[waiting.pop()] - found
                found |= new
                waiting += new
            return found

        circle = _language._circles(needs)
        for one in names:
            for other in names:
                same = other in behind(one) and one in behind(other)
                assert (circle[one] == circle[other]) == same


# ── Texts and values ────────────────────────────────────────────────────────


def test_every_ignorable_sign_and_every_other_space_is_refused() -> None:
    codes = [code for first, last in _language._IGNORABLE for code in range(first, last + 1)]
    assert len(codes) == 4174  # The number that Unicode gives for this property.
    codes += [0xA0, 0x1680, *range(0x2000, 0x200B), 0x202F, 0x205F, 0x3000, 0x2800]
    for code in codes:
        assert f"U+{code:04X} (" in refused(f"% {chr(code)}")


def test_the_first_wrong_escape_is_named() -> None:
    assert r": \q is not" in refused(r'note(scope, "\\ \" \q \n").')
    assert "does not end on its line" in refused('note(scope, "a')
    assert "does not end on its line" in refused('note(scope, "a\\')


@pytest.mark.parametrize(
    "text",
    [
        'note(link(F, "Verfies", T), "x") :- link(F, _, T, _).',
        'is(X, V) :- result(X, V). is(X, V) :- link(X, _, _, V). note(X, "x") :- is(X, "Verfies").',
        "odd(X, V) :- link(X, _, _, V). odd(X, V) :- result(X, V)."
        ' note(X, "x") :- odd(X, _), link(X, _, _, V), V = "Verfies".',
    ],
    ids=["item of a finding", "a place with two kinds of values", "variable of an input"],
)
def test_an_unknown_value_is_found_at_a_less_usual_place(text: str) -> None:
    assert "The known values are" in refused(text)


@pytest.mark.parametrize(
    "text",
    [
        'told(X, S) :- result(X, S). told(X, "no test") :- node(X, _). note(X, "x") :- told(X, _).',
        'told(X, S) :- result(X, S). note(X, "x") :- told(X, S), S = "no test".',
    ],
    ids=["argument", "variable"],
)
def test_a_word_of_the_project_at_a_shared_place_gets_a_hint(text: str) -> None:
    message = refused(text)
    assert '"no test" is not a result. Argument 2 of told also holds a result.' in message
    assert "For a word of your own, use a name of its own." in message


def test_a_wrong_value_at_an_input_gets_no_hint_about_a_name() -> None:
    for text in (
        'note(X, "x") :- result(X, "fail").',
        'note(X, "x") :- result(X, S), S = "fail".',
        'note(link(F, "Verfies", T), "x") :- link(F, _, T, _).',
    ):
        message = refused(text)
        assert "a word of your own" not in message
        assert "The known values are" in message


def test_a_fact_with_a_variable_is_refused_because_the_variable_has_no_value() -> None:
    assert "X has no value here" in refused("p(X).")
    assert "X has no value here" in refused("p(X) :- node(_, _).")


def test_a_variable_counts_at_each_place_of_its_rule_only() -> None:
    assert "Y stands only one time" in refused(
        'note(X, "x") :- node(X, Y). note(X, "y") :- link(X, _, Y, _), node(Y, _).'
    )
    assert accepted(GOOD + 'note(X, "x") :- link(X, _, X, _).')
    assert accepted(GOOD + 'note(link(F, T, X), "x") :- link(F, T, X, S), S != "active".')


def test_a_variable_at_an_input_knows_only_the_values_of_this_input() -> None:
    joined = "is(X, V) :- result(X, V). is(X, V) :- link(X, _, _, V)."
    assert "the state of a link" in refused(
        joined + ' note(X, "x") :- is(X, V), link(X, _, _, V), V = "passed".'
    )


def test_a_value_in_letters_of_another_alphabet_is_shown_in_ascii_too() -> None:
    message = refused('note(X, "x") :- link(X, _, _, "\u0430ctive").')
    assert r"'\u0430ctive'" in message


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
    _language.check(GOOD + 'day(2147483647). note(scope, "x") :- day(_).', "f.lp")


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
TYPED = {
    ("node", 1): ['"Requirement"', '"Waiver"'],
    ("link", 1): ['"Refines"', '"Verifies"'],
    ("link", 3): ['"active"', '"pending"'],
    ("result", 1): ['"failed"', '"error"'],
}
NEEDED = {"p": "p(_)", "q": "q(_)", "r": "r(_,_,_)"}
HEADS = ["{ %s }", "%s ; p", "not %s", "-%s", "%s : q(X)", "#false", ""]
CONDITIONS = ["#count { X : %s } > 1", "not not %s", "%s : q(X)", "#true", "X = Y + 1", "1 < X < 3"]


def _program(chance: random.Random, odd: float) -> str:
    """Some rules. ``odd`` is the share of parts that the language does not have."""

    def term(place: tuple[str, int] = ("", 0)) -> str:
        if place in TYPED and chance.random() < 0.7:
            return chance.choice(TYPED[place])
        if place in TYPED and chance.random() < 0.9:
            return chance.choice("XYZ_")
        return chance.choice(TERMS if chance.random() < odd else TERMS[:10])

    def atom() -> str:
        name = chance.choice(NAMES)
        if name in ("blocks", "note") and chance.random() > odd:
            return f'{name}({term()},"x")'
        usual = {"link": 4, "satisfied": 1, "p": 1, "q": 1, "r": 3, "scope": 0}.get(name, 2)
        count = chance.randint(0, 4) if chance.random() < odd else usual
        return f"{name}({','.join(term((name, one)) for one in range(count))})" if count else name

    def condition() -> str:
        if chance.random() < odd:
            return chance.choice(CONDITIONS).replace("%s", atom())
        if chance.random() < 0.2:
            return f"{term()} {chance.choice(['=', '!=', '<', '<=', '>', '>='])} {term()}"
        return chance.choice(["", "", "not "]) + atom()

    rules = [GOOD]
    for _ in range(chance.randint(1, 5)):
        head = atom()
        if head.startswith(tuple("pqr")):  # An entry point needs the name.
            rules.append(f'note(scope,"used") :- {NEEDED[head[0]]}.')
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


def test_accepted_programs_have_one_answer_and_make_no_new_value() -> None:
    """clingo evaluates each accepted program, and says nothing but the number of answers.

    The values in each answer come from the facts and from the text of the program. That is
    why the number of statements has a limit, and why each program ends.
    """
    chance = random.Random(7)
    judged = 0
    for number in range(10_000):
        text = _program(chance, odd=0.0 if number % 3 else 0.05)
        if not accepted(text):
            continue
        judged += 1
        values = set(re.findall(r'"([^"]*)"|\b([0-9]+)\b', text))
        plain = {a or int(b) for a, b in values} | {_rules.Term("scope")}
        plain |= {value for fact in FACTS for value in fact.arguments}
        answer = _rules.derive(text, FACTS, ("satisfied", "blocks", "note", "p", "q", "r"))
        for name, statements in answer.items():
            for arguments in statements:
                match arguments:
                    case (_rules.Term("link", ends), reason) if name in ("blocks", "note"):
                        arguments = (*ends, reason)
                assert set(arguments) <= plain, text
    assert judged > 100


ODD_PARTS = re.compile(r"[#{}|@+&~]|-[a-zX]|\.\.|:(?!-)|not not|\([^()\"]*;|f\(|\(\(|< X <|\bc\b")


def test_no_accepted_program_holds_a_part_from_outside_the_language() -> None:
    chance = random.Random(11)
    judged = 0
    for _ in range(7_000):
        text = _program(chance, odd=0.03)
        if accepted(text):
            judged += 1
            assert not ODD_PARTS.search(text), text
    assert judged > 80


# ── The rules of affirmatrix ────────────────────────────────────────────────


def test_the_rules_of_affirmatrix_pass_the_check() -> None:
    assert satisfaction.rules_for(None).text


def test_the_documented_inputs_are_the_inputs_of_the_check() -> None:
    """The file of the rules describes each input, with the same number of arguments."""
    text = resources.files("affirmatrix.satisfaction").joinpath("verdict.lp").read_text("utf-8")
    part = text.split("% INPUTS\n")[1].split("% ANSWERS\n")[0]
    described = re.findall(r"^%   (\w+)\(([^)]*)\)$", part, flags=re.MULTILINE)
    assert {name: values.count(",") + 1 for name, values in described} == _language.INPUTS
