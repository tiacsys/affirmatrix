"""The chapter "Unit tests": the tests in ``tests/unit/`` as plain lists.

The chapter has one page for each component, in the order of the table in the overview of
the architecture (`read_components`), and one section for each test module. The name of a
test module says which component it is about: ``test_gate_findings.py`` is about ``gates``,
and ``test_selector.py`` about ``cli``, because the source has ``cli/_selector.py``. A
module that matches no component is on the last page.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from docstring_fields import has_fields
from rst_text import count, heading, toctree, with_code
from sphinx.errors import ExtensionError

#: The folder of the chapter in the test specification.
CHAPTER = "unit-tests"
_OTHERS = "Other modules"
#: The identifiers of requirements that a docstring starts with, up to the claim.
_IDENTIFIERS = re.compile(r"^SEG-[A-Z]+-\d+(?:(?:, | and |, and )SEG-[A-Z]+-\d+)*(?:[:.]\s*|$)")
_ROW = re.compile(r"^   \* - (.+)\n     - (``.+``)$", re.MULTILINE)


@dataclass(frozen=True, slots=True)
class Component:
    """A component of the architecture and its package, such as ``sources.reqs``."""

    name: str
    package: str


@dataclass(frozen=True, slots=True)
class Module:
    """A test module: its path in the repository, and one sentence for each test."""

    path: str
    tests: tuple[str, ...]


def read_components(overview: str) -> list[Component]:
    """The components in the table of the architecture overview, in its order.

    A row can name more than one component, with as many packages.
    """
    found: list[Component] = []
    for names, packages in _ROW.findall(overview):
        pairs = names.split(", "), packages.replace("``", "").split(", ")
        if len(pairs[0]) != len(pairs[1]):
            raise ExtensionError(f"the overview has not one package for each component: {names}")
        found += [Component(name, package) for name, package in zip(*pairs, strict=True)]
    if not found:
        raise ExtensionError("the overview of the architecture has no table of components")
    return found


def collect_modules(root: Path, repository: Path) -> list[Module]:
    """Every test module below ``root`` with its tests, without the specification tests."""
    modules = []
    for path in sorted(root.rglob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        tests = tuple(sentence(node) for node in _tests(tree))
        if tests:
            modules.append(Module(path.relative_to(repository).as_posix(), tests))
    return modules


def _tests(tree: ast.Module) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """The test functions of a module and of its test classes, in the order of the file."""
    found = []
    for node in tree.body:
        for one in node.body if isinstance(node, ast.ClassDef) else [node]:
            if isinstance(one, ast.FunctionDef | ast.AsyncFunctionDef):
                if one.name.startswith("test") and not has_fields(ast.get_docstring(one) or ""):
                    found.append(one)
    return found


def sentence(test: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """The first sentence of the docstring, or else the name of the test as a sentence.

    Identifiers at the start are left out. If there is nothing else, the name says more.
    """
    paragraph = " ".join((ast.get_docstring(test) or "").split("\n\n")[0].split())
    paragraph = _IDENTIFIERS.sub("", paragraph)
    if paragraph:
        first = re.split(r"(?<=[.!?])\s+(?=[A-Z`:])", paragraph)[0]
        return first[:1].upper() + first[1:]
    words = test.name.removeprefix("test").strip("_").replace("_", " ")
    return f"{words[:1].upper()}{words[1:]}."


def component_of(path: str, components: list[Component], source: Path) -> Component | None:
    """The component that the name of a test module begins with, by the longest name."""
    names: dict[str, Component] = {}
    stems: Counter[str] = Counter()
    for component in components:
        for file in (source / component.package.replace(".", "/")).glob("*.py"):
            stem = file.stem.strip("_")
            stems[stem] += 1
            names.setdefault(stem, component)
    # A file name that two components have says nothing.
    names = {name: component for name, component in names.items() if stems[name] == 1}
    for component in components:
        package = component.package.rpartition(".")[2]
        names[package] = names[component.name.replace(" ", "_")] = component
        names.setdefault(package.removesuffix("s"), component)
    words = Path(path).stem.removeprefix("test_").split("_")
    for end in range(len(words), 0, -1):
        if found := names.get("_".join(words[:end])):
            return found
    return None


def unit_test_pages(
    modules: list[Module], components: list[Component], source: Path
) -> dict[str, str]:
    """The text of each page of the chapter, by its path in the folder of the chapter."""
    groups: dict[str, list[Module]] = {component.name: [] for component in components}
    groups[_OTHERS] = []
    for module in modules:
        component = component_of(module.path, components, source)
        groups[component.name if component else _OTHERS].append(module)
    shown = {name: found for name, found in groups.items() if found}
    total = sum(len(module.tests) for module in modules)
    chapter = [
        *heading("Unit tests", "="),
        "These tests verify no requirement: they show developers how the parts of affirmatrix",
        f"behave. The chapter has {count(total, 'test')}, with one page for each component of the",
        "architecture.",
        "",
        "Some sentences name a requirement or a decision. The identifier shows where the",
        "behaviour comes from. It is no evidence that the requirement is met.",
        "",
        *toctree([f"{CHAPTER}/{_file(name)}" for name in shown]),
    ]
    texts = {"index.rst": "\n".join(chapter)}
    for name, found in shown.items():
        out = heading(name[:1].upper() + name[1:], "=")
        for module in found:
            out += heading(f"``{module.path}``", "-")
            out += [*(f"* {with_code(test)}" for test in module.tests), ""]
        texts[f"{_file(name)}.rst"] = "\n".join(out)
    return texts


def _file(name: str) -> str:
    return name.lower().replace(" ", "-")
