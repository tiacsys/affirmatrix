"""Verification suite for the check of the rules that a project brings.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Most tests
write a file of rules into a case and ask ``proof check``, as a person would. The rules
are good, except one line, which is always line 41.

Some of these programs need all the memory of the computer if they run. The test for
them uses a separate process with a limit.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from affirmatrix import satisfaction
from affirmatrix.records import LinkState, TestResult

from . import rules_support as support
from .evidence_support import Session
from .project_rules_support import (
    JUDGED,
    LENIENT,
    RULES_FILE,
    Answer,
    bring_rules,
    judge,
    judged_case,
    rules_of_affirmatrix,
    write_rules,
)

LINE = 41


@pytest.fixture(scope="module")
def _made() -> dict[str, Session]:
    return {}


@pytest.fixture
def check(_made, tmp_path_factory, capsys) -> Callable[[str | bytes], Answer]:
    """Ask ``proof check`` with these rules. The tests of this module share one case."""
    if not _made:
        opened = judged_case(tmp_path_factory.mktemp("judged"), capsys)
        bring_rules(opened.case, LENIENT)
        _made["case"] = opened
    opened = _made["case"]

    def asked(rules: str | bytes) -> Answer:
        write_rules(opened.case, rules)
        return judge(capsys, opened, "check")

    return asked


def _with_line(text: str) -> str:
    """Good rules, and ``text`` as line 41 of the file."""
    lines = LENIENT.splitlines()
    return "\n".join([*lines, *["%"] * (LINE - 1 - len(lines)), text, ""])


def _bare(text: str) -> str:
    """The text without blanks and brackets, so that two spellings of a term are equal."""
    return re.sub(r"[\s()]", "", text)


def _assert_refused(answer: Answer, *constructs: str) -> None:
    """The command refused the rules, and names the file, line 41 and one of the constructs."""
    assert answer.status == 2, answer.text
    assert RULES_FILE in answer.text, answer.text
    after = answer.text.split(RULES_FILE, 1)[1]
    assert re.search(rf"\b{LINE}\b", after), answer.text
    assert any(_bare(one) in _bare(answer.text) for one in constructs), answer.text


# ── What the language holds ──────────────────────────────────────────────────

EVERYTHING = """\
% A comment,\twith a tab and a sign outside ASCII: ä
satisfied(Item) :- node(Item, "Requirement"), not gap(Item).
gap(Item) :- node(Item, "Requirement"), not linked(Item).  % a comment behind a rule
linked(Item) :- link(_, _, Item, State), State = "active".

above(Low, High) :- link(Low, "Refines", High, _).
above(Low, High) :- above(Low, Middle), above(Middle, High).
circle :- above(Item, Item).

first(20260101).  zero(0).  whole(scope).
early(Item) :- expiry(Item, Day), first(First), Day < First, Day <= First, First > Day,
    First >= Day, First != Day, 1 < 2, "a" != "b".
old(Item) :- revision(Item, One), current_revision(Other), One != Other.

