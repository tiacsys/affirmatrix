"""Shows the commands of affirmatrix in the text of a page as code.

The requirements name a command in plain words: "the command-line interface shall
have edge show render ...". Inline markup there would change the text, and the text
is what a hash covers. So the markup is added when a page is written: this extension
puts each command into a ``literal`` node, after sphinx-needs has read the needs and
rendered them. The source and ``needs.json`` stay as they are.

The commands come from the command line itself (:func:`command_names`). So a new
command needs no change here, and a name that is no command is never marked.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterable, Iterator

from docutils import nodes

#: Text in these nodes stays as it is: it is code or a link already, or it is a
#: heading, whose text also stands in the navigation.
_SKIP = (
    nodes.literal,
    nodes.literal_block,
    nodes.reference,
    nodes.title,
    nodes.raw,
    nodes.comment,
)

#: The class of a command, so that a style can tell it from other code.
CLASS = "affirmatrix-command"


def _choices(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def command_names(parser: argparse.ArgumentParser) -> list[str]:
    """Every command of ``parser`` as it is typed: ``edge show``."""
    return sorted(
        f"{noun} {verb}"
        for noun, noun_parser in _choices(parser).items()
        for verb in _choices(noun_parser)
    )


def pattern(names: Iterable[str]) -> re.Pattern[str]:
    """Matches each of ``names`` as whole words, also over a line break."""
    longest_first = sorted(names, key=len, reverse=True)
    words = "|".join(r"\s+".join(map(re.escape, name.split())) for name in longest_first)
    return re.compile(rf"(?<![\w-])(?:{words})(?![\w-])")


def split(text: str, commands: re.Pattern[str]) -> Iterator[nodes.Node]:
    """``text`` as nodes: the plain parts, and one ``literal`` for each command."""
    end = 0
    for match in commands.finditer(text):
        if match.start() > end:
            yield nodes.Text(text[end : match.start()])
        name = " ".join(match.group().split())
        yield nodes.literal(name, name, classes=[CLASS])
        end = match.end()
    if end < len(text):
        yield nodes.Text(text[end:])


def _skipped(node: nodes.Node) -> bool:
    parent = node.parent
    while parent is not None:
        if isinstance(parent, _SKIP):
            return True
        parent = parent.parent
    return False


def mark(doctree: nodes.Node, commands: re.Pattern[str]) -> None:
    """Put each command in the text of ``doctree`` into a ``literal`` node."""
    for text in list(doctree.findall(nodes.Text)):
        if commands.search(text) and not _skipped(text):
            text.parent.replace(text, list(split(str(text), commands)))


def _on_resolved(app, doctree, docname) -> None:
    mark(doctree, app.affirmatrix_commands)


def _on_inited(app) -> None:
    from affirmatrix.cli import build_parser

    app.affirmatrix_commands = pattern(command_names(build_parser()))


def setup(app):
    app.connect("builder-inited", _on_inited)
    # sphinx-needs renders the needs at the default priority 500.
    app.connect("doctree-resolved", _on_resolved, priority=700)
    return {"version": "1.0", "parallel_read_safe": True, "parallel_write_safe": True}
