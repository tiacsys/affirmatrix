"""The commands of the tutorials, run in order, and their output against the pages.

A ``console`` block of a tutorial holds commands, each after ``$``, and what they print.
Lines after a command that start with ``>`` are its input, as the shell shows them.
The pages tell one story, so the commands of all pages run one after the other, in one
directory. What differs from machine to machine stands on the page as a placeholder:

- ``<snapshot>``, ``<commit>``, ``<date>``, ``<your name>`` and ``<your e-mail>`` match any
  text. A command with ``<snapshot>`` gets the last value that the output had for it.
- ``<digest>`` matches the digest of a package, and a command gets its last value too.
- ``…`` inside a line matches any text, and alone on a line any number of lines.

A block of another language, such as ``sh``, is not run.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
PAGES = REPOSITORY / "doc" / "manual" / "tutorials"
#: What the commands use from their copy of the repository.
USED = Path("examples", "water-heater")
STORY = (
    "installation",
    "build-the-graph",
    "affirm-an-edge",
    "detect-drift",
    "seal-and-prove",
    "verify-a-proof",
)
#: Pages outside the tutorials whose commands continue the story after its last page.
AFTERWARDS = ("../howto/bring-your-own-rules",)
_BLOCK = ".. code-block:: console"
_PLACEHOLDER = re.compile(r"<(snapshot|digest|commit|date|your name|your e-mail)>|…")
#: The placeholders whose value a later command gets, and what they match.
_NOTED = {"snapshot": r"[^\s/']+", "digest": r"sha256:[0-9a-f]{64}"}


@dataclass(frozen=True)
class Step:
    """One command of a page, the line it stands on, and the lines that follow it."""

    page: str
    line: int
    command: str
    expected: tuple[str, ...]

    def __str__(self) -> str:
        return f"{self.page}.rst:{self.line}: {self.command}"


def steps(page: str) -> Iterator[Step]:
    """The commands of one page, in their order."""
    lines = (PAGES / f"{page}.rst").read_text(encoding="utf-8").splitlines()
    position = 0
    while position < len(lines):
        if lines[position].strip() != _BLOCK:
            position += 1
            continue
        indent = len(lines[position]) - len(lines[position].lstrip()) + 3
        position += 1
        block: list[tuple[int, str]] = []
        while position < len(lines) and (
            not lines[position].strip() or lines[position][:indent].isspace()
        ):
            block.append((position + 1, lines[position][indent:]))
            position += 1
        yield from _commands(page, block)


def _commands(page: str, block: list[tuple[int, str]]) -> Iterator[Step]:
    starts = [index for index, (_, text) in enumerate(block) if text.startswith("$ ")]
    for start, end in zip(starts, [*starts[1:], len(block)], strict=True):
        last = start
        while block[last][1].endswith("\\"):
            last += 1
        while last + 1 < end and block[last + 1][1].startswith(">"):
            last += 1
        command = "\n".join(re.sub(r"^[$>] ?", "", text) for _, text in block[start : last + 1])
        output = [text.rstrip() for _, text in block[last + 1 : end]]
        while output and not output[-1]:
            output.pop()
        while output and not output[0]:
            output.pop(0)
        yield Step(page, block[start][0], command, tuple(output))


@dataclass
class Reader:
    """A person who follows the tutorials: a directory, the last exit status, what they noted.

    The commands change files and make git repositories. Three things keep them away from
    this repository and from the case in it: ``affirmatrix`` is a copy of the files that the
    pages use, git looks for a repository in the directory only, and the reader stops when a
    command ends outside of it.
    """

    directory: Path
    status: int = 0
    noted: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._home = self.directory.resolve()
        shutil.copytree(REPOSITORY / USED, self._home / "affirmatrix" / USED)
        self._position = self.directory / ".position"

    def run(self, step: Step) -> list[str]:
        """Run one command where the last one left off, and give the lines that it prints."""
        command = step.command
        for name, value in self.noted.items():
            command = command.replace(f"<{name}>", value)
        completed = subprocess.run(
            [
                "bash",
                "-c",
                f'(exit {self.status})\n{command}\ncode=$?; pwd > "$POSITION"; exit $code',
            ],
            cwd=self.directory,
            env=self._environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=60,
        )
        self.status = completed.returncode
        self.directory = self._place()
        return _lines(completed.stdout.decode("utf-8"))

    def _place(self) -> Path:
        """Where the last command ended. It must be inside the directory of the reader.

        If the disk is full, the shell cannot note the place, and the file is empty. An empty
        path means the present directory, and that is the repository when the tests run there.
        The next commands, such as ``git -C case commit``, would then change a real case.
        """
        noted = self._position.read_text(encoding="utf-8").strip()
        if not noted or not Path(noted).resolve().is_relative_to(self._home):
            raise RuntimeError(f"the reader is not in {self._home} any more, but in {noted!r}")
        return Path(noted)

    def matches(self, step: Step, printed: list[str]) -> bool:
        """Whether the page shows what the command printed. It notes the snapshot and the digest."""
        expected = "\n".join(line.expandtabs() for line in step.expected)
        found = re.fullmatch(_pattern(expected), "\n".join(printed))
        if found is not None:
            self.noted |= {name: value for name, value in found.groupdict().items() if value}
        return found is not None

    def _environment(self) -> dict[str, str]:
        person = {"NAME": "Jane Doe", "EMAIL": "jane.doe@example.org"}
        kept = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        return {
            **kept,
            **{
                f"GIT_{who}_{key}": person[key] for who in ("AUTHOR", "COMMITTER") for key in person
            },
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(self._home.parent),
            "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ["PATH"]]),
            "POSITION": str(self._position),
            "LC_ALL": "C.UTF-8",
            "PYTHONUTF8": "1",
            "COLUMNS": "80",
        }


def _lines(text: str) -> list[str]:
    lines = [line.expandtabs().rstrip() for line in text.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def _pattern(expected: str) -> str:
    pattern, position, named = "", 0, set()
    for found in _PLACEHOLDER.finditer(expected):
        pattern += re.escape(expected[position : found.start()])
        alone = (
            found[0] == "…"
            and not expected[: found.start()].rpartition("\n")[2].strip()
            and not expected[found.end() :].partition("\n")[0].strip()
        )
        if alone:
            pattern += r"(?s:.*)"
        elif found[1] in named:
            pattern += f"(?P={found[1]})"
        elif found[1] in _NOTED:
            pattern += f"(?P<{found[1]}>{_NOTED[found[1]]})"
            named.add(found[1])
        else:
            pattern += r".*?"
        position = found.end()
    return pattern + re.escape(expected[position:])
