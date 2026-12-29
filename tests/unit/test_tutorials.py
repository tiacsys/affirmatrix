"""The tutorials show what their commands really print."""

from __future__ import annotations

import difflib
import shutil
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


def test_every_command_of_the_tutorials_prints_what_the_page_shows(tmp_path: Path) -> None:
    """All pages run as one story, from the empty directory to the verified proof."""
    reader = tutorials.Reader(tmp_path)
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
