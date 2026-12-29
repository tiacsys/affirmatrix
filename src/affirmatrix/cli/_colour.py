"""The colours of the output: when there are any, and the codes for them.

:func:`of_output` is the one place that decides whether colour is on. A handler asks it
once, before it prints its text report, and gives the answer to the functions that make
the lines. While colour is off, :meth:`Colours.paint` gives each text back as it is. So a
report has one form, and the colours only add codes to it (SEG-SREQ-566).

No other module knows a code. A place in the output names a meaning, such as
:data:`CHANGED`, and the settings of the person give the colour for it
(:mod:`affirmatrix.cli._settings`).
"""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import Mapping
from typing import TextIO

from affirmatrix.cli import _outcome, _settings
from affirmatrix.cli._settings import ADDED, CHANGED, MATCHING, REMOVED

_RESET = "\x1b[0m"
_WEIGHTS = {"bold": "1", "dim": "2"}


class Colours:
    """The colour of each meaning in the output of one command."""

    def __init__(self, chosen: Mapping[str, str] | None = None) -> None:
        """``chosen`` gives each meaning its colour. Without it, colour is off."""
        self.on = chosen is not None
        self._codes = {meaning: _code(colour) for meaning, colour in (chosen or {}).items()}

    def paint(self, meaning: str, text: str) -> str:
        """The text in the colour of the meaning, or the text as it is.

        :implements: SEG-SREQ-564
        :implements: SEG-SREQ-565
        :implements: SEG-SREQ-566
        """
        code = self._codes.get(meaning)
        return f"\x1b[{code}m{text}{_RESET}" if code and text else text


#: No colours.
OFF = Colours()


def of_output(*, as_json: bool) -> Colours:
    """The colours for the standard output of this command.

    :implements: SEG-SREQ-565
    :implements: SEG-SREQ-567
    :implements: SEG-SREQ-568

    The settings file is read only while colour is on. What is wrong in it gives one
    warning on the error output, and changes nothing else.
    """
    if as_json or os.environ.get("NO_COLOR") or not _supports_codes(sys.stdout):
        return OFF
    file = _settings.path()
    if file is None:
        return Colours(_settings.DEFAULTS)
    settings = _settings.read(file)
    if settings.problems:
        _warn(f"warning: {_outcome.escaped(str(file))}: {settings.warning()}")
    return Colours(settings.colours)


def _warn(text: str) -> None:
    """Print a line on the error output, or nothing if this output cannot be written.

    The line goes to the descriptor and not into the buffer of ``sys.stderr``. Python
    writes what is left in this buffer at its end, and if that fails, it changes the exit
    status. Python has no ``sys.stderr`` at all if the error output is closed.
    """
    stream = sys.stderr
    if stream is None:
        return
    line = text + "\n"
    with contextlib.suppress(OSError, ValueError):
        stream.flush()
        try:
            descriptor = stream.fileno()
        except OSError:  # a replaced stream, without a descriptor
            stream.write(line)
        else:
            os.write(descriptor, line.encode(stream.encoding or "utf-8", "backslashreplace"))


def _supports_codes(stream: TextIO | None) -> bool:
    """Whether the stream is a terminal that understands the codes.

    Python has no stream for a standard output that is closed.
    """
    if stream is None or stream.closed:
        return False
    if os.environ.get("TERM", "") in ("", "dumb") or not stream.isatty():
        return False
    return sys.platform != "win32" or _console_reads_codes(stream)


def _console_reads_codes(stream: TextIO) -> bool:
    """Whether a console of Windows has its processing of codes switched on.

    The mode of the console is only read. It belongs to the person and not to affirmatrix.
    """
    import ctypes
    import msvcrt

    processing = 0x0004  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    mode = ctypes.c_ulong()
    handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
    known = ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode))
    return bool(known and mode.value & processing)


def _code(colour: str) -> str:
    """The numbers of the code for a colour of the settings, or no text for ``default``."""
    if colour == "default":
        return ""
    if colour in _WEIGHTS:
        return _WEIGHTS[colour]
    if colour.startswith("#"):
        return "38;2;" + ";".join(str(int(colour[at : at + 2], 16)) for at in (1, 3, 5))
    base = 90 if colour.startswith(_settings.BRIGHT) else 30
    return str(base + _settings.NAMES.index(colour.removeprefix(_settings.BRIGHT)))


__all__ = ["ADDED", "CHANGED", "MATCHING", "OFF", "REMOVED", "Colours", "of_output"]
