"""The documentation extension that shows commands as code."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("docutils")

from docutils import nodes  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "doc" / "_extensions"))

import commands  # noqa: E402

from affirmatrix.cli import build_parser  # noqa: E402

COMMANDS = commands.pattern(["edge show", "edge affirm", "case sync"])


def _marked(node: nodes.Node) -> list[str]:
    commands.mark(node, COMMANDS)
    return [literal.astext() for literal in node.findall(nodes.literal)]


def test_the_commands_come_from_the_command_line():
    names = commands.command_names(build_parser())
    assert {"case init", "case sync", "edge affirm", "proof generate"} <= set(names)


def test_a_command_becomes_code_and_the_text_stays():
    paragraph = nodes.paragraph("", "have edge show render, and case sync write")
    assert _marked(paragraph) == ["edge show", "case sync"]
    assert paragraph.astext() == "have edge show render, and case sync write"


def test_a_command_over_a_line_break_is_found():
    assert _marked(nodes.paragraph("", "shall have edge\nshow state")) == ["edge show"]


def test_a_part_of_a_word_is_no_command():
    assert _marked(nodes.paragraph("", "an edge showing, a pre-case sync")) == []


def test_code_links_and_headings_stay_as_they_are():
    for kind in (nodes.reference, nodes.title):
        assert _marked(nodes.paragraph("", "", kind("", "edge show"))) == []
    literal = nodes.literal("edge show", "edge show")
    assert _marked(nodes.paragraph("", "", literal)) == ["edge show"]
