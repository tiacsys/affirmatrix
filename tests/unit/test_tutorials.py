"""The tutorials show what their commands really print."""

from __future__ import annotations

import difflib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import tutorials

pytestmark = [
    pytest.mark.skipif(sys.platform == "win32", reason="the tutorials use a POSIX shell"),
    pytest.mark.skipif(
        any(shutil.which(program) is None for program in ("bash", "git")),
        reason="the tutorials need bash and git",
    ),
]


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """The directory of the reader, one below that of the test: ``../`` is still inside."""
    path = tmp_path / "home"
    path.mkdir()
    return path


def test_every_command_of_the_tutorials_prints_what_the_page_shows(home: Path) -> None:
    """All pages run as one story, from the empty directory to the verified proof."""
    reader = tutorials.Reader(home)
    wrong = []
    count = 0
    for page in (*tutorials.STORY, *tutorials.AFTERWARDS):
        for step in tutorials.steps(page):
            printed = reader.run(step)
            count += 1
            if not reader.matches(step, printed):
                difference = difflib.unified_diff(
                    step.expected, printed, "the page", "the command", lineterm="", n=1
                )
                wrong.append("\n".join([str(step), *difference]))
    assert count > 50
    assert wrong == [], "\n\n".join(wrong)


def test_the_story_has_every_page_of_the_tutorials() -> None:
    pages = {path.stem for path in tutorials.PAGES.glob("*.rst")} - {"index"}
    assert pages == set(tutorials.STORY)


@pytest.mark.parametrize("command", [': > "$POSITION"; exit 0', "cd .."])
def test_a_reader_outside_of_the_directory_stops(home: Path, command: str) -> None:
    """The next command could change a real case, so there is no next command."""
    if command.startswith(":"):
        command = f"trap '{command}' EXIT"
    reader = tutorials.Reader(home)
    with pytest.raises(RuntimeError, match="the reader is not in"):
        reader.run(tutorials.Step("page", 1, command, ()))
    assert reader.directory == home


def test_a_command_finds_no_repository_around_the_directory(home: Path) -> None:
    """A git command in the wrong place fails, and does not change the repository around it."""
    subprocess.run(["git", "init", "-q", str(home.parent)], check=True)
    reader = tutorials.Reader(home)

    printed = reader.run(tutorials.Step("page", 1, "git rev-parse --git-dir", ()))

    assert reader.status != 0
    assert "not a git repository" in printed[0]


def test_the_reader_has_a_copy_of_the_files_and_not_the_repository(home: Path) -> None:
    tutorials.Reader(home)

    assert not [path for path in home.rglob("*") if path.is_symlink()]
    assert [path.name for path in (home / "affirmatrix").iterdir()] == ["examples"]
