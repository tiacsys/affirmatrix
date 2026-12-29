"""The shared outcome vocabulary every verb reports through (SEG-SREQ-095…098).

One exit-status vocabulary of three members, one way to render a refusal
with the report the library returned, and one machine-readable rendering
that structures the same report a human-readable one presents. The per-verb
corner cases — which of the three statuses a given library result maps to —
are each verb's own claim and live with that verb's handler; what is shared
is the vocabulary itself and the mechanics of rendering it.
"""

from __future__ import annotations

import functools
import json
import sys
from collections.abc import Mapping
from typing import TextIO

from affirmatrix.records import hex_digest

#: The command's positive verdict.
POSITIVE = 0
#: The command's negative verdict, acted on.
NEGATIVE = 1
#: The command could not judge the request at all.
INDETERMINATE = 2

#: Each control sign and its escaped form. :func:`escaped` says which signs these are.
_ESCAPES = {
    number: chr(number).encode("unicode_escape").decode("ascii")
    for number in (
        *range(0x20),
        *range(0x7F, 0xA0),
        0x061C,
        *range(0x200E, 0x2010),
        *range(0x2028, 0x202F),
        *range(0x2066, 0x206A),
        *range(0xD800, 0xE000),
    )
}

_STATUSES = frozenset({POSITIVE, NEGATIVE, INDETERMINATE})


def exit_for(status: int) -> int:
    """One of the three exit statuses, and nothing else.

    :implements: SEG-SREQ-095
    :implements: SEG-SREQ-096

    Every handler funnels its final decision through this one function
    rather than returning a bare literal scattered through the package, so
    the vocabulary stays exactly the three members it is ever a member of.
    """
    if status not in _STATUSES:
        raise ValueError(f"{status} is not one of the three exit statuses (0, 1, 2)")
    return status


def render_json(data: Mapping[str, object], stream: TextIO | None = None) -> None:
    """Print a structured report, stable keys, stdlib ``json``.

    :implements: SEG-SREQ-098

    Sorted keys and a fixed indent: a machine-readable rendering that
    structures the same report the human-readable one presents, and is
    itself reproducible byte for byte across two runs over the same report.
    ``stream`` defaults to whichever object ``sys.stdout`` names at call
    time, not at import time — a default parameter value is bound once,
    which would otherwise print past a test's own captured stream.
    """
    print(json.dumps(data, indent=2, sort_keys=True), file=stream or sys.stdout)


def render_refusal(message: str, *, as_json: bool, stream: TextIO | None = None) -> None:
    """Render a verb's refusal with the library's own report, not a bare status.

    :implements: SEG-SREQ-097

    ``message`` is text the library itself produced — a ``GraphError``'s
    message, the recorder's reason per edge, ``GenerationRefused``'s
    diagnostics rendered — never a rewording of it.
    """
    if as_json:
        render_json({"error": message}, stream)
    else:
        print(message, file=stream if stream is not None else sys.stdout)


def escaped(text: str) -> str:
    """The text on one line, with its control signs in escaped form, such as ``\\x1b``.

    :implements: SEG-SREQ-563

    The control signs are those of the Unicode categories ``Cc``, which holds the line end,
    ``Zl``, ``Zp`` and ``Cs``, and those with the property ``Bidi_Control``. A sign of the
    category ``Cs`` is half a sign, and no output can encode it.
    """
    return text.translate(_ESCAPES)


def encodable(text: str, encoding: str) -> str:
    """The text with each sign that the encoding cannot show in escaped form."""
    try:
        text.encode(encoding)
    except UnicodeEncodeError:
        return "".join(map(functools.partial(_encodable_sign, encoding=encoding), text))
    return text


def _encodable_sign(sign: str, *, encoding: str) -> str:
    try:
        sign.encode(encoding)
    except UnicodeEncodeError:
        return sign.encode("ascii", "backslashreplace").decode("ascii")
    return sign


def hash_display(digest_hex: str, *, verbose: bool) -> str:
    """A digest truncated for display, or shown in full under ``-v``.

    Truncated form: the first four and last four hex characters joined by
    an ellipsis (``abcd…ef12``) — enough to eyeball a change, never
    enough to be mistaken for the whole value.
    """
    if verbose or len(digest_hex) <= 10:
        return digest_hex
    return f"{digest_hex[:4]}…{digest_hex[-4:]}"


def anchor_display(anchor, *, verbose: bool) -> str | None:
    """A content anchor's digest as :func:`hash_display` shows it, or nothing for no anchor."""
    if anchor is None:
        return None
    return hash_display(hex_digest(anchor.digest), verbose=verbose)


def counts_display(counts: Mapping[str, int]) -> str:
    """Named counts as words — ``nodes 0, edges 0`` — in the order given, or ``(none)``."""
    return ", ".join(f"{name} {count}" for name, count in counts.items()) or "(none)"


__all__ = [
    "INDETERMINATE",
    "NEGATIVE",
    "POSITIVE",
    "anchor_display",
    "counts_display",
    "encodable",
    "escaped",
    "exit_for",
    "hash_display",
    "render_json",
    "render_refusal",
]
