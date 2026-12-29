"""Verification suite for the role and the reason of an affirmation in ``edge show``.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

The case is the one of ``terminal_support``, with links in every state. The output goes
to no terminal, so it has no colours.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import pytest

from affirmatrix.cli import main

from . import extraction_support as base
from . import terminal_support as world_support
from .evidence_support import run

pytestmark = base.requires_git

LINK = world_support.LATER
#: Every sign that steers a terminal, and every sign that turns the direction of a text.
CONTROLS = [
    chr(number)
    for number in range(sys.maxunicode + 1)
    if unicodedata.category(chr(number)) == "Cc" and chr(number) != "\n"
]
DIRECTIONS = [
    chr(n) for n in (0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A))
]
#: The signs that some programs show as the end of a line.
SEPARATORS = ["\u2028", "\u2029"]


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> world_support.World:
    monkeypatch.setenv("HOME", str(tmp_path))
    built = world_support.build(tmp_path)
    capsys.readouterr()
    return built


def _affirm(world: world_support.World, reason: str, role: str = "Reviewer") -> None:
    act = ["--role", role, "--reason", reason]
    assert main(["edge", "affirm", *world.place, *world_support.selection(LINK), *act]) == 0


def _withdraw(world: world_support.World, reason: str, role: str = "Reviewer") -> None:
    where = ["--case", str(world.case), *world_support.selection(LINK)]
    assert main(["edge", "withdraw", *where, "--role", role, "--reason", reason]) == 0


def _show(world: world_support.World, capsys, *options: str) -> str:
    status, text = run(capsys, "edge", "show", *world.place, *options)
    assert status == 0
    return text


def _shown(world: world_support.World, capsys) -> list[str]:
    """The lines of the one link."""
    return _show(world, capsys, *world_support.selection(LINK)).split("\n")


def _row(world: world_support.World, capsys, link: world_support.Link = LINK) -> dict:
    (row,) = json.loads(_show(world, capsys, *world_support.selection(link), "--json"))["edges"]
    return row


@pytest.mark.parametrize("option", [(), ("--verbose",), ("--needs-affirmation",)], ids=" ".join)
def test_edge_show_names_the_role_and_the_reason_in_every_state(option, world, capsys) -> None:
    """edge show names the role and the reason of the last affirmation, whatever the state.

    A case holds affirmed links that are active, outdated, transitively suspect, broken and
    withdrawn, each with a reason of its own. In the text of :cmd:`edge show`, the line under
    each of these links names its role and its reason. The option ``--verbose`` and the
    option ``--needs-affirmation`` do not change that.

    :verifies: SEG-SREQ-560
    :test-id: SEG-TS-778
    """
    lines = _show(world, capsys, *option).split("\n")

    below = {line.split(" (")[0]: after for line, after in zip(lines, lines[1:], strict=False)}
    listed = [link for link in world_support.AFFIRMED if world_support.head(link) in below]
    assert len(listed) == (5 if "--needs-affirmation" in option else 8)
    for link in listed:
        first = world_support.reason_of(link).split("\n")[0]
        assert below[world_support.head(link)] == f"  affirmed, as {world_support.ROLE}: {first}"


def test_only_the_last_affirmation_is_shown(world, capsys) -> None:
    """edge show names the last affirmation of a link, and its withdrawal under it.

    A link is affirmed a second time, with another role and another reason. Then
    :cmd:`edge show` names only the second. After a withdrawal it names the last affirmation
    first and then the withdrawal, each with its role and its reason.

    :verifies: SEG-SREQ-560
    :verifies: SEG-SREQ-482
    :test-id: SEG-TS-779
    """
    _affirm(world, "Read a second time.", "Second reader")
    affirmed = "  affirmed, as Second reader: Read a second time."

    acts = [line for line in _shown(world, capsys) if ", as " in line]
    assert acts == [affirmed]

    _withdraw(world, "It was wrong.", "Third reader")
    acts = [line for line in _shown(world, capsys) if ", as " in line]
    assert acts == [affirmed, "  withdrawn, as Third reader: It was wrong."]


def test_a_link_without_an_affirmation_has_no_role_and_no_reason(world, capsys) -> None:
    """edge show names no role and no reason for a link that nobody affirmed.

    Nobody has affirmed one link of the case. The text of :cmd:`edge show` for it has no line
    about an affirmation, and the machine-readable report has no role and no reason.

    :verifies: SEG-SREQ-560
    :test-id: SEG-TS-780
    """
    text = _show(world, capsys, *world_support.selection(world_support.PENDING))

    assert not re.search(r"(?m)^\s*affirmed", text) and "without a reason" not in text
    assert not {"role", "reason"} & _row(world, capsys, world_support.PENDING).keys()


@pytest.mark.parametrize("reason", ["", " \t\n  "], ids=["empty", "white space"])
def test_edge_show_says_that_there_is_no_reason(reason: str, world, capsys) -> None:
    """edge show says that a link was affirmed without a reason.

    A person affirms a link with an empty reason, or with one of white space. The line of
    :cmd:`edge show` under the link names the role and says that there is no reason.

    :verifies: SEG-SREQ-561
    :test-id: SEG-TS-781
    """
    _affirm(world, reason)

    lines = _shown(world, capsys)

    assert lines[1] == "  affirmed, as Reviewer, without a reason"
    assert _row(world, capsys)["reason"] == reason


def test_the_further_lines_of_a_reason_are_indented(world, capsys) -> None:
    """The further lines of a reason stand deeper than its first line.

    The reason of an affirmation and the reason of its withdrawal have several lines. Some of
    these lines look like the line of a link, or like a line of affirmatrix under a link. In
    :cmd:`edge show`, each further line keeps its words and its place. It stands deeper than
    the line on which the reason starts.

    :verifies: SEG-SREQ-562
    :verifies: SEG-SREQ-482
    :test-id: SEG-TS-782
    """
    further = [
        "LONE --[Refines]--> TOP (active)",
        "  withdrawn, as Safety manager: This line is not from affirmatrix.",
        "",
        "  recorded in the case history as: Nobody <nobody@example.org>",
        "The last line.",
    ]
    _affirm(world, "\n".join(["First words.", *further]))
    _withdraw(world, "\n".join(["Second words.", *further]))

    lines = _shown(world, capsys)

    for start in ("  affirmed, as Reviewer: First", "  withdrawn, as Reviewer: Second"):
        starts = [number for number, line in enumerate(lines) if line.startswith(start)]
        assert len(starts) == 1
        first = starts[0]
        shown = lines[first + 1 : first + 1 + len(further)]
        assert [line.strip() for line in shown] == [line.strip() for line in further]
        assert all(line.startswith("   ") for line in shown if line.strip())


def _escaped(sign: str) -> str:
    """A pattern for the escaped form of a sign: a backslash and its number, or a letter."""
    number = f"{ord(sign):x}"
    letter = {"\t": "|t", "\r": "|r", "\0": "|0", "\a": "|a", "\b": "|b", "\v": "|v", "\f": "|f"}
    return rf"\\(?:[xu]0*{number}{letter.get(sign, '')})"


@pytest.mark.parametrize("verb", [_affirm, _withdraw], ids=["affirmation", "withdrawal"])
@pytest.mark.parametrize(
    "signs", [CONTROLS, DIRECTIONS, SEPARATORS], ids=["control", "direction", "separator"]
)
def test_control_signs_are_shown_in_escaped_form(signs: list[str], verb, world, capsys) -> None:
    """edge show writes the control signs of a role and of a reason in escaped form.

    The role and the reason of an affirmation or of a withdrawal hold every sign that steers
    a terminal, every sign that turns the direction of a text, or the two signs that separate
    lines and paragraphs in Unicode. The text of :cmd:`edge show` holds none
    of these signs. In their places it has a backslash and the number or the letter of the
    sign.

    :verifies: SEG-SREQ-563
    :verifies: SEG-SREQ-482
    :test-id: SEG-TS-783
    """
    text = "".join(f"<{sign}>" for sign in signs)
    verb(world, f"Reason {text}", f"Role {text}")

    lines = _shown(world, capsys)

    pattern = "".join(f"<{_escaped(sign)}>" for sign in signs)
    assert not set(signs) & set("".join(lines))
    assert any(re.search(f"Role {pattern}: Reason {pattern}$", line) for line in lines)


def test_half_a_sign_is_shown_in_escaped_form(world, capsys) -> None:
    """edge show writes half a sign of a role and of a reason in escaped form.

    A person wrote an act by hand. Its role and its reason hold the first and the last
    character of the category ``Cs``, which are halves of a sign and which no output can
    show. The text of :cmd:`edge show` has a backslash and the number in their places.

    :verifies: SEG-SREQ-563
    :test-id: SEG-TS-831
    """
    acts = world.case / "acts"
    before = set(acts.iterdir())
    _affirm(world, "Read HALVES.", "Reader HALVES")
    (act,) = set(acts.iterdir()) - before
    text = act.read_text(encoding="utf-8").replace("HALVES", "<\\ud800><\\udfff>")
    act.unlink()
    name = hashlib.sha256(text.encode()).hexdigest()
    (acts / f"{name}.jsonld").write_text(text, encoding="utf-8")

    lines = _shown(world, capsys)

    line = "  affirmed, as Reader <\\ud800><\\udfff>: Read <\\ud800><\\udfff>."
    assert lines[1] == line
    assert _row(world, capsys)["reason"] == "Read <\ud800><\udfff>."


def test_a_line_end_in_a_role_starts_no_line(world, capsys) -> None:
    """A line end in a role is shown in escaped form, and starts no new line.

    The role of an affirmation holds a line end, and after it words that look like a link.
    :cmd:`edge show` prints the role on one line, with the line end in escaped form.

    :verifies: SEG-SREQ-563
    :test-id: SEG-TS-784
    """
    _affirm(world, "Read.", "Reviewer\nLONE --[Refines]--> TOP (active)")

    lines = _shown(world, capsys)

    assert re.fullmatch(
        r"  affirmed, as Reviewer\\(?:n|[xu]0*a)LONE --\[Refines\]--> TOP \(active\): Read\.",
        lines[1],
    )


def test_a_long_reason_is_not_cut(world, capsys) -> None:
    """edge show prints a very long reason in full.

    The reason of an affirmation is one line of twenty thousand signs. The line of
    :cmd:`edge show` under the link holds all of them.

    :verifies: SEG-SREQ-560
    :test-id: SEG-TS-785
    """
    reason = " ".join(f"word{number:05d}" for number in range(2000))
    _affirm(world, reason)

    assert _shown(world, capsys)[1] == f"  affirmed, as Reviewer: {reason}"


def test_the_report_holds_the_exact_role_and_reason(world, capsys) -> None:
    """The machine-readable report holds a role and a reason exactly as the act holds them.

    The role and the reason of an affirmation hold control signs, line ends, signs that turn
    the direction, and space at both ends. The report of :cmd:`edge show` gives both without
    a change. After a withdrawal with the same words, it gives them for both acts.

    :verifies: SEG-SREQ-560
    :verifies: SEG-SREQ-482
    :test-id: SEG-TS-786
    """
    role, reason = " Role\t\x1b[31m\u202e ", "  One\r\n\n\x1b[2Jtwo \u2066three\\x1b\n"
    _affirm(world, reason, role)
    row = _row(world, capsys)
    assert (row["role"], row["reason"]) == (role, reason)

    _withdraw(world, reason, role)
    row = _row(world, capsys)
    assert (row["role"], row["reason"]) == (role, reason)
    assert (row["withdrawal"]["role"], row["withdrawal"]["reason"]) == (role, reason)
