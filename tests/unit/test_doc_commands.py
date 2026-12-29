"""The role ``:cmd:`` of the documentation, and the texts that have to use it."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("sphinx")

from docutils import nodes
from docutils.core import publish_doctree
from docutils.parsers.rst import roles

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "doc" / "_extensions"))

import commands  # noqa: E402
import testdocs  # noqa: E402

#: The pages in the repository. The build generates others, from texts that are checked here.
PAGES = sorted(
    page
    for page in (ROOT / "doc").rglob("*.rst")
    if not page.read_text(encoding="utf-8").startswith(testdocs.MARK)
)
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


@pytest.mark.parametrize("text", ["affirmatrix edge show", "edge show --json -v", "node show ID"])
def test_a_command_can_have_the_program_name_and_arguments(role: None, text: str) -> None:
    tree = _parse(f"Run :cmd:`{text}`.")

    assert [command.astext() for command in tree.findall(nodes.literal)] == [text]
    assert not list(tree.findall(nodes.system_message))


def _unmarked(text: str) -> list[str]:
    """The commands in ``text`` that stand there as plain words or as a literal."""
    words = "|".join(name.replace(" ", r"\s+") for name in sorted(commands.known_commands()))
    literals = re.findall(rf"``(?:affirmatrix\s+)?(?:{words})\b[^`]*``", text)
    plain = re.findall(rf"(?i)(?<![\w`/.-])(?:{words})(?![\w`-])", _CODE.sub("", text))
    return literals + plain


def _prose(page: str) -> str:
    """The text of a page without its code blocks and without the lines of directives."""
    kept, block = [], None
    for line in page.splitlines():
        indent = len(line) - len(line.lstrip())
        if block is not None and (not line.strip() or indent > block):
            continue
        block = None
        if re.match(r" *\.\. [\w-]+::", line):
            block = indent if re.match(r" *\.\. (code-block|mermaid|toctree)::", line) else None
            continue
        if line.rstrip().endswith("::"):
            block = indent
        kept.append(line)
    return "\n".join(kept)


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(ROOT / "doc")))
def test_every_command_in_a_page_has_the_role(page: Path) -> None:
    """The title of a requirement is the line of a directive, and is left out."""
    assert _unmarked(_prose(page.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("module", TESTS, ids=lambda module: module.stem)
def test_every_command_in_a_test_description_has_the_role(module: Path) -> None:
    """The first line of a docstring is the title of the test, and is left out."""
    for one in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
        if isinstance(one, ast.FunctionDef) and one.name.startswith("test_"):
            _, _, description = (ast.get_docstring(one) or "").partition("\n")
            assert _unmarked(description) == [], one.name
