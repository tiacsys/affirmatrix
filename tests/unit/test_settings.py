"""How the personal settings file is found and read, and what counts as a problem in it.

The specifications cover the file as a person sees it. These tests cover values that make
the YAML library or Python fail, and the words of the problems.
"""

from __future__ import annotations

import os
import re
import signal
import textwrap
from pathlib import Path

import pytest

from affirmatrix.cli import _settings

PAGE = Path(__file__).parents[2] / "doc" / "manual" / "reference" / "colours.rst"


def _read(tmp_path: Path, text: str) -> _settings.Settings:
    file = tmp_path / "settings.yaml"
    file.write_text(text, encoding="utf-8")
    return _settings.read(file)


@pytest.mark.parametrize("value", ["", "relative", "./relative", "~/own"])
def test_a_directory_that_is_not_absolute_does_not_count(
    value: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", value)

    assert _settings.path() == tmp_path / ".config" / "affirmatrix" / "settings.yaml"


def test_an_absolute_directory_counts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert _settings.path() == tmp_path / "affirmatrix" / "settings.yaml"


def test_an_absent_file_gives_the_defaults(tmp_path: Path) -> None:
    (tmp_path / "file").touch()

    assert _settings.read(tmp_path / "settings.yaml") == _settings.Settings()
    assert _settings.read(tmp_path / "file" / "settings.yaml") == _settings.Settings()
    assert _settings.Settings().colours == _settings.DEFAULTS


@pytest.mark.parametrize("text", ["", "\n", "# version: 1\n", "version: 1\ncolors:\n"])
def test_a_file_without_a_choice_gives_the_defaults(text: str, tmp_path: Path) -> None:
    assert _read(tmp_path, text) == _settings.Settings()


@pytest.mark.parametrize(
    "text",
    [
        "version: !!bool maybe\n",
        "version: !!int ''\n",
        "version: 2026-99-99\n",
        "version: " + "9" * 5000 + "\n",
        "[" * 5000,
        "version: 1\n? [a]\n: 1\n",
        "version: 1\n--- \nversion: 1\n",
    ],
    ids=["bool", "int", "date", "long number", "deep", "list as a key", "two documents"],
)
def test_no_text_makes_the_reader_fail(text: str, tmp_path: Path) -> None:
    settings = _read(tmp_path, text)

    assert settings.colours == _settings.DEFAULTS
    (problem,) = settings.problems
    assert problem.startswith("it cannot be read: no valid YAML")


def test_a_named_pipe_does_not_block(tmp_path: Path) -> None:
    """A reader that waits for the pipe is stopped after a few seconds, and the test fails."""

    def stop(*_: object) -> None:
        raise AssertionError("the reader waits for the named pipe")

    os.mkfifo(tmp_path / "settings.yaml")
    before = signal.signal(signal.SIGALRM, stop)
    signal.alarm(5)
    try:
        settings = _settings.read(tmp_path / "settings.yaml")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, before)

    assert settings.problems == ("it cannot be read: it is not a regular file",)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("blue\n", "it holds no keys"),
        ("colors: {}\n", "it has no version"),
        ("version: true\n", "the version is true, not 1"),
        ("version: 1.0\n", "the version is 1.0, not 1"),
        ("version: 0x" + "f" * 5000, "the version is a value of the type int, not 1"),
        ("version: 1\ntheme: dark\n", 'the key "theme" is not known'),
        ("version: 1\ncolors: blue\n", "colors holds no meanings"),
        ("version: 1\ncolors: {other: red}\n", 'the key "other" in colors is not known'),
        ("version: 1\ncolors: {added: Red}\n", 'added has "Red", which is not a known colour'),
        ('version: 1\ncolors: {added: "red\\n"}\n', "red\\n"),
        ('version: 1\ncolors: {added: "#12345678"}\n', "#12345678"),
        (
            "version: 1\ncolors:\n  added: #ff8800\n",
            'added has no colour (write an exact colour as "#rrggbb")',
        ),
        (
            "version: 1\ncolors: {added: ''}\n",
            'added has no colour (write an exact colour as "#rrggbb")',
        ),
        ("version: 1\n" + "k" * 61 + ": 1\n", f'the key "{"k" * 60}…" is not known'),
        ("version: 1\n" + "k" * 60 + ": 1\n", f'the key "{"k" * 60}" is not known'),
        (
            "version: 1\ncolors: {added: [red]}\n",
            "added has a value of the type list, which is not a known colour",
        ),
    ],
)
def test_a_wrong_entry_is_named(text: str, problem: str, tmp_path: Path) -> None:
    settings = _read(tmp_path, text)

    assert settings.colours == _settings.DEFAULTS
    (found,) = settings.problems
    assert problem in found
    assert found.isprintable()


def test_the_warning_names_three_problems_and_counts_the_others(tmp_path: Path) -> None:
    text = "version: 1\n" + "".join(f"k{number}: 1\n" for number in range(5))

    assert _read(tmp_path, text).warning() == (
        'the key "k0" is not known; the key "k1" is not known; the key "k2" is not known; '
        "and 2 more. These entries do not count."
    )


@pytest.mark.parametrize("size", [65536, 65537])
def test_a_file_of_64_kib_is_read_and_a_larger_one_is_not(size: int, tmp_path: Path) -> None:
    text = "version: 1\ncolors: {added: blue}\n#"

    settings = _read(tmp_path, text.ljust(size, "x"))

    if size == 65536:
        assert settings.colours["added"] == "blue" and settings.problems == ()
    else:
        assert settings.colours == _settings.DEFAULTS
        assert settings.problems == ("it cannot be read: it is larger than 64 KiB",)


@pytest.mark.parametrize("target", ["settings.yaml", ""], ids=["file", "directory"])
def test_a_link_to_an_absent_file_is_a_problem(target: str, tmp_path: Path) -> None:
    directory = tmp_path / "affirmatrix"
    if target:
        directory.mkdir()
    (directory / target).symlink_to(tmp_path / "absent")

    settings = _settings.read(directory / "settings.yaml")

    assert settings.problems == ("it cannot be read: it is a link to an absent file",)
    assert not settings.usable


def test_a_home_directory_without_an_absolute_path_does_not_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", lambda: Path("relative"))

    assert _settings.path() is None


def test_the_example_of_the_manual_has_no_wrong_entry(tmp_path: Path) -> None:
    block = r"   :caption: \S+/settings\.yaml\n\n((?:   .*\n)+)"
    (example,) = re.findall(block, PAGE.read_text(encoding="utf-8"))

    settings = _read(tmp_path, textwrap.dedent(example))

    assert settings.problems == ()
    assert settings.colours != _settings.DEFAULTS
