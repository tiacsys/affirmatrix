"""The chapter "Unit tests" of the documentation."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

pytest.importorskip("sphinx")

from sphinx.errors import ExtensionError

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "doc" / "_extensions"))

import testdocs  # noqa: E402
import unit_test_pages  # noqa: E402
from unit_test_pages import Component, Module  # noqa: E402

OVERVIEW = """\
   * - Component
     - Package
   * - outcome extractor, requirements reader
     - ``sources.outcomes``, ``sources.reqs``
     - Two readers.
   * - gate evaluator
     - ``gates``
     - Judges.
   * - command-line interface
     - ``cli``
     - Renders.
"""
COMPONENTS = [
    Component("outcome extractor", "sources.outcomes"),
    Component("requirements reader", "sources.reqs"),
    Component("gate evaluator", "gates"),
    Component("command-line interface", "cli"),
]


@pytest.fixture
def source(tmp_path: Path) -> Path:
    for name in ("gates/_shared.py", "cli/_shared.py", "cli/_selector.py", "cli/_outcome.py"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).touch()
    return tmp_path


def _sentence(source: str) -> str:
    (test,) = ast.parse(source).body
    assert isinstance(test, ast.FunctionDef)
    return unit_test_pages.sentence(test)


def test_the_components_come_from_the_table_of_the_architecture() -> None:
    assert unit_test_pages.read_components(OVERVIEW) == COMPONENTS


def test_an_overview_without_the_table_is_an_error() -> None:
    with pytest.raises(ExtensionError, match="no table of components"):
        unit_test_pages.read_components("Nothing.\n")


def test_the_name_of_a_test_is_a_sentence() -> None:
    assert _sentence("def test_a_file_is_read(): ...") == "A file is read."


def test_the_first_sentence_of_the_docstring_stands_in_place_of_the_name() -> None:
    text = 'def test_a():\n    """One claim on\n    two lines. A second one.\n\n    More."""'

    assert _sentence(text) == "One claim on two lines."


@pytest.mark.parametrize(
    ("docstring", "sentence"),
    [
        ("SEG-SREQ-001.", "A file is read."),
        ("SEG-SREQ-001, SEG-SREQ-002 and SEG-SREQ-003.", "A file is read."),
        ("SEG-SREQ-001", "A file is read."),
        ("SEG-SREQ-001: the file is read.", "The file is read."),
        ("SEG-SREQ-001, SEG-SYS-002: ``x`` is read.", "``x`` is read."),
        ("SEG-SREQ-001. The file is read. Twice.", "The file is read."),
        ("SEG-SREQ-001 names the file.", "SEG-SREQ-001 names the file."),
        ("The file is read (SEG-SREQ-001).", "The file is read (SEG-SREQ-001)."),
    ],
)
def test_identifiers_do_not_stand_in_place_of_the_claim(docstring: str, sentence: str) -> None:
    assert _sentence(f'def test_a_file_is_read():\n    """{docstring}"""') == sentence


@pytest.mark.parametrize(
    ("module", "component"),
    [
        ("test_gates", "gate evaluator"),
        ("test_gate_findings", "gate evaluator"),
        ("test_reqs_reader", "requirements reader"),
        ("test_outcome_extractor", "outcome extractor"),
        ("test_outcome", "command-line interface"),
        ("test_selector", "command-line interface"),
        ("test_shared", None),
        ("test_tutorials", None),
    ],
)
def test_a_module_belongs_to_the_component_in_its_name(
    source: Path, module: str, component: str | None
) -> None:
    found = unit_test_pages.component_of(f"tests/unit/{module}.py", COMPONENTS, source)

    assert (found.name if found else None) == component


def test_the_pages_have_the_order_of_the_components_and_the_rest_is_last(source: Path) -> None:
    modules = [
        Module("tests/unit/test_cli.py", ("Shows ``a_b`` and a_b.",)),
        Module("tests/unit/test_gates.py", ("One.", "See :class:`~gates.Gate`.")),
        Module("tests/unit/test_tutorials.py", ("Three.",)),
    ]

    pages = unit_test_pages.unit_test_pages(modules, COMPONENTS, source)

    names = ["gate-evaluator", "command-line-interface", "other-modules"]
    assert [line.strip() for line in pages["index.rst"].splitlines() if "   /" in line] == [
        f"/unit-tests/{name}" for name in names
    ]
    assert "The chapter has 4 tests" in pages["index.rst"]
    assert "* One.\n* See ``gates.Gate``.\n" in pages["gate-evaluator.rst"]
    assert "* Shows ``a_b`` and a\\_b.\n" in pages["command-line-interface.rst"]
    assert not any("::" in page for name, page in pages.items() if name != "index.rst")


def test_the_modules_have_their_tests_in_the_order_of_the_file(tmp_path: Path) -> None:
    (tmp_path / "test_a.py").write_text(
        "def test_b(): ...\ndef help(): ...\nclass TestC:\n    def test_c(self): ...\n"
        'def test_a(): ...\ndef test_spec():\n    """Claim.\n\n    :test-id: T1\n    """\n',
        encoding="utf-8",
    )
    (tmp_path / "test_empty.py").touch()

    modules = unit_test_pages.collect_modules(tmp_path, tmp_path)

    assert modules == [Module("test_a.py", ("B.", "C.", "A."))]


def test_every_component_of_this_project_has_a_package() -> None:
    components = unit_test_pages.read_components(testdocs.OVERVIEW.read_text(encoding="utf-8"))

    for one in components:
        path = testdocs.SOURCE_ROOT / one.package.replace(".", "/")
        assert path.is_dir() or path.with_suffix(".py").is_file(), one.name
