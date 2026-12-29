"""When the output has colours, and which codes give them.

The specifications run the commands in a real terminal. These tests cover the codes and
the cases that a terminal of a test cannot show: a console of Windows, a person without a
home directory, and hashes that only one side holds.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import TextIO

import pytest

from affirmatrix.cli import _colour, _comparison, _settings


class _Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


class _System:
    """The parts of ``sys`` that the module uses, with a terminal as the standard output.

    pytest gives ``sys.stdout`` a new value for each phase of a test, so a fixture cannot
    replace that one.
    """

    platform = "linux"

    def __init__(self) -> None:
        self.stdout = _Terminal()

    @property
    def stderr(self) -> TextIO:
        return sys.stderr


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The standard output is a terminal. The result is the place of the settings file."""
    monkeypatch.setattr(_colour, "sys", _System())
    monkeypatch.setenv("TERM", "xterm")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    file = tmp_path / "affirmatrix" / "settings.yaml"
    file.parent.mkdir()
    return file


@pytest.mark.parametrize(
    ("colour", "code"),
    [
        ("black", "30"),
        ("white", "37"),
        ("bright-black", "90"),
        ("bright-white", "97"),
        ("bold", "1"),
        ("dim", "2"),
        ("#0aFF10", "38;2;10;255;16"),
    ],
)
def test_each_colour_has_its_code(colour: str, code: str) -> None:
    painted = _colour.Colours({_colour.ADDED: colour}).paint(_colour.ADDED, "text")

    assert painted == f"\x1b[{code}mtext\x1b[0m"


def test_the_default_colour_and_an_empty_text_get_no_code() -> None:
    colours = _colour.Colours({_colour.ADDED: "default", _colour.REMOVED: "red"})

    assert colours.on
    assert colours.paint(_colour.ADDED, "text") == "text"
    assert colours.paint(_colour.REMOVED, "") == ""


def test_the_text_does_not_change_while_colour_is_off() -> None:
    assert not _colour.OFF.on
    assert _colour.OFF.paint(_colour.CHANGED, "text") == "text"


def test_colour_is_on_in_a_terminal(terminal: Path) -> None:
    assert _colour.of_output(as_json=False).on
    assert not _colour.of_output(as_json=True).on


@pytest.mark.parametrize("value", [None, "", "dumb"])
def test_a_terminal_without_a_usable_name_has_no_colours(
    value: str | None, terminal: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if value is None:
        monkeypatch.delenv("TERM")
    else:
        monkeypatch.setenv("TERM", value)

    assert not _colour.of_output(as_json=False).on


@pytest.mark.parametrize("supported", [True, False])
def test_a_console_of_windows_has_colours_only_if_it_reads_the_codes(
    supported: bool, terminal: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_colour.sys, "platform", "win32")
    monkeypatch.setattr(_colour, "_console_reads_codes", lambda stream: supported)

    assert _colour.of_output(as_json=False).on is supported


def test_without_a_home_directory_the_defaults_apply_without_a_warning(
    terminal: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_home() -> Path:
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.delenv("XDG_CONFIG_HOME")
    monkeypatch.setattr(Path, "home", no_home)

    assert _settings.path() is None
    painted = _colour.of_output(as_json=False).paint(_colour.CHANGED, "text")

    assert painted == "\x1b[33mtext\x1b[0m"
    assert capsys.readouterr().err == ""


def test_a_wrong_file_gives_one_warning_and_the_colours_that_are_right(
    terminal: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal.write_text("version: 1\ncolors: {changed: blue, added: pink}\n", encoding="utf-8")

    colours = _colour.of_output(as_json=False)

    assert colours.paint(_colour.CHANGED, "text") == "\x1b[34mtext\x1b[0m"
    assert colours.paint(_colour.ADDED, "text") == "\x1b[32mtext\x1b[0m"
    assert capsys.readouterr().err == (
        f'warning: {terminal}: added has "pink", which is not a known colour. '
        "This entry does not count.\n"
    )


def test_a_wrong_file_as_a_whole_gives_the_defaults_and_says_so(
    terminal: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal.write_text("version: 2\n", encoding="utf-8")

    assert _colour.of_output(as_json=False).on
    assert capsys.readouterr().err == (
        f"warning: {terminal}: the version is 2, not 1. All colours are the defaults.\n"
    )


def test_a_closed_stream_has_no_colours(terminal: Path) -> None:
    _colour.sys.stdout.close()

    assert not _colour.of_output(as_json=False).on


def _row(*statuses: str) -> dict[str, object]:
    items = [
        {"endpoint": "from", "name": name, "status": status, "recorded": "1", "current": None}
        for name, status in zip(("apiHash", "bodyHash"), statuses, strict=False)
    ]
    return {"from": "A", "to": "B", "kind": "Implements", _comparison.KEY: items}


def test_a_hash_that_only_one_side_holds_changes_the_end() -> None:
    """The end and the line of the hash are marked as changed."""
    colours = _colour.Colours(_settings.DEFAULTS)

    row = _row("recordedOnly")

    assert _comparison.head(row, colours) == "\x1b[33mA\x1b[0m --[Implements]--> B"
    assert _comparison.text_lines(row, colours) == [
        "  \x1b[33mfrom apiHash: 1 → — (recordedOnly)\x1b[0m"
    ]


def test_an_end_with_equal_hashes_is_not_marked() -> None:
    colours = _colour.Colours(_settings.DEFAULTS)

    assert _comparison.head(_row("matching", "matching"), colours) == "A --[Implements]--> B"
    assert _comparison.head(_row(), colours) == "A --[Implements]--> B"
