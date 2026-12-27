"""The role ``:cmd:`` of the documentation, and the texts that have to use it."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("docutils")

from docutils import nodes
from docutils.core import publish_doctree
from docutils.parsers.rst import roles

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "doc" / "_extensions"))

import commands  # noqa: E402

REQUIREMENTS = sorted((ROOT / "doc" / "requirement-specification").rglob("*.rst"))
TESTS = sorted((ROOT / "tests" / "specification").glob("test_*.py"))
#: Code of a text, which needs no role: a role, a literal and a quoted message.
_CODE = re.compile(r":\w+:`[^`]*`|``.*?``|\"[^\"]*\"", re.DOTALL)


@pytest.fixture
def role(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(roles._roles, "cmd", commands.command_role)


def _parse(text: str) -> nodes.document:
    return publish_doctree(text, settings_overrides={"report_level": 5})


def test_a_command_becomes_code(role: None) -> None:
    tree = _parse("The interface shall have :cmd:`edge\nshow` write nothing.")

    (command,) = tree.findall(nodes.literal)
    assert command.astext() == "edge show"
    assert command["classes"] == [commands.CLASS]
    assert not list(tree.findall(nodes.system_message))


def test_a_name_that_is_no_command_gives_a_warning(role: None) -> None:
    (message,) = _parse("See :cmd:`edge shwo`.").findall(nodes.system_message)

    assert "affirmatrix has no command 'edge shwo'" in message.astext()


def test_the_names_come_from_the_command_line() -> None:
    assert {"case init", "edge show", "proof verify"} <= commands.known_commands()


def _unmarked(text: str) -> list[str]:
    words = "|".join(name.replace(" ", r"\s+") for name in sorted(commands.known_commands()))
    return re.findall(rf"(?i)(?<![\w`/.-])(?:{words})(?![\w`-])", _CODE.sub("", text))


@pytest.mark.parametrize("page", REQUIREMENTS, ids=lambda page: page.stem)
def test_every_command_in_a_requirement_has_the_role(page: Path) -> None:
    """Titles and code blocks are left out."""
    text = page.read_text(encoding="utf-8")
    text = re.sub(r"^( *)\.\. code-block::.*\n(?:\1 +.*\n|\s*\n)*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^ *\.\. \w+::.*$", "", text, flags=re.MULTILINE)

    assert _unmarked(text) == []


@pytest.mark.parametrize("module", TESTS, ids=lambda module: module.stem)
def test_every_command_in_a_test_description_has_the_role(module: Path) -> None:
    """The first line of a docstring is the title of the test, and is left out."""
    for one in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
        if isinstance(one, ast.FunctionDef) and one.name.startswith("test_"):
            _, _, description = (ast.get_docstring(one) or "").partition("\n")
            assert _unmarked(description) == [], one.name
