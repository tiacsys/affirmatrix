"""Verification suite for the personal settings file.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

Each command runs as a process of its own with the home directory of the test. The
settings file of the person who runs the tests is never read or written.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from . import extraction_support as base
from . import terminal_support as terminal
from .evidence_support import snapshot

pytestmark = base.requires_git

SHOW = ("edge", "show", "--verbose")
MEANINGS = tuple(terminal.DEFAULTS)
COLOURS = (*terminal.NAMED, "default", "#ff8800", "#0a0b0c", "#123456")


@pytest.fixture(scope="module")
def world(tmp_path_factory) -> terminal.World:
    """One case for every test of this module. No test changes it."""
    return terminal.build(tmp_path_factory.mktemp("settings"))


@pytest.fixture
def home(tmp_path: Path) -> Path:
    directory = tmp_path / "home"
    directory.mkdir()
    return directory


def _settings(colours: dict[str, str]) -> str:
    return "version: 1\ncolors:\n" + "".join(f'  {k}: "{v}"\n' for k, v in colours.items())


def _show(home: Path, world: terminal.World, **variables: str) -> terminal.Answer:
    return terminal.command(home, *SHOW, *world.place, **variables)


def _has_colours(answer: terminal.Answer, colours: dict[str, str]) -> None:
    """The output has these colours, and the default for each other meaning."""
    assert answer.status == 0
    marks = terminal.expected(terminal.plain(answer.out), colours)
    assert terminal.pieces(answer.out) == marks


@pytest.mark.parametrize(
    "colours",
    [COLOURS[n : n + 4] for n in range(0, len(COLOURS), 4)],
    ids=lambda colours: " ".join(colours),
)
def test_the_file_gives_the_colour_of_each_meaning(colours, world, home) -> None:
    """The settings file gives each meaning its colour.

    The file gives four colours to the four meanings: a named colour, a bright one, ``dim``,
    ``bold``, ``default`` or an exact colour. :cmd:`edge show` uses these colours in a
    terminal and prints no message. Without the colour codes, the text is the text of a pipe.

    :verifies: SEG-SREQ-567
    :verifies: SEG-SREQ-566
    :test-id: SEG-TS-796
    """
    # The last group can be shorter. Its other meanings keep their defaults.
    chosen = dict(zip(MEANINGS, colours, strict=False))
    terminal.write_settings(home, _settings(chosen))

    shown = _show(home, world)

    _has_colours(shown, chosen)
    assert shown.err == ""
    without = terminal.command(home, *SHOW, *world.place, terminal=False)
    assert terminal.plain(shown.out) == without.out


@pytest.mark.parametrize("meaning", MEANINGS)
def test_a_meaning_without_an_entry_keeps_its_default(meaning: str, world, home) -> None:
    """A meaning that the settings file does not name keeps its default colour.

    The file gives a colour to one meaning only. :cmd:`edge show` uses it for this meaning
    and the default colours for the other three.

    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-797
    """
    terminal.write_settings(home, _settings({meaning: "bright-magenta"}))

    shown = _show(home, world)

    _has_colours(shown, {meaning: "bright-magenta"})
    assert shown.err == ""


@pytest.mark.parametrize("text", [None, "version: 1\n"], ids=["no file", "version only"])
def test_the_defaults_need_no_file(text: str | None, world, home) -> None:
    """The default colours apply without a settings file, and there is no message.

    There is no settings file, or there is one with a version and no colours. :cmd:`edge show`
    uses the default colours. It prints no message and makes no file.

    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-798
    """
    if text is not None:
        terminal.write_settings(home, text)
    before = snapshot(home)

    shown = _show(home, world)

    _has_colours(shown, {})
    assert shown.err == ""
    assert snapshot(home) == before


@pytest.mark.parametrize(
    ("value", "colour"),
    [
        ("{home}/own", "cyan"),
        ("{home}/nothing", "yellow"),
        (None, "blue"),
        ("", "blue"),
        ("own", "blue"),
        ("./own", "blue"),
    ],
    ids=["absolute", "absolute without a file", "not set", "empty", "relative", "with a dot"],
)
def test_the_place_of_the_file(value: str | None, colour: str, world, home) -> None:
    """The settings file is in the directory that XDG_CONFIG_HOME names, or in ~/.config.

    Two settings files give two colours: one in ``~/.config``, and one in another directory.
    With the absolute path of the other directory in ``XDG_CONFIG_HOME``, its file counts.
    With the path of a directory without a file, the defaults apply. If the variable is not
    set, is empty or holds a relative path, the file in ``~/.config`` counts.

    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-799
    """
    terminal.write_settings(home, _settings({"changed": "blue"}))
    terminal.write_settings(home, _settings({"changed": "cyan"}), below="own")
    variables = {} if value is None else {"XDG_CONFIG_HOME": value.format(home=home)}

    shown = _show(home, world, **variables)

    _has_colours(shown, {"changed": colour})
    assert shown.err == ""


def test_the_file_can_be_a_link_to_a_file(world, home) -> None:
    """The settings file can be a symbolic link to a file in another directory.

    ``settings.yaml`` is a symbolic link to a file that gives a colour. :cmd:`edge show` uses
    this colour and prints no message.

    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-800
    """
    path = terminal.write_settings(home, "")
    path.unlink()
    (home / "my-settings").write_text(_settings({"changed": "blue"}))
    path.symlink_to(home / "my-settings")

    shown = _show(home, world)

    _has_colours(shown, {"changed": "blue"})
    assert shown.err == ""


def _one_warning(answer: terminal.Answer, path: Path, *entries: str) -> None:
    """The error output is one line that names the file and each wrong entry, without codes."""
    assert answer.err.count("\n") == 1 and answer.err.endswith("\n"), answer.err
    assert str(path) in answer.err
    assert all(entry in answer.err for entry in entries), answer.err
    assert answer.err[:-1].isprintable()


@pytest.mark.parametrize(
    ("wrong", "entries"),
    [
        pytest.param("  removed: orange\n", ["orange"], id="unknown colour"),
        pytest.param("  removed: bright-dim\n", ["bright-dim"], id="bright dim"),
        pytest.param("  removed: '#ff880'\n", ["#ff880"], id="short exact colour"),
        pytest.param("  removed: '#ff88zz'\n", ["#ff88zz"], id="wrong exact colour"),
        pytest.param("  removed: #ff8800\n", ["removed"], id="exact colour as a comment"),
        pytest.param("  removed: 31\n", ["31"], id="number"),
        pytest.param("  removed: [red]\n", ["removed"], id="list"),
        pytest.param("  differing: blue\n", ["differing"], id="unknown meaning"),
        pytest.param("  7: blue\n", ["7"], id="number as a meaning"),
        pytest.param("theme: dark\n", ["theme"], id="unknown key"),
        pytest.param("theme: dark\nsize: 3\n", [], id="two unknown keys"),
        pytest.param('  removed: "\\e[31mred\\nand more"\n', ["removed"], id="control signs"),
        pytest.param('"\\e[31m\\nkey": 1\n', [], id="control signs in a key"),
    ],
)
def test_a_wrong_entry_gives_one_warning(wrong: str, entries: list[str], world, home) -> None:
    """A wrong entry of the settings file gives one warning, and the other entries count.

    The file gives a permitted colour to one meaning, and it holds one or two wrong entries.
    :cmd:`edge show` prints one line on the error output. The line names the file and the
    wrong entry, and it holds no control sign. The permitted colour applies. Each other
    meaning keeps its default.

    :verifies: SEG-SREQ-568
    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-801
    """
    path = terminal.write_settings(home, f"version: 1\ncolors:\n  changed: blue\n{wrong}")

    shown = _show(home, world)

    _one_warning(shown, path, *entries)
    _has_colours(shown, {"changed": "blue"})


@pytest.mark.parametrize("version", ["2", "0", "'1'", "true", "one", "[1]"])
def test_an_unknown_version_gives_one_warning(version: str, world, home) -> None:
    """A settings file of an unknown version gives one warning and the default colours.

    The version of the file is not the number 1, and the file gives a permitted colour.
    :cmd:`edge show` prints one line on the error output, which names the file and the
    version. All default colours apply.

    :verifies: SEG-SREQ-568
    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-802
    """
    text = f"version: {version}\ncolors:\n  changed: blue\n"
    path = terminal.write_settings(home, text)

    shown = _show(home, world)

    _one_warning(shown, path, "version")
    _has_colours(shown, {})


def _no_rights(path: Path) -> None:
    path.write_text(_settings({"changed": "blue"}))
    path.chmod(0)


def _aliases(path: Path) -> None:
    """Small tables that merge the table before them many times. A load takes years."""
    lines = ["a0: &a0 {x: 1}"]
    lines += [f"a{n}: &a{n} {{<<: [{', '.join([f'*a{n - 1}'] * 9)}]}}" for n in range(1, 15)]
    path.write_text(_settings({"changed": "blue"}) + "\n".join(lines) + "\n")


UNREADABLE = {
    "too large": lambda path: path.write_text(_settings({"changed": "blue"}) + "#" * 65536),
    "an alias": lambda path: path.write_text(
        "version: 1\ncolors: {changed: &one blue, added: *one}\n"
    ),
    "merged tables": _aliases,
    "a link to nothing": lambda path: path.symlink_to("no-such-file"),
    "wrong YAML": lambda path: path.write_text("version: 1\ncolors: {changed: blue\n"),
    "not UTF-8": lambda path: path.write_bytes(b"version: 1\ncolors: {changed: '\xff\xfe'}\n"),
    "a list": lambda path: path.write_text("- version\n- colors\n"),
    "a word": lambda path: path.write_text("blue\n"),
    "a Python object": lambda path: path.write_text(
        "version: 1\ncolors: !!python/object/apply:os.mkdir [made-by-the-settings]\n"
    ),
    "a folder": lambda path: path.mkdir(),
    "a named pipe": lambda path: os.mkfifo(path),
    "no rights": _no_rights,
}


@pytest.mark.parametrize("shape", UNREADABLE)
def test_an_unreadable_file_gives_one_warning(shape: str, world, home) -> None:
    """A settings file that cannot be read gives one warning and the default colours.

    The file holds no valid YAML, no text, no table, an alias, or the call of a Python
    function. Or it is larger than 64 KiB, or it has no read permission. Or a folder, a named
    pipe or a link to an absent file stands in its place. :cmd:`edge show`
    ends, and it prints one line on the error output, which names the file. All default
    colours apply. The Python function is not called.

    :verifies: SEG-SREQ-568
    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-803
    """
    if shape == "no rights" and os.geteuid() == 0:
        pytest.skip("the administrator can read each file")
    path = terminal.write_settings(home, "")
    path.unlink()
    UNREADABLE[shape](path)

    shown = _show(home, world)

    _one_warning(shown, path)
    _has_colours(shown, {})
    assert not (home / "made-by-the-settings").exists()


@pytest.mark.parametrize("shape", ["wrong YAML", "a named pipe"])
@pytest.mark.parametrize(
    ("options", "variables", "in_terminal"),
    [
        ((), {}, False),
        (("--json",), {}, True),
        ((), {"NO_COLOR": "1"}, True),
        ((), {"TERM": "dumb"}, True),
    ],
    ids=["pipe", "report", "NO_COLOR", "dumb"],
)
def test_the_file_is_not_read_without_colours(
    options, variables, in_terminal: bool, shape: str, world, home
) -> None:
    """affirmatrix does not read the settings file if the output has no colours.

    The settings file cannot be read. :cmd:`edge show` writes to a pipe, writes the
    machine-readable report, or runs in a terminal without colours. It prints no warning, and
    the error output is a terminal in each case.

    :verifies: SEG-SREQ-568
    :test-id: SEG-TS-804
    """
    path = terminal.write_settings(home, "")
    path.unlink()
    UNREADABLE[shape](path)

    shown = terminal.command(
        home, *SHOW, *options, *world.place, terminal=in_terminal, errors=True, **variables
    )

    assert (shown.status, shown.err) == (0, "")


@pytest.mark.parametrize("shell", ["2>&-", "2>/dev/full"], ids=["closed", "full"])
def test_a_warning_that_cannot_be_written_changes_nothing(shell: str, world, home) -> None:
    """A warning that cannot be written changes neither the output nor the exit status.

    The settings file has a wrong entry. The error output of :cmd:`edge show` is closed, or
    each write to it fails. The output in the terminal has the right colours, and the exit
    status is the one of a run without a warning.

    :verifies: SEG-SREQ-569
    :verifies: SEG-SREQ-567
    :test-id: SEG-TS-832
    """
    if "full" in shell and not Path("/dev/full").exists():
        pytest.skip("this system has no device that is always full")
    terminal.write_settings(home, _settings({"changed": "blue", "added": "orange"}))
    warned = _show(home, world)
    assert warned.err

    shown = terminal.command(home, *SHOW, *world.place, shell=shell)

    assert shown == terminal.Answer(0, warned.out, "")
    _has_colours(shown, {"changed": "blue"})


@pytest.mark.parametrize(
    "text",
    [
        _settings({"changed": "blue"}),
        "version: 2\n",
        "version: 1\ncolors: {changed\n",
        "version: 1\nrepositories: {}\nrequired-evidence: []\n",
    ],
    ids=["permitted", "unknown version", "wrong YAML", "keys of a case"],
)
def test_the_file_changes_no_result_and_no_record(text: str, world, home, tmp_path) -> None:
    """The settings file changes no result, no record and no exit status.

    Two copies of a case are equal. The same commands run in a terminal for each copy: a sync,
    an affirmation, the status and the list of the links. For one copy there is a settings
    file, with permitted or with wrong entries. The exit statuses, the texts without
    colours and the files of the cases are equal.

    :verifies: SEG-SREQ-569
    :test-id: SEG-TS-805
    """
    act = ("--role", terminal.ROLE, "--reason", "Read once more.")
    commands = [
        ("case", "sync"),
        ("edge", "affirm", *terminal.selection(terminal.PENDING), *act),
        ("graph", "status", "--verbose"),
        SHOW,
    ]
    case = tmp_path / "case"
    place = ["--case", str(case), "--current", str(world.store)]
    results = []
    for settings in (None, text):
        shutil.rmtree(case, ignore_errors=True)
        shutil.copytree(world.case, case)
        if settings is not None:
            terminal.write_settings(home, settings)
        answers = [terminal.command(home, *command, *place) for command in commands]
        seen = [(answer.status, terminal.plain(answer.out)) for answer in answers]
        results.append((seen, snapshot(case)))

    without, with_file = results
    assert [status for status, _ in without[0]] == [0, 0, 1, 0]
    assert with_file == without