blocks(Item, "the waiver is too old") :- early(Item).
blocks(Item, "the outcome is too old") :- old(Item), evaluation_date(_).
blocks(link(From, "Refines", To), "a link leads nowhere") :- link(From, "Refines", To, "broken").
blocks(link("A", "Refines", "B"), "the need refines itself") :- circle, link("A", _, "B", _).
blocks(scope, "a run failed") :- result(_, "failed").
note(scope, "every \\"form\\" of a rule \\\\") :- whole(scope), zero(0), not circle.
"""


def test_rules_with_everything_that_the_language_holds_are_accepted(check) -> None:
    """Rules that use every form of the language are accepted and give their answer.

    The rules of a case hold comments, facts, rules that use themselves, ``not``, the sign
    ``_``, texts, a text with quotation marks and a backslash, whole numbers, the constant
    ``scope``, all six comparisons, every input and a link as the item of a finding. The report of
    :cmd:`proof check` holds exactly the one note that these rules give for the case.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-698
    """
    answer = check(EVERYTHING)

    assert answer.status == 0, answer.text
    assert findings_of(answer) == ['  info: every "form" of a rule \\ (the scope)']


def findings_of(answer: Answer) -> list[str]:
    """The lines of the findings in the text report of ``proof check``."""
    return [line for line in answer.out.splitlines() if line.startswith("  ")]


# ── What the language does not hold ──────────────────────────────────────────

#: A name for the test, the line, and the ways in which a message can name the construct.
REFUSED = [
    # Calculation, intervals and functions: they can make new values.
    ("sum-in-a-head", "day(Day+1) :- expiry(_, Day), Day < 5.", "Day+1"),
    ("sum-in-a-condition", "day(Next) :- expiry(_, Day), Next = Day+1.", "Day+1"),
    ("sum-in-a-comparison", "late :- expiry(_, Day), Day > 2000+26.", "2000+26"),
    ("sum-in-an-argument", "late :- expiry(_, Day), expiry(_, Day-1).", "Day-1"),
    ("negative-variable", "day(-Day) :- expiry(_, Day).", "-Day"),
    ("absolute-value", "day(|Day|) :- expiry(_, Day).", "|Day|"),
    ("sum-of-numbers", "day(1+1).", "1+1"),
    ("sum-in-an-item", 'blocks(Day*2, "x") :- expiry(_, Day).', "Day*2"),
    ("interval-in-a-head", "day(1..3).", "1..3"),
    ("interval-in-a-condition", "late :- expiry(_, Day), Day = 1..3.", "1..3"),
    ("interval-in-an-argument", "late :- expiry(_, 1..3).", "1..3"),
    ("external-function", "day(@today()).", "@today"),
    ("external-function-in-a-condition", "late :- expiry(_, @today()).", "@today"),
    ("function-in-a-head", 'pair(both("A", "B")).', "both"),
    ("function-in-a-condition", 'one("A"). pair :- one(both("A", "B")).', "both"),
    ("function-in-a-comparison", 'one(X) :- node(X, _), X != both("A").', "both"),
    ("tuple", 'pair(("A", "B")).', '"A","B"'),
    ("other-constant", "level(important).", "important"),
    ("other-constant-in-a-condition", "high :- node(important, _).", "important"),
    ("infimum", "day(#inf).", "#inf"),
    ("supremum", "late :- expiry(_, #sup).", "#sup"),
    # A link stands only in the item of a finding.
    ("link-in-another-name", 'seen(link("A", "Refines", "B")).', "link"),
    ("link-in-a-condition", 'one("A"). x :- one(link("A", "Refines", "B")).', "link"),
    ("link-in-a-comparison", 'x(X) :- node(X, _), X = link("A", "Refines", "B").', "link"),
    ("link-in-a-link", 'blocks(link(link("A", "B", "C"), "B", "C"), "x").', "link"),
    ("link-of-two", 'blocks(link("A", "B"), "x").', "link"),
    ("link-as-reason", 'blocks("A", link("A", "Refines", "B")).', "link"),
    # More than one value, or more than one answer.
    ("pool-in-a-finding", 'blocks(("SREQ-1"; "SREQ-2"), "x").', '"SREQ-1";"SREQ-2"', "pool"),
    ("pool-in-a-reason", 'note(scope, ("x"; "y")).', '"x";"y"', "pool"),
    ("pool-of-arguments", 'chosen("A"; "B").', '"A";"B"', "pool"),
    ("pool-in-a-condition", 'x :- node(("A"; "B"), _).', '"A";"B"', "pool"),
    ("choice", '{ chosen("A") }.', '{chosen"A"}', "choice"),
    ("choice-with-bounds", '1 { chosen("A"); chosen("B") } 1.', '{chosen"A";', "choice"),
    ("disjunction", 'chosen("A") ; chosen("B").', 'chosen"A";chosen"B"', "disjunction"),
    ("conditional-head", "chosen(X) : node(X, _).", "chosenX:nodeX,_", "condition"),
    ("constraint", ':- node(_, "Waiver").', ':-node_,"Waiver"', "constraint", "no head"),
    ("false-as-head", '#false :- node(_, "Waiver").', "#false", "constraint", "no head"),
    ("comparison-as-head", "1 < 2.", "1<2", "comparison"),
    # Aggregates and conditions that are no name and no comparison of two arguments.
    ("count", "many :- #count { X : node(X, _) } > 2.", "#count", "aggregate"),
    ("sum", "many :- 2 < #sum { D, X : expiry(X, D) }.", "#sum", "aggregate"),
    ("set-in-a-condition", "many :- 2 { node(X, _) }.", "nodeX,_", "aggregate"),
    ("aggregate-as-head", "#count { X : chosen(X) : node(X, _) } 1.", "#count", "aggregate"),
    ("conditional-literal", 'x :- result(X, "passed") : node(X, _).', 'resultX,"passed":'),
    ("true", "x :- #true.", "#true"),
    ("false", "x :- not #false.", "#false", "#true"),
    ("chained-comparison", "x :- expiry(_, D), 1 < D < 3.", "1<D<3"),
    ("double-not", 'x :- not not node("A", _).', "not not"),
    ("negated-comparison", "x :- expiry(_, D), not D < 3.", "not D<3"),
    # Strong negation makes a second name that looks like the first.
    ("negated-finding", '-blocks(scope, "x").', "-blocks", "negation"),
    ("negated-note", '-note(scope, "x").', "-note", "negation"),
    ("negated-input", '-node("A", "Waiver").', "-node", "negation"),
    ("negated-condition", '-odd("A"). x :- -odd("A").', "-odd", "negation"),
    # Findings: a fixed reason, and no use in a condition.
    ("reason-from-a-variable", "blocks(Item, Reason) :- result(Item, Reason).", "Reason"),
    ("reason-of-a-note", "note(Item, Reason) :- result(Item, Reason).", "Reason"),
    ("number-as-reason", "blocks(scope, 7).", "7"),
    ("constant-as-reason", "note(scope, scope).", "scope"),
    ("finding-as-condition", 'x :- blocks(_, "x").', "blocks"),
    ("no-finding-as-condition", 'x(I) :- node(I, _), not note(I, "x").', "note"),
    # Variables without a value.
    ("variable-in-a-fact", "chosen(Item).", "Item"),
    ("variable-only-under-not", 'chosen(Item) :- not node(Item, "Waiver").', "Item"),
    ("variable-only-in-a-comparison", 'chosen(Item) :- Item = "A".', "Item"),
    ("variable-in-a-comparison", "x :- node(_, _), Item != 3.", "Item"),
    ("variable-in-an-item", 'blocks(Item, "x").', "Item"),
    ("any-value-in-a-head", 'chosen(_) :- node(_, "Waiver").', "_"),
    # Statements that are no rule. Some of them hide rules or add them.
    ("program", "#program later.", "#program"),
    ("program-base", "#program base.", "#program"),
    ("show", "#show blocks/2.", "#show"),
    ("show-nothing", "#show.", "#show"),
    ("show-term", "#show X : satisfied(X).", "#show"),
    ("defined", "#defined lnik/4.", "#defined"),
    ("constant-definition", "#const scope = 3.", "#const"),
    ("external", '#external node("A", "Waiver").', "#external"),
    ("minimize", "#minimize { 1 : node(_, _) }.", "#minimize", "minimize", "weak"),
    ("maximize", "#maximize { 1 : node(_, _) }.", "#maximize", "minimize", "weak"),
    ("weak-constraint", ":~ node(_, _). [1]", ":~", "weak"),
    ("script", "#script (lua) function today() return 1 end #end.", "#script"),
    ("project", "#project satisfied/1.", "#project"),
    ("heuristic", "#heuristic satisfied(X) : node(X, _). [1, true]", "#heuristic"),
    ("edge", "#edge (1, 2).", "#edge"),
    ("theory", "#theory own { }.", "#theory"),
    ("theory-atom", "&own { }.", "&own"),
    # A comment on several lines: a reader can take a rule in it for a real one.
    ("long-comment", '%* blocks(scope, "x"). *%', "%*"),
    ("long-comment-behind-a-rule", 'one("A"). %* a comment *%', "%*"),
    ("long-comment-in-a-long-comment", '%* %* *% blocks(scope, "x"). *%', "%*"),
    ("end-of-a-long-comment-in-a-comment", '%* % *%\nblocks(scope, "x").\n*%', "%*"),
    # A backslash in a text, and a reason that nobody can see.
    ("line-end-in-a-reason", r'note(scope, "one\ntwo").', r"\n"),
    ("line-end-in-a-condition", r'note(scope, "x") :- node("one\ntwo", _).', r"\n"),
    ("escaped-tab", r'note(scope, "one\ttwo").', r"\t"),
    ("escaped-code", r'note(scope, "one\u0041").', r"\u"),
    ("escaped-letter", r'note(scope, "one\q").', r"\q"),
    ("escape-behind-a-backslash", r'note(scope, "one\\\n").', r"\n"),
    ("empty-reason", 'note(scope, "").', "reason"),
    ("blank-reason", 'note(scope, "  ").', "reason"),
    ("reason-of-a-tab", 'blocks(scope, "\t").', "reason"),
]

#: A sign that a reader does not see, or that makes the line look different: its code point.
SIGNS = {
    "right-to-left-override": "202E",
    "left-to-right-embedding": "202A",
    "left-to-right-isolate": "2066",
    "end-of-an-isolate": "2069",
    "right-to-left-mark": "200F",
    "arabic-letter-mark": "061C",
    "backspace": "0008",
    "escape": "001B",
    "delete": "007F",
    "next-line": "0085",
    "carriage-return": "000D",
    "soft-hyphen": "00AD",
    "zero-width-space": "200B",
    "word-joiner": "2060",
    "byte-order-mark": "FEFF",
    "line-separator": "2028",
    "tag-letter": "E0041",
    # These ones have no control or format category in Unicode, and nobody sees them either.
    "combining-grapheme-joiner": "034F",
    "hangul-choseong-filler": "115F",
    "hangul-filler": "3164",
    "halfwidth-hangul-filler": "FFA0",
    "khmer-vowel-inherent-aq": "17B4",
    "variation-selector-16": "FE0F",
    "variation-selector-17": "E0100",
    "unassigned-ignorable": "2065",
    "unassigned-ignorable-tag": "E0FFF",
    "braille-pattern-blank": "2800",
    # Spaces that are not the usual one.
    "no-break-space": "00A0",
    "ogham-space-mark": "1680",
    "em-space": "2003",
    "narrow-no-break-space": "202F",
    "ideographic-space": "3000",
}


def _signs() -> Iterator:
    """Each sign in a comment before a rule, and in the reason of a finding."""
    for name, code in SIGNS.items():
        sign = chr(int(code, 16))
        shown = (f"U+{code}", repr(sign)[1:-1], name.replace("-", " "))
        hidden = f'a comment{sign}blocks(scope, "x").'
        yield pytest.param(f"% {hidden}", shown, id=f"{name}-in-a-comment")
        yield pytest.param(f'note(scope, "a{sign}b").', shown, id=f"{name}-in-a-reason")
    yield pytest.param(
        'one("A").\rtwo("B").',
        ("U+000D", r"\r", "carriage return"),
        id="carriage-return-between-rules",
    )


@pytest.mark.parametrize(
    ("text", "constructs"),
    [
        *(pytest.param(one[1], one[2:], id=one[0]) for one in REFUSED),
        *_signs(),
    ],
)
def test_a_construct_outside_the_language_is_refused(
    check, text: str, constructs: tuple[str, ...]
) -> None:
    """Rules with one construct outside the language are refused, with its file and line.

    A case has rules that are accepted. The test puts one more line into the file, as line
    41. The line holds one construct that the language does not have, for example a
    calculation, an interval, a choice, an aggregate, a reason that is a variable, a
    variable without a value, or a statement such as ``#show``. Other lines hold a comment
    on several lines, an escape sequence such as ``\\n``, or a reason without a visible sign.
    The last ones hold a sign that a reader does not see, in a comment and in a reason: a
    control sign, a sign for the direction, an ignorable sign or an unusual space.
    :cmd:`proof check` gives no verdict and ends with status 2. The message holds
    the name of the file, the number 41 and the construct. It names a sign and does not print
    the sign itself.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-699
    """
    answer = check(_with_line(text))

    _assert_refused(answer, *constructs)
    assert not {chr(int(code, 16)) for code in SIGNS.values()} & set(answer.text)


@pytest.mark.parametrize("content", ['chosen("A").\n', "% only a comment\n", ""])
def test_a_file_that_the_rules_include_is_refused(check, tmp_path, content: str) -> None:
    """Rules that include another file are refused, whatever the other file holds.

    Line 41 of the rules includes a second file. This file exists. It holds a good rule, or
    only a comment, or nothing. :cmd:`proof check` ends with status 2 each time. The message
    holds the name of the file of the rules, the number 41 and the construct.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-700
    """
    other = tmp_path / "other.lp"
    other.write_text(content, encoding="utf-8")

    _assert_refused(check(_with_line(f'#include "{other}".')), "#include")


#: Evaluates rules with little memory and time, and prints the message of the refusal.
EVALUATE_WITH_A_LIMIT = """
import resource, sys
resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
from affirmatrix import satisfaction
from specification import rules_support
built = rules_support.build([rules_support.requirement("SREQ-1")])
try:
    satisfaction.evaluate(built, rules=sys.stdin.read())
