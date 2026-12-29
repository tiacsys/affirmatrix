"""Verification suite for the colours of the output.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

Each command runs as a process of its own, in a real pseudo terminal or with a pipe. The
case is the one of ``terminal_support``, with links in every state.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from . import extraction_support as base
from . import terminal_support as terminal

pytestmark = base.requires_git

SHOW = ("edge", "show")
STATUS = ("graph", "status")
VERBOSE = ("--verbose",)
COMMANDS = [
    SHOW,
    (*SHOW, *VERBOSE),
    (*SHOW, "--needs-affirmation"),
    (*SHOW, *VERBOSE, "--needs-affirmation"),
    STATUS,
    (*STATUS, *VERBOSE),
]


@pytest.fixture(scope="module")
def world(tmp_path_factory) -> terminal.World:
    """One case for every test of this module. No test changes it."""
    return terminal.build(tmp_path_factory.mktemp("colours"))


@pytest.fixture
def home(tmp_path: Path) -> Path:
    return tmp_path / "home"


def _both(home: Path, world: terminal.World, command: tuple[str, ...]):
    """The answer to a command in a terminal, and the answer to it with a pipe."""
    argv = (*command, *world.place)
    return terminal.command(home, *argv), terminal.command(home, *argv, terminal=False)


@pytest.mark.parametrize(
    "options", [(), ("--needs-affirmation",)], ids=["all", "needs affirmation"]
)
def test_edge_show_marks_the_changed_ends(options, world, home) -> None:
    """edge show marks what changed since the last affirmation, and dims what did not.

    The links of a case are in every state. In a terminal, :cmd:`edge show` prints the
    identifier of each changed end, and each line with a different hash, in yellow. It dims
    each line with an equal hash. All other text is normal, also a link that is transitively
    suspect, broken, withdrawn or never affirmed, and a reason that looks like a comparison.

    :verifies: SEG-SREQ-564
    :test-id: SEG-TS-787
    """
    shown, without = _both(home, world, (*SHOW, *options))

    marks = terminal.expected(without.out)
    assert {("R-1", "yellow"), ("R-2", "yellow"), ("pkg.fn", "yellow")} <= set(marks)
    assert terminal.pieces(shown.out) == marks


def test_edge_show_colours_the_lines_of_a_difference(world, home) -> None:
    """edge show prints the removed lines of a difference in red, and the added lines in green.

    Two texts and the code of a function have changed. One removed line starts with two minus
    signs, and one added line with two plus signs. The verbose :cmd:`edge show` prints each
    removed line in red and each added line in green. The header and the unchanged lines are
    normal, and so is the text of a link that nobody affirmed.

    :verifies: SEG-SREQ-564
    :test-id: SEG-TS-788
    """
    shown, without = _both(home, world, (*SHOW, *VERBOSE))

    marks = terminal.expected(without.out)
    assert [line for line, colour in marks if colour == "red"].count(terminal.REMOVED[0]) == 1
    assert [line for line, colour in marks if colour == "green"].count(terminal.ADDED[0]) == 1
    assert terminal.pieces(shown.out) == marks


def test_a_hash_on_one_side_only_is_a_change(tmp_path: Path) -> None:
    """A hash that only the affirmation or only the end holds counts as a change.

    An item was a function at the last affirmation of its link, and now it is a test. The
    affirmation holds the two hashes of a function, and the item holds the two hashes of a
    test. In a terminal, :cmd:`edge show` and :cmd:`graph status` print the identifier of the
    item in yellow, and the verbose forms also the lines of these four hashes.

    :verifies: SEG-SREQ-564
    :test-id: SEG-TS-829
    """
    world = terminal.build(tmp_path)
    base.write(
        world.store,
        "nodes/implementations.toml",
        'kind = "TestSpecification"\n[nodes]\n'
        '"pkg.fn" = { specHash = "code/api.txt", implHash = "code/api.txt" }\n',
    )

    short, verbose, shown = (
        terminal.pieces(terminal.command(tmp_path / "home", *argv, *world.place).out)
        for argv in (STATUS, (*STATUS, *VERBOSE), (*SHOW, *terminal.selection(terminal.CODE)))
    )

    assert ("pkg.fn", "yellow") in short
    for pieces in (verbose, shown):
        at = pieces.index(("pkg.fn", "yellow"))
        # The other end has changed too, so its identifier is the next piece.
        lines = pieces[at + 2 : at + 6]
        assert all(line.startswith("from ") for line, _ in lines)
        words = [line.rpartition(" ")[2] for line, _ in lines]
        assert sorted(words) == ["(currentOnly)"] * 2 + ["(recordedOnly)"] * 2
        assert [colour for _, colour in lines] == ["yellow"] * 4


@pytest.mark.parametrize("options", [(), VERBOSE], ids=["short", "verbose"])
def test_graph_status_marks_the_changed_ends(options, world, home) -> None:
    """graph status marks the changed ends, and dims a link that is transitively suspect.

    The links of a case are in every state. In a terminal, :cmd:`graph status` prints the
    identifier of each changed end in yellow, and the line of the transitively suspect link
    dimmed. The verbose form prints a line with a different hash in yellow, and dims a line
    with an equal hash. All other text is normal, also a link that has vanished.

    :verifies: SEG-SREQ-564
    :test-id: SEG-TS-789
    """
    shown, without = _both(home, world, (*STATUS, *options))

    marks = terminal.expected(without.out, status=True)
    assert (f"{terminal.head(terminal.TRANSITIVE)} (transitivelySuspect)", "dim") in marks
    assert terminal.pieces(shown.out) == marks


@pytest.mark.parametrize("command", COMMANDS, ids=" ".join)
def test_the_text_is_the_same_with_colours(command, world, home) -> None:
    """The colours add no other sign to the output, and take none away.

    A command runs in a narrow terminal and again with a pipe. The output in the terminal has
    colours. Without the colour codes it is equal to the output of the pipe, byte for byte.
    The exit status and the error output are equal too.

    :verifies: SEG-SREQ-566
    :verifies: SEG-SREQ-565
    :test-id: SEG-TS-790
    """
    shown, without = _both(home, world, command)

    assert "\x1b" in shown.out and "\x1b" not in without.out
    assert terminal.plain(shown.out) == without.out
    assert (shown.status, shown.err) == (without.status, without.err)


@pytest.mark.parametrize("command", [(*SHOW, *VERBOSE), (*STATUS, *VERBOSE)], ids=" ".join)
@pytest.mark.parametrize(
    "variables",
    [{"NO_COLOR": "1"}, {"NO_COLOR": "0"}, {"TERM": "dumb"}],
    ids=["NO_COLOR is 1", "NO_COLOR is 0", "TERM is dumb"],
)
def test_a_person_can_turn_the_colours_off(variables, command, world, home) -> None:
    """The output has no colours with a value in NO_COLOR, or in a terminal without colours.

    A command runs in a terminal. The variable ``NO_COLOR`` has a value, also the value 0, or
    the variable ``TERM`` has the value ``dumb``. The output is equal to the output of a pipe.

    :verifies: SEG-SREQ-565
    :test-id: SEG-TS-791
    """
    argv = (*command, *world.place)

    shown = terminal.command(home, *argv, **variables)

    assert shown == terminal.command(home, *argv, terminal=False)
    assert "\x1b" not in shown.out


def test_an_empty_no_color_does_not_count(world, home) -> None:
    """The output has colours if the variable NO_COLOR is empty.

    :cmd:`graph status` runs in a terminal with an empty variable ``NO_COLOR``, and again
    without this variable. Both outputs are equal, and they have colours.

    :verifies: SEG-SREQ-564
    :test-id: SEG-TS-792
    """
    argv = (*STATUS, *world.place)

    empty = terminal.command(home, *argv, NO_COLOR="")

    assert empty == terminal.command(home, *argv)
    assert terminal.pieces(empty.out)


@pytest.mark.parametrize("command", [(*SHOW, *VERBOSE), (*STATUS, *VERBOSE)], ids=" ".join)
def test_the_machine_readable_report_has_no_colours(command, world, home) -> None:
    """The machine-readable report has no colours in a terminal.

    A command with the option ``--json`` runs in a terminal. Its output is the report that a
    pipe gets, and it is valid JSON.

    :verifies: SEG-SREQ-565
    :test-id: SEG-TS-793
    """
    shown, without = _both(home, world, (*command, "--json"))

    assert shown == without
    assert "\x1b" not in shown.out and json.loads(shown.out)["edges"]


@pytest.mark.parametrize("command", [SHOW, STATUS], ids=" ".join)
def test_a_closed_output_has_no_colours_and_stops_no_command(command, world, home) -> None:
    """A command with a closed standard output ends as it does with a pipe.

    The standard output of :cmd:`edge show` and of :cmd:`graph status` is closed, and the
    error output is a terminal. Each command ends with the exit status that it has with a
    pipe, and it prints nothing.

    :verifies: SEG-SREQ-565
    :test-id: SEG-TS-830
    """
    argv = (*command, *world.place)
    without = terminal.command(home, *argv, terminal=False)

    shown = terminal.command(home, *argv, errors=True, shell=">&-")

    assert shown == terminal.Answer(without.status, "", "")


def test_a_terminal_for_the_errors_gives_no_colours(world, home) -> None:
    """The output has no colours if only the error output is a terminal.

    The output of :cmd:`edge show` goes to a pipe, and the error output goes to a terminal.
    Neither has a colour code.

    :verifies: SEG-SREQ-565
    :test-id: SEG-TS-794
    """
    argv = (*SHOW, *VERBOSE, *world.place)

    shown = terminal.command(home, *argv, terminal=False, errors=True)

    assert shown.status == 0 and "R-1" in shown.out
    assert "\x1b" not in shown.out + shown.err


@pytest.mark.parametrize(
    ("argv", "status"),
    [
        pytest.param((*SHOW, "--from", "NOBODY"), 2, id="no match"),
        pytest.param((*SHOW, "--no-such-option"), 2, id="unknown option"),
        pytest.param((*SHOW, "--help"), 0, id="help"),
        pytest.param(("config", "show"), 0, id="config show"),
        pytest.param(("node", "show", "TOP"), 0, id="node show"),
    ],
)
def test_all_other_text_is_normal(argv, status: int, world, home) -> None:
    """Messages, help texts and the other commands have no colours.

    The output and the error output go to a terminal. A selection that matches nothing, an
    unknown option, the help of a command, :cmd:`config show` and :cmd:`node show` print text
    without a colour code.

    :verifies: SEG-SREQ-564
    :test-id: SEG-TS-795
    """
    place = world.place[:2] if argv[0] == "config" else world.place

    shown = terminal.command(home, *argv, *place, errors=True)

    assert shown.status == status, shown
    assert "\x1b" not in shown.out + shown.err
    assert shown.out + shown.err
