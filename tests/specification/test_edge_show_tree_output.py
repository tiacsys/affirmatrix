"""Verification suite for the look of the tree in ``edge show``: titles, colours, encoding.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

The titles come from the documentation build of the water-heater example. The colours and
the encodings are tested with a process of its own for each command.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import case

from . import extraction_support as base
from . import heater_support as heater
from . import terminal_support as terminal
from . import tree_support as support
from .tree_support import NEEDS, SHOW, TREE, run

FIRST_NEED = ("--below", "WH-NEED-1")
TITLED = [
    "WH-NEED-1 The water does not boil over",
    "├── WH-REQ-1 The heater is off above the limit (pending)",
    "│   ├── IMPL-heater_is_on heater_is_on Implements (pending)",
    "│   └── TC_OFF_ABOVE_LIMIT The heater is off at 91 °C Verifies (pending)",
    "└── WH-REQ-2 The heater is off without a valid temperature (pending)",
    "    ├── IMPL-temperature_is_valid temperature_is_valid Implements (pending)",
    "    └── TC_OFF_WITHOUT_TEMPERATURE The heater is off when the sensor is broken "
    "Verifies (pending)",
    "6 links, 6 need an affirmation",
]


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    return heater.open_case(tmp_path / "workspace", monkeypatch, capsys)


def _set_title(workspace: Path, item: str, title: str | None) -> None:
    path = workspace / "generated" / "needs.json"
    build = json.loads(path.read_text(encoding="utf-8"))
    for version in build["versions"].values():
        version["needs"][item]["title"] = title
    path.write_text(json.dumps(build), encoding="utf-8")


@base.requires_git
def test_the_tree_has_the_titles_of_the_documentation_build(workspace, capsys) -> None:
    """Each line of the tree has the title of its item behind the identifier.

    The case reads a documentation build. The tree of one need of the water heater has the
    titles of the need, of its requirements, of the code and of the tests. If the build has an
    empty title for one item and none for another, their lines have only the identifiers.

    :verifies: SEG-SREQ-577
    :verifies: SEG-SREQ-571
    :test-id: SEG-TS-820
    """
    assert run(capsys, *TREE, *FIRST_NEED) == (0, "\n".join(TITLED) + "\n", "")

    _set_title(workspace, "WH-REQ-2", "")
    _set_title(workspace, "TC_OFF_ABOVE_LIMIT", None)
    _, text, _ = run(capsys, *TREE, *FIRST_NEED)
    assert "└── WH-REQ-2 (pending)" in text.splitlines()
    assert "│   └── TC_OFF_ABOVE_LIMIT Verifies (pending)" in text.splitlines()


@base.requires_git
def test_without_a_documentation_build_there_are_no_titles(workspace, tmp_path, capsys) -> None:
    """The tree has no titles and gives no message if the command reads no documentation build.

    The documentation build is gone, and the option ``--current`` gives the links of the case
    from another source. The tree has the identifiers without titles. There is no message, and
    the exit status is 0.

    :verifies: SEG-SREQ-577
    :test-id: SEG-TS-821
    """
    world = support.build(tmp_path / "other", [("Refines", "WH-REQ-1", "WH-NEED-1")])
    (workspace / "generated").rename(tmp_path / "elsewhere")

    answer = run(capsys, *TREE, "--current", str(world.store), "--from", "WH-REQ-1")

    assert answer[0] == 0 and answer[2] == ""
    assert answer[1].splitlines() == [
        "WH-NEED-1",
        "└── WH-REQ-1 (pending)",
        "1 link, 1 needs an affirmation",
    ]


@base.requires_git
def test_the_titles_of_an_old_build_need_the_accepted_build(workspace, capsys) -> None:
    """The tree refuses a build that is not current, as the list does, until a person accepts it.

    The project gets a new commit after the documentation build. :cmd:`edge show` with
    ``--tree`` gives the message and the exit status 2 of the list. With the option that
    accepts the build, the tree has the titles of this build.

    :verifies: SEG-SREQ-577
    :verifies: SEG-SREQ-426
    :test-id: SEG-TS-822
    """
    heater.git(workspace / "water-heater", "commit", "-q", "--allow-empty", "-m", "one more")

    refused = run(capsys, *TREE, *FIRST_NEED)
    assert refused == run(capsys, *SHOW, *FIRST_NEED)
    assert refused[0] == 2 and "--accept-build docs-build" in refused[1] + refused[2]

    accepted = run(capsys, *TREE, *FIRST_NEED, "--accept-build", "docs-build")
    assert accepted == (0, "\n".join(TITLED) + "\n", "")


@base.requires_git
def test_a_title_cannot_disturb_the_tree(workspace, capsys) -> None:
    """The control signs and the line ends of a title are shown in escaped form.

    The title of a requirement holds colour codes, several kinds of line ends, a sign that turns
    the direction of the text, and words that look like a line of the tree. The tree has as
    many lines as before. The title stands on its line, and each of these signs is there as a
    backslash and its number or its letter.

    :verifies: SEG-SREQ-578
    :test-id: SEG-TS-823
    """
    signs = ["\x1b", "\n", "\r", "\t", "\x07", "\x85", "\u2028", "\u2029", "\u202e", "\u2066"]
    fake = "└── WH-REQ-9 (active)"
    _set_title(workspace, "WH-REQ-1", "Off" + "".join(f"<{sign}>{fake}" for sign in signs))

    status, text, err = run(capsys, *TREE, *FIRST_NEED)

    assert (status, err) == (0, "")
    lines = text.split("\n")
    assert len(lines) == len(TITLED) + 1
    title = "Off" + "".join(rf"<{_escaped(sign)}>{re.escape(fake)}" for sign in signs)
    assert re.fullmatch(rf"├── WH-REQ-1 {title} \(pending\)", lines[1]), lines[1]


@base.requires_git
@pytest.mark.parametrize("encoding", ["utf-8", "ascii"])
def test_an_identifier_cannot_disturb_the_tree(encoding: str, tmp_path: Path, capsys) -> None:
    """The signs of an identifier that disturb the tree are shown in escaped form.

    The identifiers of two items hold a colour code, two kinds of line ends, a sign that turns
    the direction of the text, and a Greek letter. Their link was affirmed, and then both items
    changed. In each place of the tree, also behind the word "changed", each of these signs is
    a backslash and its number or its letter. The Greek letter is escaped only if the encoding
    of the output does not have it.

    :verifies: SEG-SREQ-578
    :verifies: SEG-SREQ-572
    :test-id: SEG-TS-833
    """
    signs = "<\x1b[31m><\n><\u2028><\u202e><Ω>"
    low, high = f"LOW{signs}", f"HIGH{signs}"
    store, case_root = tmp_path / "store", tmp_path / "case"
    base.write(store / "content", "one.txt", "one\n")
    base.write(
        store,
        "nodes/all.toml",
        'kind = "Requirement"\n[nodes]\n'
        + "".join(f'{json.dumps(one)} = {{ contentHash = "one.txt" }}\n' for one in (low, high)),
    )
    base.write(store, "edges/all.toml", f"[edges]\nRefines = [{json.dumps([low, high])}]\n")
    case.AffirmationStore(root=case_root).initialize()
    case_configuration.write(case_root, repositories={})
    world = terminal.World(store, case_root)
    act = ["--role", "Reviewer", "--reason", "Read.", "--revision", support.GIVEN]
    assert run(capsys, "edge", "affirm", *world.place, "--kind", "Refines", *act)[0] == 0
    base.write(store / "content", "one.txt", "two\n")

    argv = (tmp_path / "home", *TREE, *world.place)
    shown = terminal.command(*argv, terminal=False, encoding=encoding)

    greek = "Ω" if encoding == "utf-8" else _escaped("Ω")
    escaped = rf"<{_escaped(chr(27))}\[31m>" + "".join(f"<{_escaped(s)}>" for s in "\n\u2028\u202e")
    escaped += f"<{greek}>"
    sign = "└── " if encoding == "utf-8" else PLAIN_END
    assert (shown.status, shown.err) == (0, "")
    first, second, last, end = shown.out.split("\n")
    assert re.fullmatch(f"HIGH{escaped}", first)
    changed = rf"changed: LOW{escaped}, HIGH{escaped}"
    assert re.fullmatch(rf"{sign}LOW{escaped} \(directlyOutdated, {changed}\)", second), second
    assert (last, end) == ("1 link, 1 needs an affirmation", "")


def _escaped(sign: str) -> str:
    """A pattern for the escaped form of a sign: a backslash and its number, or a letter."""
    letters = {"\n": "|n", "\t": "|t", "\r": "|r", "\x07": "|a"}
    return rf"\\(?:[xuU]0*{ord(sign):x}{letters.get(sign, '')})"


PLAIN_MIDDLE, PLAIN_END, PLAIN_DOWN = "|-- ", "`-- ", "|   "


def _in_plain_signs(line: str) -> str:
    for sign, plain in zip(support.UNICODE, (PLAIN_MIDDLE, PLAIN_END, PLAIN_DOWN), strict=True):
        line = line.replace(sign, plain)
    return line


@base.requires_git
@pytest.mark.parametrize("encoding", ["ascii", "latin-1", "cp437"])
def test_the_tree_fits_the_encoding_of_the_output(encoding: str, workspace, tmp_path) -> None:
    """The tree has only signs that the encoding of the output can show.

    A title holds a degree sign, and another one holds a Greek letter and a sign outside the
    first plane of Unicode. The output has the encoding ASCII, Latin-1 or code page 437. If the
    encoding does not have the signs of the tree, the tree consists of ASCII characters. Each
    sign of a title that the encoding does not have is shown in escaped form, and each other
    sign stays.

    :verifies: SEG-SREQ-581
    :verifies: SEG-SREQ-578
    :test-id: SEG-TS-824
    """
    title = "Below Ω \U0001f525"
    _set_title(workspace, "WH-REQ-1", title)

    argv = (*TREE, *FIRST_NEED, "--case", str(workspace / "case"))
    shown = terminal.command(tmp_path / "home", *argv, terminal=False, encoding=encoding)

    def fits(sign: str) -> bool:
        return sign.encode(encoding, errors="ignore") != b""

    lines = [
        line.replace("The heater is off above the limit", "Below Ω \U0001f525") for line in TITLED
    ]
    if not all(fits(sign) for sign in "├─└│"):
        lines = [_in_plain_signs(line) for line in lines]
    patterns = [
        "".join(re.escape(sign) if fits(sign) else _escaped(sign) for sign in line)
        for line in lines
    ]
    assert (shown.status, shown.err) == (0, "")
    assert len(shown.out.splitlines()) == len(patterns)
    for pattern, line in zip(patterns, shown.out.splitlines(), strict=True):
        assert re.fullmatch(pattern, line), (pattern, line)


# --- colours ------------------------------------------------------------------------------


COLOURED = [
    ("Refines", "BOTH", "TOP"),
    ("Refines", "LOWER", "BOTH"),
    ("Implements", "WAY", "TOP"),
    ("Refines", "WAY-2", "WAY"),
    ("Refines", "HOLE", "ABSENT"),
    ("Refines", "BESIDE", "TOP"),
]
FRESH = [("Refines", "NEW", "WAY-2"), ("Refines", "NEW", "HOLE"), ("Refines", "NEW", "BOTH")]


@pytest.fixture(scope="module")
def coloured(tmp_path_factory) -> terminal.World:
    """Changed ends, links on the way and a broken link on the way. No test changes it."""
    return support.build(
        tmp_path_factory.mktemp("tree"),
        [*COLOURED, *FRESH],
        affirmed=COLOURED,
        changed=["TOP", "BOTH", "HOLE"],
        missing=["ABSENT"],
    )


def _pieces(text: str) -> list[tuple[str, str]]:
    """The coloured pieces, without the signs of the tree before them."""
    return [(piece.lstrip("├└│─ "), colour) for piece, colour in terminal.pieces(text)]


def test_the_tree_marks_the_changed_ends(coloured, tmp_path) -> None:
    """The tree shows the identifier of each changed end in the colour for a change.

    Items at one end or at both ends of links have changed. In a terminal, each identifier of a
    changed end is yellow, at the start of the line and behind the word "changed". All other
    text is normal, also the root lines, the links that nobody affirmed, and the links that are
    transitively suspect or broken.

    :verifies: SEG-SREQ-564
    :verifies: SEG-SREQ-572
    :test-id: SEG-TS-825
    """
    shown = terminal.command(tmp_path / "home", *TREE, *coloured.place)

    assert "└── WAY Implements (doublyOutdated, changed: TOP)" in terminal.plain(shown.out)
    assert _pieces(shown.out) == [
        ("TOP", "yellow"),  # BESIDE to TOP
        ("BOTH", "yellow"),  # BOTH to TOP, at the start of the line
        ("BOTH", "yellow"),
        ("TOP", "yellow"),
        ("BOTH", "yellow"),  # LOWER to BOTH
        ("TOP", "yellow"),  # WAY to TOP
    ]


def test_the_tree_dims_the_links_on_the_way(coloured, tmp_path) -> None:
    """The tree dims a link on the way, but not a broken one.

    With ``--needs-affirmation``, the tree has a link on the way that is transitively suspect,
    and a broken link on the way. In a terminal, only the line of the first is dim. The changed
    ends of the other links are yellow. In the whole tree no line is dim.

    :verifies: SEG-SREQ-564
    :verifies: SEG-SREQ-576
    :test-id: SEG-TS-826
    """
    home = tmp_path / "home"

    shown = terminal.command(home, *TREE, NEEDS, *coloured.place)
    whole = terminal.command(home, *TREE, *coloured.place)

    assert "└── HOLE (broken)" in terminal.plain(shown.out).splitlines()
    dim = [piece for piece, colour in _pieces(shown.out) if colour == "dim"]
    assert dim == ["WAY-2 (transitivelySuspect)"]
    assert {colour for _, colour in _pieces(shown.out)} == {"dim", "yellow"}
    assert {colour for _, colour in _pieces(whole.out)} == {"yellow"}


@pytest.mark.parametrize("options", [(), (NEEDS,)], ids=["all", "needs affirmation"])
def test_the_text_of_the_tree_is_the_same_with_colours(options, coloured, tmp_path) -> None:
    """The tree has the same text with and without colours, and lines of any length.

    The tree is printed in a narrow terminal, in a terminal with ``NO_COLOR``, and to a pipe.
    Without the colour codes, the three texts are equal byte for byte. Only the first has
    colours, and no line is cut.

    :verifies: SEG-SREQ-566
    :verifies: SEG-SREQ-565
    :test-id: SEG-TS-827
    """
    argv = (tmp_path / "home", *TREE, *options, *coloured.place)

    shown = terminal.command(*argv)
    without = terminal.command(*argv, terminal=False)

    assert without.status == 0
    assert "\x1b" in shown.out and "\x1b" not in without.out
    assert terminal.plain(shown.out) == without.out
    assert terminal.command(*argv, NO_COLOR="1") == without
    assert max(len(line) for line in without.out.splitlines()) > 40


# --- a deep tree -----------------------------------------------------------------------------


def test_a_tree_of_five_thousand_levels_is_printed(tmp_path) -> None:
    """The tree prints 5,000 links that stand one below the other.

    A chain has 5,000 new links. :cmd:`edge show` with ``--tree`` prints it to a pipe. Each
    line is read as it comes, and it has the item of its level behind the right space. The
    last line counts 5,000 links.

    :verifies: SEG-SREQ-582
    :test-id: SEG-TS-828
    """
    levels = 5000
    store, case_root = tmp_path / "store", tmp_path / "case"
    names = [f"N{number:04d}" for number in range(levels + 1)]
    nodes = [f'"{name}" = {{ contentHash = "one.txt" }}' for name in names]
    base.write(store / "content", "one.txt", "one text for all\n")
    base.write(store, "nodes/all.toml", 'kind = "Requirement"\n[nodes]\n' + "\n".join(nodes) + "\n")
    pairs = [f'["{low}", "{high}"]' for high, low in zip(names, names[1:], strict=False)]
    base.write(store, "edges/all.toml", f"[edges]\nRefines = [{', '.join(pairs)}]\n")
    case.AffirmationStore(root=case_root).initialize()

    program = "import sys; from affirmatrix.cli import main; sys.exit(main())"
    place = ["--case", str(case_root), "--current", str(store)]
    process = subprocess.Popen(
        [sys.executable, "-c", program, *TREE, *place],
        env={**os.environ, "HOME": str(tmp_path), "PYTHONUTF8": "1"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
    )
    assert process.stdout is not None
    wrong = None
    number = 0
    with process.stdout as lines:
        for number, line in enumerate(lines):
            if number == 0:
                right = "N0000\n"
            elif number <= levels:
                right = f"{'    ' * (number - 1)}└── N{number:04d} (pending)\n"
            else:
                right = f"{levels} links, {levels} need an affirmation\n"
            if line != right and wrong is None:
                wrong = (number, line.strip()[:200])
    assert wrong is None
    assert (process.wait(timeout=terminal.LIMIT), number) == (0, levels + 1)
