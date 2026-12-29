"""The personal settings file: the colours that a person chooses for the output.

The file belongs to a person and not to a case. So the configuration loader does not
read it, and no component but the command line knows it. It says only how the output
looks, and never what affirmatrix computes or records (SEG-SREQ-569).

The file is read and never written. What is wrong in it is a text in
:attr:`Settings.problems` and never an exception, because a wrong settings file must not
stop a command. :mod:`affirmatrix.cli._colour` asks for the settings, only while colour
is on, and prints the warning.
"""

from __future__ import annotations

import json
import os
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from affirmatrix.cli import _outcome

VERSION = 1

CHANGED = "changed"
MATCHING = "matching"
REMOVED = "removed"
ADDED = "added"

#: Each meaning that a colour has in the output, and its default colour.
DEFAULTS: Mapping[str, str] = {
    CHANGED: "yellow",
    MATCHING: "dim",
    REMOVED: "red",
    ADDED: "green",
}

#: The named colours of a terminal, in the order of their numbers.
NAMES = ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white")
BRIGHT = "bright-"

_WORDS = frozenset({*NAMES, *(BRIGHT + name for name in NAMES), "dim", "bold", "default"})
_EXACT = re.compile(r"#[0-9a-fA-F]{6}")

#: The largest file that is read. Each content of this size loads in less than a second.
_LARGEST = 64 * 1024
#: How much of the file the warning shows.
_LONGEST_VALUE = 60
_MOST_PROBLEMS = 3

_NOT_READABLE = "it cannot be read"


@dataclass(frozen=True)
class Settings:
    """The colour of each meaning, and what is wrong in the file.

    ``usable`` says whether the file as a whole counts. If not, ``problems`` has one item.
    """

    colours: Mapping[str, str] = field(default_factory=lambda: dict(DEFAULTS))
    problems: tuple[str, ...] = ()
    usable: bool = True

    def warning(self) -> str:
        """The problems and what they lead to, on one line. Many problems are counted."""
        more = len(self.problems) - _MOST_PROBLEMS
        named = "; ".join(self.problems[:_MOST_PROBLEMS]) + (
            f"; and {more} more" if more > 0 else ""
        )
        if not self.usable:
            return f"{named}. All colours are the defaults."
        entry = "This entry does" if len(self.problems) == 1 else "These entries do"
        return f"{named}. {entry} not count."


class _Loader(yaml.SafeLoader):
    """A loader that refuses aliases before it makes any value.

    With aliases, a small file can describe a table that takes years to build.
    """

    def compose_node(self, parent: yaml.Node | None, index: int) -> yaml.Node | None:
        if self.check_event(yaml.AliasEvent):
            raise _AliasError
        return super().compose_node(parent, index)


class _AliasError(Exception):
    """The file holds an alias."""


def path() -> Path | None:
    """The place of the settings file, or ``None`` for a person without a home directory.

    ``XDG_CONFIG_HOME`` counts only with an absolute path. A home directory without one
    does not count either, because the file would then depend on the working directory.
    """
    directory = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if not directory.is_absolute():
        try:
            directory = Path.home() / ".config"
        except RuntimeError:
            return None
        if not directory.is_absolute():
            return None
    return directory / "affirmatrix" / "settings.yaml"


def read(file: Path) -> Settings:
    """The settings in the file, with the default for each entry that is missing or wrong.

    :implements: SEG-SREQ-567
    :implements: SEG-SREQ-569

    A file that is absent or empty gives the defaults and no problem. A link to an absent
    file is a problem, because somebody made the link.
    """
    try:
        text = _text(file)
    except (FileNotFoundError, NotADirectoryError):
        if any(os.path.islink(one) and not os.path.exists(one) for one in (file, file.parent)):
            return _unusable(f"{_NOT_READABLE}: it is a link to an absent file")
        return Settings()
    except (OSError, ValueError) as error:
        reason = getattr(error, "strerror", None) or str(error)
        return _unusable(f"{_NOT_READABLE}: {reason}")
    try:
        held = yaml.load(text, _Loader)
    except _AliasError:
        return _unusable(f"{_NOT_READABLE}: it holds a YAML alias")
    except Exception as error:
        # A wrong scalar gives many kinds of errors in the YAML library, for example a
        # KeyError for "!!bool x". None of them can stop a command.
        mark = getattr(error, "problem_mark", None)
        place = f" in line {mark.line + 1}" if mark else ""
        return _unusable(f"{_NOT_READABLE}: no valid YAML{place}")
    return Settings() if held is None else _checked(held)


def _unusable(problem: str) -> Settings:
    return Settings(problems=(problem,), usable=False)


def _text(file: Path) -> str:
    """The text of a regular file. Nothing else is read, so a named pipe cannot block."""
    flags = os.O_RDONLY
    for name in ("O_NONBLOCK", "O_NOCTTY", "O_CLOEXEC", "O_BINARY"):
        flags |= getattr(os, name, 0)
    descriptor = os.open(file, flags)
    with open(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("it is not a regular file")
        data = stream.read(_LARGEST + 1)
    if len(data) > _LARGEST:
        raise ValueError("it is larger than 64 KiB")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("it is not valid UTF-8") from None


def _checked(held: object) -> Settings:
    if not isinstance(held, dict):
        return _unusable("it holds no keys")
    if "version" not in held:
        return _unusable("it has no version")
    version = held["version"]
    if type(version) is not int or version != VERSION:
        return _unusable(f"the version is {_shown(version)}, not {VERSION}")
    problems = [
        f"the key {_shown(key)} is not known" for key in held if key not in ("version", "colors")
    ]
    colours = dict(DEFAULTS)
    chosen = held.get("colors")
    if chosen is None:
        chosen = {}
    elif not isinstance(chosen, dict):
        problems.append("colors holds no meanings")
        chosen = {}
    for meaning, value in chosen.items():
        if meaning not in DEFAULTS:
            problems.append(f"the key {_shown(meaning)} in colors is not known")
        elif value is None or value == "":
            problems.append(f'{meaning} has no colour (write an exact colour as "#rrggbb")')
        elif isinstance(value, str) and (value in _WORDS or _EXACT.fullmatch(value)):
            colours[meaning] = value
        else:
            problems.append(f"{meaning} has {_shown(value)}, which is not a known colour")
    return Settings(colours, tuple(problems))


def _shown(value: object) -> str:
    """A wrong entry for the warning. A list or a table can be of any size, so only its type."""
    if isinstance(value, str):
        cut = value[:_LONGEST_VALUE] + ("…" if len(value) > _LONGEST_VALUE else "")
        return f'"{_outcome.escaped(cut)}"'
    # Python refuses to write a number with thousands of digits.
    if isinstance(value, int | float) and abs(value) < 10**18:
        return json.dumps(value)
    return f"a value of the type {type(value).__name__}"


__all__ = [
    "ADDED",
    "BRIGHT",
    "CHANGED",
    "DEFAULTS",
    "MATCHING",
    "NAMES",
    "REMOVED",
    "Settings",
    "path",
    "read",
]
