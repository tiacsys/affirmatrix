"""Reading the removed and the added lines of a line difference. Not a specification.

The requirements leave the form of a diff open. These helpers read the unified
form: a removed line starts with ``-``, an added line with ``+``, and the two
header lines start with ``---`` and ``+++``.
"""

from __future__ import annotations


def _marked(diff: str, mark: str) -> list[str]:
    return [
        line.lstrip()[1:].strip()
        for line in diff.splitlines()
        if line.lstrip().startswith(mark) and not line.lstrip().startswith(mark * 3)
    ]


def removed(diff: str) -> list[str]:
    return _marked(diff, "-")


def added(diff: str) -> list[str]:
    return _marked(diff, "+")
