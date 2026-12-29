"""Small helpers for the extensions that write pages in reStructuredText."""

from __future__ import annotations

import re

#: sphinx-needs reads ``[[...]]`` in a title as a dynamic function. A word
#: joiner between the brackets keeps the text and stops the parse.
_DYNAMIC_OPEN = "[["
_SAFE_OPEN = "[\u2060["
#: What a line of plain text keeps as code: a literal, and the role for a command.
_CODE = re.compile(r"(``.+?``|:cmd:`[^`]+`)")
_ROLE = re.compile(r"(?<!`):(?!cmd:)[a-z:]+:`~?([^`]+)`")


def need_title(text: str) -> str:
    """A title for the line of a need directive, where sphinx-needs reads no markup."""
    return text.replace(_DYNAMIC_OPEN, _SAFE_OPEN)


def plain(text: str) -> str:
    """Plain text of a paragraph: no markup, and ``--`` stays two signs."""
    return re.sub(r"([\\`*_|<>])", r"\\\1", text).replace("--", "-\u2060-")


def with_code(text: str) -> str:
    """Plain text in which a literal and a command stay code.

    Another role, such as ``:class:`` in a docstring, becomes a literal.
    """
    text = _ROLE.sub(r"``\1``", text)
    parts = _CODE.split(text)
    return "".join(part if index % 2 else plain(part) for index, part in enumerate(parts))


def heading(title: str, mark: str) -> list[str]:
    return [title, mark * len(title), ""]


def indent(text: str, prefix: str = "   ") -> str:
    return "\n".join(prefix + line if line else "" for line in text.splitlines())


def count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def toctree(pages: list[str], caption: str = "") -> list[str]:
    """A toctree of pages, given by their full names in the document."""
    out = [".. toctree::", "   :maxdepth: 1"]
    if caption:
        out.append(f"   :caption: {caption}")
    return [*out, "", *(f"   /{page}" for page in pages), ""]