except satisfaction.RulesError as refused:
    print(refused)
"""


@pytest.mark.parametrize(
    "text",
    ["grows(X+1) :- grows(X).", "grows(Y) :- grows(X), Y = X+1."],
    ids=["calculation-in-the-head", "calculation-in-a-condition"],
)
def test_rules_that_never_end_are_refused_and_do_not_run(text: str) -> None:
    """Rules that count for ever are refused before anything evaluates them.

    Rules count from 1 upwards without an end. One program calculates the next number in the
    head of a rule, and the other one in a condition. A separate process with little memory
    evaluates each program for a graph with one requirement. The satisfaction evaluator
    refuses the rules. The message holds the calculation and its line. The process does not
    reach a limit.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-701
    """
    tests = str(Path(__file__).resolve().parents[1])
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            f"import sys; sys.path.insert(0, {tests!r})\n{EVALUATE_WITH_A_LIMIT}",
        ],
        input=_with_line(f"grows(1). {text}"),
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert done.returncode == 0, done.stderr[-500:]
    assert _bare("X+1") in _bare(done.stdout)
    assert re.search(rf"\b{LINE}\b", done.stdout)


@pytest.mark.parametrize(
    "line",
    [b'chosen("A" .', b'chosen("A").\0', b'chosen("\xff").', b'"text"', b'chosen("A")'],
    ids=["open-bracket", "nul-character", "no-utf-8", "text-as-rule", "no-full-stop"],
)
def test_a_file_that_is_no_program_is_refused(check, line: bytes) -> None:
    """A file that the rules engine cannot read as rules is refused, with its name.

    Line 41 of the rules has a bracket that nothing closes, a NUL character, a byte that is
    not valid in UTF-8, a text without a name, or no full stop at its end.
    :cmd:`proof check` ends with status 2, and the message holds the name of the file.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-702
    """
    answer = check(_with_line("@@").encode("utf-8").replace(b"@@", line))

    assert answer.status == 2, answer.text
    assert RULES_FILE in answer.text, answer.text


# ── Names ────────────────────────────────────────────────────────────────────

SATISFIED = 'satisfied(Item) :- node(Item, "Requirement").\n'
BLOCKS = 'blocks(Item, "an error") :- result(Item, "error").\n'


@pytest.mark.parametrize(
    ("rules", "missing"),
    [
        pytest.param(SATISFIED, {"blocks"}, id="no-blocks"),
        pytest.param(BLOCKS, {"satisfied"}, id="no-satisfied"),
        pytest.param(SATISFIED + f"% {BLOCKS}", {"blocks"}, id="blocks-in-a-comment"),
        pytest.param(SATISFIED + BLOCKS.replace("blocks(", "note("), {"blocks"}, id="only-a-note"),
        pytest.param(
            SATISFIED + 'blocks(Item) :- result(Item, "error").\n', {"blocks"}, id="blocks-with-one"
        ),
        pytest.param(
            BLOCKS + "satisfied(Item, Type) :- node(Item, Type).\n",
            {"satisfied"},
            id="satisfied-with-two",
        ),
        pytest.param("", {"satisfied", "blocks"}, id="empty-file"),
    ],
)
def test_rules_without_an_entry_point_are_refused(check, rules: str, missing: set[str]) -> None:
    """Rules without a rule for satisfied or for blocks are refused, and the message says which.

    The rules of a case leave out one of the two entry points, or both. In some files, the
    entry point stands only in a comment, or it has another number of arguments.
    :cmd:`proof check` ends with status 2. The message names each entry point that is
    missing, and it does not name the other one.

    :verifies: SEG-SREQ-512
    :test-id: SEG-TS-703
    """
    answer = check(rules)

    assert answer.status == 2, answer.text
    named = {one for one in ("satisfied", "blocks") if re.search(rf"\b{one}\b", answer.text)}
    assert named == missing, answer.text


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ('node("SREQ-NEW", "Requirement").', "node"),
        ('link(From, Type, To, "active") :- link(From, Type, To, "pending").', "link"),
        ('link("A", "Refines", "B").', "link"),
        ('result(Outcome, "passed") :- node(Outcome, "TestOutcome").', "result"),
        (
            'revision(Outcome, Now) :- node(Outcome, "TestOutcome"), current_revision(Now).',
            "revision",
        ),
        ("expiry(Waiver, 20991231) :- expiry(Waiver, _).", "expiry"),
        ('current_revision("r1").', "current_revision"),
        ("evaluation_date(20200101).", "evaluation_date"),
    ],
    ids=[
        "node",
        "second-state-of-a-link",
        "link-with-three",
        "result",
        "revision",
        "expiry",
        "current-revision",
        "evaluation-date",
    ],
)
def test_rules_that_define_an_input_are_refused(check, text: str, name: str) -> None:
    """Rules that give a value to an input are refused.

    Line 41 of the rules has one of the seven inputs in its head. One such line gives a
    second state to each link that nobody has affirmed. Another line uses the name ``link``
    with three arguments. :cmd:`proof check` ends with status 2. The message holds the name
    of the file, the number 41 and the input.

    :verifies: SEG-SREQ-513
    :test-id: SEG-TS-704
    """
    _assert_refused(check(_with_line(text)), name)


@pytest.mark.parametrize(
    ("text", "name"),
    [
        (
            'alone(X) :- node(X, _), not lnik(X, "Refines", _, _).  blocks(X, "x") :- alone(X).',
            "lnik",
        ),
        ('alone(X) :- node(X, _), lnik(X, _, _, _).  blocks(X, "x") :- alone(X).', "lnik"),
        ('blocks(X, "x") :- node(X).', "node"),
        ('blocks(X, "x") :- node(X, _), not link(X, _, _).', "link"),
        ('one("A"). blocks(X, "x") :- one(X), not one(X, X).', "one"),
        ('blocks(scope, "x") :- node(_, _), not finished.', "finished"),
        ('blocks(scope, "x") :- node(_, _), not satisfied.', "satisfied"),
    ],
    ids=[
        "misspelled-under-not",
        "misspelled",
        "input-with-one",
        "input-with-three-under-not",
        "own-name-with-two",
        "name-without-arguments",
        "entry-point-without-arguments",
    ],
)
def test_a_condition_with_a_name_that_nothing_defines_is_refused(
    check, text: str, name: str
) -> None:
    """Rules that use a name which is no input and has no rule are refused.

    A condition on line 41 uses a misspelled name, with and without ``not``. Other lines use
    an input, a name of the project or an entry point with a number of arguments that it
    does not have. :cmd:`proof check` ends with status 2. The message holds the name of the
    file, the number 41 and the name.

    :verifies: SEG-SREQ-514
    :test-id: SEG-TS-705
    """
    _assert_refused(check(_with_line(text)), name)


@pytest.mark.parametrize(
    ("text", "names"),
    [
        pytest.param(
            'block(Item, "a failure") :- result(Item, "failed").',
            {"block"},
            id="block",
        ),
        pytest.param(
            'notes(Item, "a failure") :- result(Item, "failed").',
            {"notes"},
            id="notes",
        ),
        pytest.param("blocks_all.", {"blocks_all"}, id="fact"),
        pytest.param(
            "one(X) :- node(X, _), two(X).  two(X) :- one(X).",
            {"one", "two"},
            id="two-names-that-use-each-other",
        ),
        pytest.param(
            'one(X) :- node(X, _).  two(X) :- one(X).  block(X, "x") :- two(X).',
            {"block", "one", "two"},
            id="chain-to-a-misspelled-head",
        ),
        pytest.param(
            "one(X) :- node(X, _), not satisfied(X).",
            {"one"},
            id="uses-an-entry-point",
        ),
        pytest.param(
            "one(X) :- one(X), node(X, _).",
            {"one"},
            id="uses-only-itself",
        ),
        pytest.param(
            'one("A").  one("A", "B").  blocks(X, "never") :- node(X, _), one(X).',
            {"one"},
            id="other-number-of-arguments",
        ),
        pytest.param(
            "satisfied(Item, Type) :- node(Item, Type).", {"satisfied"}, id="entry-point-with-two"
        ),
        pytest.param(
            'discarded(Item) :- result(Item, "skipped").',
            {"discarded"},
            id="discarded",
        ),
    ],
)
def test_a_name_that_no_entry_point_needs_is_refused(check, text: str, names: set[str]) -> None:
    """Rules with a name on which no entry point depends are refused.

    Line 41 of the rules misspells ``blocks`` or ``note`` in a head, so a finding is lost. Or
    it defines a name that nothing uses, a chain of names that ends at a misspelled head, two
    names that use only each other, or a name whose other number of arguments is used.
    :cmd:`proof check` ends with status 2. The message holds the name of the file, the number
    41 and such a name.

    :verifies: SEG-SREQ-552
    :test-id: SEG-TS-754
    """
    answer = check(_with_line(text))

    _assert_refused(answer, *names)
    assert re.search(rf"\b({'|'.join(names)})\b", answer.text)


# ── Variables ────────────────────────────────────────────────────────────────

#: The rule of the manual for two tests, with one wrong name of a variable.
MISSPELLED_VARIABLE = """\
two_tests(Item) :-
    present_link(One, "Verifies", Itm, "active"),
    present_link(Other, "Verifies", Item, "active"), One != Other.
