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
from collections.abc import Callable
from pathlib import Path

import pytest

from affirmatrix import satisfaction
from affirmatrix.records import TestResult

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

no_rules_yet = pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="a case cannot name rules of its own"
)
no_check_yet = pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="nothing checks the rules before they run"
)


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
% A comment, and a comment
%* on two
   lines *%
satisfied(Item) :- node(Item, "Requirement"), not gap(Item).
gap(Item) :- node(Item, "Requirement"), not linked(Item).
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
note(scope, "every form of a rule") :- whole(scope), zero(0), not circle.
"""


@no_rules_yet
def test_rules_with_everything_that_the_language_holds_are_accepted(check) -> None:
    """Rules that use every form of the language are accepted and give their answer.

    The rules of a case hold comments on one and on two lines, facts, rules that use
    themselves, ``not``, the sign ``_``, texts, whole numbers, the constant ``scope``, all
    six comparisons, every input and a link as the item of a finding. The report of
    :cmd:`proof check` holds exactly the one note that these rules give for the case.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-698
    """
    answer = check(EVERYTHING)

    assert answer.status == 0, answer.text
    assert findings_of(answer) == ["  info: every form of a rule (the scope)"]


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
]


@no_rules_yet
@pytest.mark.parametrize(
    ("text", "constructs"), [pytest.param(one[1], one[2:], id=one[0]) for one in REFUSED]
)
def test_a_construct_outside_the_language_is_refused(
    check, text: str, constructs: tuple[str, ...]
) -> None:
    """Rules with one construct outside the language are refused, with its file and line.

    A case has rules that are accepted. The test puts one more line into the file, as line
    41. The line holds one construct that the language does not have, for example a
    calculation, an interval, a choice, an aggregate, a reason that is a variable, a
    variable without a value, or a statement such as ``#show``. :cmd:`proof check` gives
    no verdict and ends with status 2. The message holds the name of the file, the number
    41 and the construct.

    :verifies: SEG-SREQ-511
    :test-id: SEG-TS-699
    """
    _assert_refused(check(_with_line(text)), *constructs)


@no_rules_yet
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


@no_check_yet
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


@no_rules_yet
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


@no_rules_yet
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


@no_rules_yet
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


@no_rules_yet
@pytest.mark.parametrize(
    ("text", "name"),
    [
        ('alone(X) :- node(X, _), not lnik(X, "Refines", _, _).', "lnik"),
        ("alone(X) :- node(X, _), lnik(X, _, _, _).", "lnik"),
        ("alone(X) :- node(X).", "node"),
        ("alone(X) :- node(X, _), not link(X, _, _).", "link"),
        ('one("A"). alone(X) :- node(X, _), not one(X, X).', "one"),
        ("alone :- node(_, _), not finished.", "finished"),
        ("x :- node(_, _), not satisfied.", "satisfied"),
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


# ── One answer ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        pytest.param('stop :- result(_, "failed"), not stop.', id="no-answer"),
        pytest.param(
            'left :- result(_, "failed"), not right.  right :- result(_, "failed"), not left.',
            id="two-answers",
        ),
    ],
)
def test_rules_without_exactly_one_answer_give_no_verdict(text: str) -> None:
    """The evaluator gives no verdict on a graph for which the rules have no or two answers.

    The rules have one answer for a graph whose outcome passed, and the evaluator gives a
    verdict on it. For a graph whose outcome failed, the same rules have no answer, or they
    have two. The evaluator and the package gate refuse to judge this graph.

    :verifies: SEG-SREQ-515
    :test-id: SEG-TS-706
    """
    rules = _with_line(text)
    good = support.build(*support.covered("SREQ-1"))
    bad = support.build(*support.covered("SREQ-1", TestResult.FAILED))

    assert satisfaction.evaluate(good, rules=rules).satisfaction == {"SREQ-1": True}
    for judged in (satisfaction.evaluate, support.gate):
        with pytest.raises(satisfaction.RulesError):
            judged(bad, rules=rules)


# ── The rules of affirmatrix as a start ──────────────────────────────────────


@no_rules_yet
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
