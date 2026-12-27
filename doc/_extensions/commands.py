"""The role ``:cmd:`` for a command of affirmatrix, as in ``:cmd:`edge show```.

The pages, the requirements and the test descriptions name commands inside a sentence. The
role shows in the source where a command begins and ends, and it puts the command on the
page as code. ``affirmatrix`` before the command and arguments after it are allowed.

The role knows the commands from the command line itself (:func:`command_names`). A name
that is no command gives a warning, so a typing error or a renamed command does not stay
in a text. The title of a need is plain text for sphinx-needs, so a command there has no
role.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from functools import cache
from typing import Any

from docutils import nodes
from docutils.parsers.rst.states import Inliner

#: The class of a command, so that a style can tell it from other code.
CLASS = "affirmatrix-command"


def _choices(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def command_names(parser: argparse.ArgumentParser) -> frozenset[str]:
    """Every command of ``parser`` as it is typed: ``edge show``."""
    return frozenset(
        f"{noun} {verb}"
        for noun, noun_parser in _choices(parser).items()
        for verb in _choices(noun_parser)
    )


@cache
def known_commands() -> frozenset[str]:
    """The commands of the affirmatrix that is installed."""
    from affirmatrix.cli import build_parser

    return command_names(build_parser())


def command_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Inliner,
    options: dict[str, Any] | None = None,
    content: Sequence[str] = (),
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """One command as code, and a warning when affirmatrix has no such command."""
    shown = " ".join(text.split())
    command = " ".join(shown.removeprefix("affirmatrix ").split()[:2])
    messages = []
    if command not in known_commands():
        messages.append(
            inliner.reporter.warning(f"affirmatrix has no command {command!r}", line=lineno)
        )
    return [nodes.literal(rawtext, shown, classes=[CLASS])], messages


def setup(app):
    app.add_role("cmd", command_role)
    return {"version": "2.0", "parallel_read_safe": True, "parallel_write_safe": True}
