"""Shared helpers of the specifications of the colours, in a real terminal.

Not a specification. The modules that realize specifications import these helpers.

A command runs as a process of its own, and its output goes to a pseudo terminal or to a
pipe. The terminal is 40 columns wide, and it changes no line end. So the text that comes
out of it is the text that affirmatrix wrote. Each process gets a home directory of the
test, so no test reads or writes the settings of the person who runs it. A process that
does not end within a limit is stopped, and the test fails.

:func:`pieces` reads the colour codes as a terminal does. It gives each coloured piece of
the text with the name that the settings file has for its colour. So a specification does
not depend on how affirmatrix writes a code.

:func:`build` makes one case with links in every state:

* ``R-1`` and ``R-2`` have a new text, and so has the body of ``pkg.fn``;
* the link of ``R-20`` is transitively suspect, because nobody affirmed ``NEW`` to ``R-20``;
* the link of ``BACK`` is withdrawn, and the link of ``LONE`` is active;
* the target of the link of ``GONE`` is absent, and the link of ``OLD`` has vanished.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import pty
import re
import struct
import subprocess
import sys
import termios
import threading
from dataclasses import dataclass
from pathlib import Path

import case_configuration
from affirmatrix import case
from affirmatrix.cli import main

from . import extraction_support as base

#: The longest time that one command can take, in seconds.
LIMIT = 60

_NAMES = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")
#: Every named colour that a settings file can hold, apart from ``default``.
NAMED = (*_NAMES, *(f"bright-{name}" for name in _NAMES), "dim", "bold")
DEFAULTS = {"changed": "yellow", "matching": "dim", "removed": "red", "added": "green"}

#: The variables of the person who runs the tests that say something about colours.
_COLOUR_VARIABLES = (
    "NO_COLOR",
    "FORCE_COLOR",
    "PYTHON_COLORS",
    "CLICOLOR",
    "CLICOLOR_FORCE",
    "COLORTERM",
    "COLUMNS",
    "XDG_CONFIG_HOME",
)


# --- one command in a terminal ------------------------------------------------------


@dataclass(frozen=True)
class Answer:
    status: int
    out: str
    err: str


def _open(terminal: bool) -> tuple[int, int]:
    """The end to read and the end to write, of a terminal or of a pipe."""
    if not terminal:
        return os.pipe()
    reader, writer = pty.openpty()
    settings = termios.tcgetattr(writer)
    settings[1] &= ~termios.OPOST
    termios.tcsetattr(writer, termios.TCSANOW, settings)
    fcntl.ioctl(writer, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 40, 0, 0))
    return reader, writer


def _collect(reader: int, parts: list[bytes]) -> None:
    # A terminal gives an error at its end, and a pipe gives no bytes.
    with contextlib.suppress(OSError):
        while part := os.read(reader, 65536):
            parts.append(part)
    os.close(reader)


def command(
    home: Path,
    *argv: str,
    terminal: bool = True,
    errors: bool = False,
    shell: str = "",
    encoding: str = "utf-8",
    **variables: str,
) -> Answer:
    """Run affirmatrix for a person with this home directory, and with these variables.

    ``terminal`` says whether the output is a terminal, and ``errors`` whether the error
    output is one. ``shell`` holds redirections of a shell, such as ``>&-`` for a closed
    output. ``encoding`` is the encoding of both. The working directory is the home
    directory.
    """
    home.mkdir(exist_ok=True)
    environment = {k: v for k, v in os.environ.items() if k not in _COLOUR_VARIABLES}
    environment |= {
        "HOME": str(home),
        "TERM": "xterm-256color",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": encoding,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        **variables,
    }
    program = "import sys; from affirmatrix.cli import main; sys.exit(main())"
    redirect = ["sh", "-c", f'exec "$@" {shell}', "sh"] if shell else []
    ends = [_open(terminal), _open(errors)]
    process = subprocess.Popen(
        [*redirect, sys.executable, "-c", program, *argv],
        cwd=home,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=ends[0][1],
        stderr=ends[1][1],
        start_new_session=True,
    )
    texts: list[list[bytes]] = [[], []]
    threads = []
    for (reader, writer), parts in zip(ends, texts, strict=True):
        os.close(writer)
        threads.append(threading.Thread(target=_collect, args=(reader, parts), daemon=True))
        threads[-1].start()
    try:
        status = process.wait(timeout=LIMIT)
    finally:
        process.kill()
        process.wait()
        for thread in threads:
            thread.join(timeout=LIMIT)
    out, err = (b"".join(parts).decode(encoding) for parts in texts)
    return Answer(status, out, err)


def write_settings(home: Path, text: str | bytes, *, below: str = ".config") -> Path:
    """Write the settings file below a directory of the home directory."""
    path = home / below / "affirmatrix" / "settings.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode() if isinstance(text, str) else text)
    return path


# --- the colours of a text ----------------------------------------------------------

_CODE = re.compile(r"\x1b\[([0-9;]*)m")


def plain(text: str) -> str:
    """The text without its colour codes."""
    return _CODE.sub("", text)


def _named(number: int) -> str:
    return f"bright-{_NAMES[number - 8]}" if number >= 8 else _NAMES[number]


def _after(style: tuple[str, ...], code: str) -> tuple[str, ...]:
    """The style of a terminal after one code: the colour, ``dim`` and ``bold``."""
    now = set(style)
    numbers = [int(part or 0) for part in code.split(";")]
    while numbers:
        number = numbers.pop(0)
        weight = {1: "bold", 2: "dim"}.get(number)
        if number == 0:
            now = set()
        elif weight:
            now.add(weight)
        elif number == 22:
            now -= {"bold", "dim"}
        elif number in (*range(30, 40), *range(90, 98)):
            now &= {"bold", "dim"}
            if number == 38:
                form = numbers.pop(0)
                if form == 2:
                    now.add("#" + "".join(f"{numbers.pop(0):02x}" for _ in range(3)))
                else:
                    index = numbers.pop(0)
                    assert index < 16, f"not a named colour: {code}"
                    now.add(_named(index))
            elif number != 39:
                now.add(_named(number - 30 if number < 38 else number - 82))
        else:
            raise AssertionError(f"not a code for the colour of a text: {code}")
    return tuple(sorted(now))


def pieces(text: str) -> list[tuple[str, str]]:
    """Each coloured piece of a line, without the space around it, and its colour."""
    found: list[tuple[str, str]] = []
    style: tuple[str, ...] = ()
    for line in text.split("\n"):
        runs: list[list[str]] = []
        for number, part in enumerate(_CODE.split(line)):
            if number % 2:
                style = _after(style, part)
                continue
            assert "\x1b" not in part, f"another control code: {part!r}"
            if not part.strip():
                if runs:
                    runs[-1][0] += part
            elif runs and runs[-1][1] == "+".join(style):
                runs[-1][0] += part
            else:
                runs.append([part, "+".join(style)])
        found.extend((run.strip(), colour) for run, colour in runs if colour)
    assert not style, f"the output leaves the terminal in {style}"
    return found


# --- a case with links in every state -------------------------------------------------

OLD_TEXT = (
    "The heater obeys R-1.\n-- the old limit\nThe limit is 90.\n"
    "from contentHash: 1 → 2 (differing)\n"
)
NEW_TEXT = (
    "The heater obeys R-1.\n++ the new limit\nThe limit is 85.\n"
    "from contentHash: 1 → 2 (differing)\n"
)
#: The changed lines of the differences, as a unified difference shows them.
REMOVED = ("--- the old limit", "-The limit is 90.", "-R-2, first", "-return 90;")
ADDED = ("+++ the new limit", "+The limit is 85.", "+R-2, second", "+return 85;")

_REQUIREMENTS = {
    "R-1": OLD_TEXT,
    "R-2": "R-2, first\n",
    "R-10": "R-10\n",
    "R-20": "R-20\n",
    "TOP": "TOP\n",
    "LONE": "LONE\n",
    "BACK": "BACK\n",
    "NEW": "- one\n+ two\n",
    "GONE": "GONE\n",
    "LOST": "LOST\n",
    "OLD": "OLD\n",
}

Link = tuple[str, str, str]
LATER: Link = ("Refines", "R-10", "R-1")
EARLIER: Link = ("Refines", "R-1", "TOP")
BOTH: Link = ("Refines", "R-1", "R-2")
CODE: Link = ("Implements", "pkg.fn", "R-1")
TRANSITIVE: Link = ("Refines", "R-20", "TOP")
ACTIVE: Link = ("Refines", "LONE", "TOP")
WITHDRAWN: Link = ("Refines", "BACK", "TOP")
PENDING: Link = ("Refines", "NEW", "R-20")
BROKEN: Link = ("Refines", "GONE", "LOST")
VANISHED: Link = ("Refines", "OLD", "TOP")

#: The changed ends of each link, in the order of the text.
CHANGED = {LATER: ["R-1"], EARLIER: ["R-1"], BOTH: ["R-1", "R-2"], CODE: ["pkg.fn", "R-1"]}
#: The links that ``edge show`` lists and that have a last affirmation.
AFFIRMED = (LATER, EARLIER, BOTH, CODE, TRANSITIVE, ACTIVE, WITHDRAWN, BROKEN)
#: The second line has the form of a comparison line, and the third that of an added line.
TRICKY_REASON = "All is well.\nfrom contentHash: 1 → 2 (differing)\n+ one more"
ROLE = "Reviewer"


def reason_of(link: Link) -> str:
    return TRICKY_REASON if link == ACTIVE else f"Read {link[1]} with {link[2]}."


def selection(link: Link) -> list[str]:
    return ["--kind", link[0], "--from", link[1], "--to", link[2]]


def head(link: Link) -> str:
    """The first words of the line of a link."""
    return f"{link[1]} --[{link[0]}]--> {link[2]}"


@dataclass(frozen=True)
class World:
    store: Path
    case: Path

    @property
    def place(self) -> list[str]:
        return ["--case", str(self.case), "--current", str(self.store)]


def _records(store: Path, requirements: list[str], links: list[Link]) -> None:
    lines = [f'"{one}" = {{ contentHash = "requirement/{one}.txt" }}' for one in requirements]
    head_line = 'kind = "Requirement"\n[nodes]\n'
    base.write(store, "nodes/requirements.toml", head_line + "\n".join(lines) + "\n")
    rows = [
        f"{kind} = [{', '.join(f'["{a}", "{b}"]' for k, a, b in links if k == kind)}]\n"
        for kind in ("Refines", "Implements")
    ]
    base.write(store, "edges/design.toml", "[edges]\n" + "".join(rows))


def build(root: Path) -> World:
    """The case of the module text. The text of each reason names both ends of its link."""
    store = root / "store"
    content = base.init_repository(store / "content")
    for name, text in _REQUIREMENTS.items():
        base.write(content, f"requirement/{name}.txt", text)
    base.write(content, "code/api.txt", "int fn(void);\n")
    base.write(content, "code/body.txt", "return 90;\n")
    base.commit_all(content, "first commit")
    base.write(
        store,
        "nodes/implementations.toml",
        'kind = "Implementation"\n[nodes]\n'
        '"pkg.fn" = { apiHash = "code/api.txt", bodyHash = "code/body.txt" }\n',
    )
    links = [*AFFIRMED, PENDING, VANISHED]
    _records(store, list(_REQUIREMENTS), links)
    case_root = root / "case"
    case.AffirmationStore(root=case_root).initialize()
    case_configuration.write(case_root, repositories={"content": content})
    world = World(store, case_root)
    assert main(["case", "sync", *world.place]) == 0
    for link in (*AFFIRMED, VANISHED):
        act = ["--role", ROLE, "--reason", reason_of(link)]
        assert main(["edge", "affirm", *world.place, *selection(link), *act]) == 0
    withdraw = ["--role", ROLE, "--reason", "Read again."]
    where = ["--case", str(case_root), *selection(WITHDRAWN)]
    assert main(["edge", "withdraw", *where, *withdraw]) == 0

    base.write(content, "requirement/R-1.txt", NEW_TEXT)
    base.write(content, "requirement/R-2.txt", "R-2, second\n")
    base.write(content, "requirement/GONE.txt", "GONE, second\n")
    base.write(content, "code/body.txt", "return 85;\n")
    base.commit_all(content, "second commit")
    present = [name for name in _REQUIREMENTS if name != "LOST"]
    _records(store, present, [link for link in links if link != VANISHED])
    return world


_COMPARISON = re.compile(r"  (?:from|to) \w+: .* \((differing|matching)\)")


def expected(
    text: str, colours: dict[str, str] | None = None, *, status: bool = False
) -> list[tuple[str, str]]:
    """The coloured pieces of a text that ``edge show`` or ``graph status`` prints.

    ``text`` is the text without colours, and the changed ends come from :data:`CHANGED`.
    ``status`` says that ``graph status`` printed it.
    """
    colours = DEFAULTS | (colours or {})
    found = []
    ends = {head(link): names for link, names in CHANGED.items()}
    for line in text.split("\n"):
        meaning = ""
        if names := ends.get(line.split(" (")[0]):
            found.extend((name, colours["changed"]) for name in names)
        elif status and line.startswith(head(TRANSITIVE)):
            meaning = "matching"
        elif shape := _COMPARISON.fullmatch(line):
            meaning = "changed" if shape[1] == "differing" else "matching"
        elif line.strip() in REMOVED:
            meaning = "removed"
        elif line.strip() in ADDED:
            meaning = "added"
        if meaning:
            found.append((line.strip(), colours[meaning]))
    return [(piece, colour) for piece, colour in found if colour != "default"]