blocks(Item, "the requirement has fewer than two tests") :-
    leaf(Item), not two_tests(Item).
"""


def test_a_variable_that_stands_one_time_in_its_rule_is_refused(check) -> None:
    """A variable that stands only one time in its rule is refused, and ``_`` is accepted.

    A project adds a rule to a copy of the rules of affirmatrix: each requirement needs two
    tests. One ``Item`` in this rule is misspelled as ``Itm``, so tests of other requirements
    would count. :cmd:`proof check` ends with status 2. The message holds the name of the
    file, the line, the variable, and the hint to write ``_``. In other rules, line 41 has a
    variable that stands one time in a condition, in a head, in a comparison or after
    ``not``. Each of them is refused, with its name in the message. With ``_`` in the place
    of a variable in a condition, the rules are accepted. The rules of affirmatrix and the
    correct rule for two tests are accepted too.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-776
    """
    own = rules_of_affirmatrix().decode("utf-8")
    answer = check(own + MISSPELLED_VARIABLE)
    assert answer.status == 2, answer.text
    line = own.count("\n") + 2
    assert re.search(rf"\b{line}\b", answer.text.split(RULES_FILE, 1)[1]), answer.text
    assert re.search(r"\bItm\b.*\b_ ", answer.text, re.DOTALL), answer.text

    for text in (
        'note(X, "x") :- link(X, _, Lonely, _).',
        'note(X, "x") :- node(X, _), node(Lonely, _).',
        'note(X, "x") :- node(X, _Lonely).',
        'note(Lonely, "x") :- node(_, _).',
        'note(X, "x") :- expiry(X, _), Lonely < 20270101.',
        'note(X, "x") :- node(X, _), not result(X, Lonely).',
        'name(Lonely). note(scope, "x") :- name(_).',
    ):
        answer = check(_with_line(text))
        _assert_refused(answer, "Lonely")

    for rules in (
        own,
        own + MISSPELLED_VARIABLE.replace("Itm", "Item"),
        _with_line('note(X, "x") :- link(X, _, _, _).'),
        _with_line('note(X, "x") :- link(X, _, X, _).'),
    ):
        assert check(rules).status in (0, 1), rules


# ── Values of the inputs ─────────────────────────────────────────────────────

NODE_TYPES = ("Requirement", "Implementation", "TestSpecification", "TestOutcome", "Waiver")
LINK_TYPES = ("Refines", "Verifies", "Implements", "Confirms", "Witnesses", "Excuses", "Calls")

UNKNOWN_VALUES = {
    "node": ('note(X, "x") :- node(X, "Requirment").', "Requirment"),
    "link": ('note(X, "x") :- link(X, "Verify", _, _).', "Verify"),
    "state": ('note(X, "x") :- link(X, _, _, "outdated").', "outdated"),
    "result": ('note(X, "x") :- result(X, "fail").', "fail"),
    "under-not": ('note(X, "x") :- node(X, _), not result(X, "skiped").', "skiped"),
    "comparison": ('note(X, "x") :- link(X, _, _, State), State != "actve".', "actve"),
    "comparison-turned-round": ('note(X, "x") :- result(X, Is), "fialed" = Is.', "fialed"),
    "type-of-a-link-as-node": ('note(X, "x") :- node(X, "Refines").', "Refines"),
    "type-of-a-node-in-a-link": ('note(X, "x") :- link(X, "Waiver", _, _).', "Waiver"),
    "result-as-state": ('note(X, "x") :- link(X, _, _, "passed").', "passed"),
    "capital-letter": ('note(X, "x") :- link(X, _, _, "Active").', "Active"),
    "blank-at-the-end": ('note(X, "x") :- result(X, "failed ").', "failed "),
    "cyrillic-letter": ('note(X, "x") :- link(X, _, _, "\u0430ctive").', "\u0430ctive"),
    "number": ('note(X, "x") :- node(X, 3).', "3"),
    "fact": ('kind("Refinez").  note(X, "x") :- link(X, Type, _, _), kind(Type).', "Refinez"),
    "state-in-a-fact": ('bad("actve").  note(X, "x") :- link(X, _, _, S), bad(S).', "actve"),
    "fact-under-not": (
        'good("actve").  note(X, "x") :- link(X, _, _, S), not good(S).',
        "actve",
    ),
    "two-names-between": (
        'a("fial").  b(R) :- a(R).  c(X, R) :- result(X, R).  note(X, "x") :- c(X, R), b(R).',
        "fial",
    ),
    "input-in-a-helper": (
        'is(X, State) :- link(X, _, _, State).  note(X, "x") :- is(X, "pendng").',
        "pendng",
    ),
    "comparison-behind-a-helper": (
        'is(X, State) :- link(X, _, _, State).  note(X, "x") :- is(X, S), S != "pendng".',
        "pendng",
    ),
    "joined-by-an-equation": (
        'one("Refinez").  note(X, "x") :- link(X, T, _, _), one(U), T = U.',
        "Refinez",
    ),
}


@pytest.mark.parametrize(("text", "value"), UNKNOWN_VALUES.values(), ids=UNKNOWN_VALUES)
def test_an_unknown_type_state_or_result_is_refused(check, text: str, value: str) -> None:
    """Rules that compare a type, a state or a result with an unknown value are refused.

    Line 41 of the rules misspells a value, or uses a value of another sort, a number or a
    letter of another alphabet. The value stands in an input, in a comparison, or in a rule
    of its own that is joined with the input through up to three names. :cmd:`proof check`
    ends with status 2. The message holds the name of the file, the number 41 and the value.

    :verifies: SEG-SREQ-553
    :test-id: SEG-TS-755
    """
    answer = check(_with_line(text))

    _assert_refused(answer, value)
    assert value in answer.text


MISSPELLED = [
    ('strong("Verifies").', 'strong("Verfies").', "Verfies"),
    ('strong(Type), State != "active".', 'strong(Type), State != "actve".', "actve"),
    (
        'verified(Item) :- present_link(_, "Verifies"',
        'verified(Item) :- present_link(_, "Verify"',
        "Verify",
    ),
    ('present(Waiver, "Waiver").', 'present(Waiver, "Waver").', "Waver"),
    ('result(Outcome, "error").', 'result(Outcome, "eror").', "eror"),
]


@pytest.mark.parametrize(("old", "new", "value"), MISSPELLED, ids=[one[2] for one in MISSPELLED])
def test_a_spelling_error_in_a_copy_of_the_rules_of_affirmatrix_is_refused(
    check, old: str, new: str, value: str
) -> None:
    """A copy of the rules of affirmatrix with one misspelled value is refused.

    A project copies the file ``verdict.lp`` and misspells one type, state or result. Most
    of these values stand behind helper names, and not in an input. One is the fact
    ``strong("Verfies")``: with it, a link that is not active does not block any more.
    :cmd:`proof check` ends with status 2. The message holds the name of the file, the line
    of the error and the value.

    :verifies: SEG-SREQ-553
    :test-id: SEG-TS-756
    """
    rules = rules_of_affirmatrix().decode("utf-8")
    assert old in rules
    line = rules[: rules.index(old)].count("\n") + 1

    answer = check(rules.replace(old, new, 1))

    assert answer.status == 2, answer.text
    assert value in answer.text
    assert re.search(rf"\b{line}\b", answer.text.split(RULES_FILE, 1)[1]), answer.text


def test_every_known_type_state_and_result_is_accepted(check) -> None:
    """Rules with every known type, state and result are accepted.

    The rules of a case name each type of a node, each type of a link, also ``Calls``, each
    state and each result. Each value stands in an input, in a comparison, and in a fact that
    is joined with the input. The rules also use free texts at other places: as an item, as a
    revision, and in a name of the project. :cmd:`proof check` accepts the rules, ends with
    status 0 and gives the one note of the rules.

    :verifies: SEG-SREQ-553
    :test-id: SEG-TS-757
    """
    sorts = {
        "node_type": ("node(X, {})", NODE_TYPES),
        "link_type": ("link(X, {}, _, _)", LINK_TYPES),
        "state": ("link(X, _, _, {})", tuple(LinkState)),
        "outcome": ("result(X, {})", tuple(TestResult)),
    }
    absent = 'X = "no such item"'
    rules = [LENIENT]
    for name, (form, values) in sorts.items():
        for value in values:
            rules.append(f'{name}("{value}").')
            rules.append(f'blocks(X, "never") :- {form.format(f'"{value}"')}, {absent}.')
            rules.append(f'blocks(X, "never") :- {form.format("V")}, V = "{value}", {absent}.')
        rules.append(f'blocks(X, "never") :- {form.format("V")}, {name}(V), {absent}.')
    rules += [
        'colour("green").',
        'blocks(X, "never") :- node(X, _), colour(X), X != "blue".',
        'blocks(X, "never") :- revision(X, "r1"), current_revision(Now), Now != "r2", colour(X).',
    ]

    answer = check("\n".join(rules) + "\n")

    assert answer.status == 0, answer.text
    assert findings_of(answer) == [f"  info: {JUDGED} (the scope)"]


# ── Names that depend on their own negation ──────────────────────────────────


@pytest.mark.parametrize(
    ("text", "names"),
    [
        pytest.param('stop :- not stop.  note(scope, "x") :- stop.', {"stop"}, id="one-rule"),
        pytest.param(
            'stop :- result(_, "failed"), not stop.  note(scope, "x") :- stop.',
            {"stop"},
            id="only-for-a-failure",
        ),
        pytest.param(
            'left :- not right.  right :- not left.  note(scope, "x") :- left.',
            {"left", "right"},
            id="two-rules",
        ),
        pytest.param(
            "one(X) :- node(X, _), two(X).  two(X) :- three(X).  three(X) :- four(X, X)."
            '  four(X, Y) :- link(X, _, Y, _), not one(X).  note(X, "x") :- one(X).',
            {"one", "two", "three", "four"},
            id="four-rules-and-one-not",
        ),
        pytest.param(
            'top(X) :- node(X, _), not child(X).  child(X) :- link(X, "Refines", Y, _), top(Y).'
            '  note(X, "x") :- top(X).',
            {"top", "child"},
            id="circle-that-this-graph-does-not-use",
        ),
        pytest.param(
            'odd(X) :- node(X, _), not satisfied(X).  satisfied(X) :- odd(X), node(X, "Waiver").',
            {"odd", "satisfied"},
            id="through-an-entry-point",
        ),
    ],
)
def test_a_name_that_depends_on_its_own_negation_is_refused(
    check, text: str, names: set[str]
) -> None:
    """Rules in which a name depends on its own negation are refused for every graph.

    Line 41 of the rules holds one or more rules. Each rule is in the language, but a name
    depends on ``not`` of itself, directly or through up to three other rules. Some of these
    circles do no harm for the graph of the test. :cmd:`proof check` ends with status 2. The
    message holds the name of the file, the number 41 and a name of the circle. The
    evaluator and the package gate also refuse the rules, with the same line and name. They
    do it for a graph with a passed outcome, for one with a failed outcome, and for an empty
    graph.

    :verifies: SEG-SREQ-515
    :test-id: SEG-TS-706
    """
    rules = _with_line(text)
    named = re.compile(rf"\b({'|'.join(sorted(names))})\b")
    answer = check(rules)
    _assert_refused(answer, *names)
    assert named.search(answer.text), answer.text

    graphs = [
        support.build(*support.covered("SREQ-1")),
        support.build(*support.covered("SREQ-1", TestResult.FAILED)),
        support.build([]),
    ]
    for built in graphs:
        for judged in (satisfaction.evaluate, support.gate):
            with pytest.raises(satisfaction.RulesError) as refused:
                judged(built, rules=rules)
            assert re.search(rf"\b{LINE}\b", str(refused.value))
            assert named.search(str(refused.value))


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(
            'above(X, Y) :- link(X, "Refines", Y, _).  above(X, Z) :- above(X, Y), above(Y, Z).'
            '  blocks(scope, "never") :- above("no", _).',
            id="name-that-uses-itself",
        ),
        pytest.param(
            "one(X) :- two(X).  two(X) :- three(X).  three(X) :- one(X).  three(X) :- node(X, _)."
            '  blocks(scope, "never") :- one("no").',
            id="circle-over-three-rules",
        ),
        pytest.param(
            "one(X) :- two(X).  two(X) :- one(X).  two(X) :- node(X, _), not three(X)."
            '  three(X) :- node(X, "Waiver").  four(X) :- node(X, _), not one(X).'
            '  blocks(scope, "never") :- four("no").',
            id="not-before-and-after-the-circle",
        ),
        pytest.param(
            "odd(X) :- node(X, _), not odd(X, X).  odd(X, Y) :- link(X, _, Y, _)."
            '  blocks(scope, "never") :- odd("no").',
            id="other-number-of-arguments",
        ),
    ],
)
def test_a_circle_without_a_negation_is_accepted(check, text: str) -> None:
    """Rules that depend on themselves without a negation are accepted.

    Line 41 of the rules holds a name that uses itself, a circle over three rules, a circle
    with ``not`` only before it and after it, or two names that differ only in the number of
    their arguments. :cmd:`proof check` accepts these rules, ends with status 0 and gives the
    one note of the rules.

    :verifies: SEG-SREQ-515
    :test-id: SEG-TS-731
    """
    answer = check(_with_line(text))

    assert answer.status == 0, answer.text
    assert findings_of(answer) == [f"  info: {JUDGED} (the scope)"]


# ── The rules of affirmatrix as a start ──────────────────────────────────────


def test_a_copy_of_the_rules_of_affirmatrix_is_accepted_and_judges_as_they_do(check) -> None:
    """A copy of the rules of affirmatrix passes the check and gives the same report.

    A project starts with a copy of the file ``verdict.lp``. The report of
    :cmd:`proof check` with this copy equals the report that the rules of affirmatrix give
    for the same evidence: three skipped outcomes as information, and nothing that blocks.
    Rules of the project give another report on the same case.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-707
    """
    copied = check(rules_of_affirmatrix())

    assert copied.status == 0, copied.text
    shown = findings_of(copied)
    assert len(shown) == 3
    assert all(line.startswith("  info: outcome was skipped (") for line in shown)
    assert findings_of(check(LENIENT)) == [f"  info: {JUDGED} (the scope)"]
