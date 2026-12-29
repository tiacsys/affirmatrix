"""The chapter "Specification tests" of the documentation, and where its structure comes from."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("sphinx")

from sphinx.errors import ExtensionError

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "doc" / "_extensions"))

import requirement_pages  # noqa: E402
import testdocs  # noqa: E402

INDEX = """\
Requirements
============

.. toctree::

   needs

.. toctree::
   :caption: 1. Engine

   engine
   tool/index
"""
NEEDS = """\
Needs
=====

.. un:: A need
   :id: UN-1

   Text.
"""
ENGINE = """\
Engine
======

.. sreq:: The first one
   :id: REQ-2

   Text.

.. sreq:: The one with ``code`` and --flag
   :id: REQ-1

Later section
-------------

.. sreq:: The third one
   :id: REQ-3
"""
TOOL = """\
Tool
====

.. toctree::

   Show it <show>
"""
SHOW = """\
Show
====

.. sreq:: Shows
   :id: REQ-4
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A small requirement specification, with a page below another one."""
    (tmp_path / "tool").mkdir()
    pages = {"index": INDEX, "needs": NEEDS, "engine": ENGINE, "tool/index": TOOL}
    for name, text in (pages | {"tool/show": SHOW}).items():
        (tmp_path / f"{name}.rst").write_text(text, encoding="utf-8")
    return tmp_path


def _spec(test_id: str, *verifies: str) -> testdocs.Specification:
    node = f"tests/test_it.py::test_{test_id}"
    return testdocs.Specification(test_id, verifies, f"Claim of {test_id}.", "Body.", node, "m")


def _pages(root: Path, *specs: testdocs.Specification) -> dict[str, str]:
    start = requirement_pages.read_pages(root)
    return testdocs.SpecificationTests(start, list(specs)).pages()


def _pages_of(engine: str, root: Path) -> str:
    """The page of the engine for another text of it."""
    path = root / "engine.rst"
    before = path.read_text(encoding="utf-8")
    path.write_text(engine, encoding="utf-8")
    page = _pages(root)["engine.rst"]
    path.write_text(before, encoding="utf-8")
    return page


def _outline(page: str) -> list[str]:
    """The groups, the cards, the links to other cards and the sections, in their order."""
    group, card = r"rubric:: :need:`(\S+) ", r"^   :id: (\S+)"
    link, no_test, section = r"^\| (.*?) by :need:`.*<(\S+)>`", "^(No spec.*)", r"(.+)\n--"
    form = "|".join([group, card, link, no_test, section])
    return [" ".join(filter(None, found)) for found in re.findall(form, page, re.MULTILINE)]


def test_the_pages_have_the_order_and_the_titles_of_the_requirement_specification(
    root: Path,
) -> None:
    pages = _pages(root)

    assert set(pages) == {"index.rst", "engine.rst", "tool/index.rst", "tool/show.rst"}
    chapter = pages["index.rst"]
    assert chapter.index(":caption: 1. Engine") < chapter.index("/engine\n")
    assert chapter.index("/engine\n") < chapter.index("/tool/index\n")
    assert "/specification-tests/tool/show\n" in pages["tool/index.rst"]
    assert pages["engine.rst"].startswith("Engine\n======\n")


def test_the_groups_have_the_order_of_the_page_and_not_of_the_identifiers(root: Path) -> None:
    page = _pages(root, _spec("T1", "REQ-3"), _spec("T2", "REQ-2"), _spec("T3", "REQ-2"))

    assert _outline(page["engine.rst"]) == [
        *("REQ-2", "T2", "T3"),
        *("REQ-1", "No specification test."),
        *("Later section", "REQ-3", "T1"),
    ]


def test_a_test_stands_with_its_first_requirement_and_the_others_link_to_it(root: Path) -> None:
    pages = _pages(root, _spec("T1", "REQ-4", "REQ-2", "REQ-3"), _spec("T2", "REQ-3"))

    assert _outline(pages["tool/show.rst"]) == ["REQ-4", "T1"]
    assert _outline(pages["engine.rst"]) == [
        *("REQ-2", "Verified T1"),
        *("REQ-1", "No specification test."),
        *("Later section", "REQ-3", "T2", "Also verified T1"),
    ]


def test_a_requirement_that_a_test_names_twice_has_no_link_to_the_same_test(root: Path) -> None:
    page = _pages(root, _spec("T1", "REQ-4", "REQ-4"))["tool/show.rst"]

    assert _outline(page) == ["REQ-4", "T1"]


def test_a_page_says_how_many_requirements_have_no_test(root: Path) -> None:
    pages = _pages(root, _spec("T1", "REQ-4", "REQ-2"))

    assert "`3 requirements <engine>`, 2 without a specification test." in pages["engine.rst"]
    assert "`1 requirement <tool/show>`, none without" in pages["tool/show.rst"]
    assert "without" not in pages["tool/index.rst"]


def test_a_page_with_needs_only_appears_when_a_test_verifies_one(root: Path) -> None:
    without = _pages(root)
    assert "needs.rst" not in without
    assert "here: Needs." in without["index.rst"]

    with_test = _pages(root, _spec("T1", "UN-1"))
    assert _outline(with_test["needs.rst"]) == ["UN-1", "T1"]
    assert "here: Needs." not in with_test["index.rst"]


def test_a_test_of_an_unknown_requirement_is_an_error_that_names_both(root: Path) -> None:
    with pytest.raises(ExtensionError, match=r"T1 \(.*test_T1\) verifies REQ-9"):
        _pages(root, _spec("T1", "REQ-4", "REQ-9"))


def test_a_new_page_and_a_new_section_appear_by_themselves(root: Path) -> None:
    (root / "new.rst").write_text("New\n===\n\n.. sreq:: New\n   :id: REQ-5\n", encoding="utf-8")
    (root / "index.rst").write_text(INDEX + "   new\n", encoding="utf-8")
    section = "\nNew section\n-----------\n\n.. sreq:: Six\n   :id: REQ-6\n"
    (root / "engine.rst").write_text(ENGINE + section, encoding="utf-8")

    pages = _pages(root)

    assert _outline(pages["new.rst"]) == ["REQ-5", "No specification test."]
    assert _outline(pages["engine.rst"])[-3:] == ["New section", "REQ-6", "No specification test."]


def test_a_title_is_plain_text(root: Path) -> None:
    page = _pages(root)["engine.rst"]

    assert "The one with \\`\\`code\\`\\` and -\u2060-flag" in page


@pytest.mark.parametrize(
    ("page", "message"),
    [
        ("====\nTool\n====\n", "marks"),
        ("Tool\n====\n\n.. sreq:: On two\n   lines\n   :id: R\n", "index.rst:4: .* its title"),
        ("Tool\n====\n\n.. sreq:: Late\n\n   :id: R\n", "index.rst:4: .* its title"),
        ("Tool\n====\n\n.. sreq::\n   :id: R\n", "index.rst:4: .* its title"),
        ("Tool\n====\n\n..  sreq:: Two spaces\n   :id: R\n", "index.rst:4: write it as"),
        ("Tool\n====\n\n..sreq:: No space\n   :id: R\n", "index.rst:4: write it as"),
        ("Tool\n====\n\n.. sreq: One colon\n   :id: R\n", "index.rst:4: write it as"),
        ("Tool\n====\n\n* .. sreq:: In a list\n     :id: R\n", "index.rst:4: write it as"),
        ("Tool\n====\n\n..  toctree::\n\n   show\n", "index.rst:4: write it as"),
        ("Tool\n====\n", "show.rst is in no toctree"),
        ("Tool\n====\n\n.. include:: more.inc\n", "include"),
        ("Tool\n====\n\n.. toctree::\n   :glob:\n\n   *\n", ":glob:"),
        ("Tool\n====\n\n.. toctree::\n\n   absent\n", "absent"),
        ("Tool\n====\n\n.. toctree::\n\n   show\n   show\n", "toctree of both"),
        (".. sreq:: Early\n   :id: REQ-7\n", "above the title"),
        ("No title.\n", "has no title"),
        ("Tool\n====\n\nA\n--\n\nB\n==\n", "second title"),
        ("Tool\n====\n\nA\n--\n\nB\n~~\n\nC\n--\n\nD\n--\n\nE\n^^\n\n", "skips a level"),
    ],
)
def test_a_form_that_can_hide_a_requirement_is_an_error(
    root: Path, page: str, message: str
) -> None:
    (root / "tool" / "index.rst").write_text(page, encoding="utf-8")

    with pytest.raises(ExtensionError, match=message):
        requirement_pages.read_pages(root)


@pytest.mark.parametrize(
    "text",
    [
        ".. .. sreq:: Old\n      :id: OLD\n",
        "..\n   .. sreq:: Old\n      :id: OLD\n",
        ".. An old one:\n\n   .. sreq:: Old\n",
        ".. code-block:: rst\n\n   .. sreq:: Old\n      :id: OLD\n",
        "For example::\n\n   .. sreq:: Old\n",
    ],
    ids=["comment", "comment-block", "comment-with-text", "code-block", "literal"],
)
def test_a_requirement_in_a_comment_or_a_code_block_does_not_count(root: Path, text: str) -> None:
    (root / "engine.rst").write_text(f"{ENGINE}\n{text}\nText.\n", encoding="utf-8")

    assert _outline(_pages(root)["engine.rst"]) == _outline(_pages_of(ENGINE, root))


def test_a_requirement_in_a_note_counts(root: Path) -> None:
    text = f"{ENGINE}\n.. note::\n\n   .. sreq:: Six\n      :id: REQ-6\n"
    (root / "engine.rst").write_text(text, encoding="utf-8")

    assert "REQ-6" in _outline(_pages(root)["engine.rst"])


def test_a_difference_to_sphinx_stops_the_build_and_names_the_identifiers(root: Path) -> None:
    start = requirement_pages.read_pages(root)
    requirement_pages.compare(start, {"UN-1", "REQ-1", "REQ-2", "REQ-3", "REQ-4"})

    with pytest.raises(ExtensionError, match="only Sphinx found: REQ-5, REQ-6"):
        requirement_pages.compare(start, {"UN-1", *(f"REQ-{n}" for n in range(1, 7))})
    with pytest.raises(ExtensionError, match="only the test specification found: UN-1"):
        requirement_pages.compare(start, {"REQ-1", "REQ-2", "REQ-3", "REQ-4"})


def _collect(tmp_path: Path, *docstrings: str) -> list[testdocs.Specification]:
    tests = [f'def test_{n}():\n    """{text}\n    """\n' for n, text in enumerate(docstrings)]
    (tmp_path / "test_it.py").write_text("\n".join(tests), encoding="utf-8")
    return testdocs.collect_specifications(tmp_path, tmp_path)


def test_two_tests_with_one_identifier_are_an_error_that_names_both(tmp_path: Path) -> None:
    text = "Claim.\n\n    :test-id: T1\n    :verifies: REQ-1"

    with pytest.raises(ExtensionError, match="T1 .*::test_0 and .*::test_1"):
        _collect(tmp_path, text, text)


def test_the_fields_give_the_identifier_and_the_requirements_in_their_order(
    tmp_path: Path,
) -> None:
    text = "Claim.\n\n    Text.\n\n    :verifies: R2, R1\n    :test-id: T1\n    :verifies: R3"

    (spec,) = _collect(tmp_path, text, "No field, but :verifies: in a sentence.")

    assert (spec.test_id, spec.verifies) == ("T1", ("R2", "R1", "R3"))
    assert (spec.title, spec.body) == ("Claim.", "Text.")


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (":test-id: T1\n    :test-id: T2\n    :verifies: R1", "second identifier"),
        (":test-id:\n    :verifies: R1", "is empty"),
        (":test_id: T1\n    :verifies: R1", "':test_id: T1' is neither"),
        (":Test-ID: T1\n    :verifies: R1", "is neither"),
        ("test-id: T1\n    :verifies: R1", "is neither"),
        (":test-id T1\n    :verifies: R1", "is neither"),
        (":test-id: T1\n    :verfies: R1", "':verfies: R1' is neither"),
        (":verifies: R1", "has no identifier"),
        (":test-id: T1", "names no :verifies:"),
        (":test-id: T1\n    :verifies: R1,\n        R2", "a name is missing"),
        (":test-id: T1\n    :verifies: R1\n        R2", "'R2' is directly below a field"),
    ],
)
def test_a_field_in_another_form_is_an_error_that_names_the_test(
    tmp_path: Path, fields: str, message: str
) -> None:
    with pytest.raises(ExtensionError, match=f"test_it.py::test_0.*{message}"):
        _collect(tmp_path, f"Claim.\n\n    {fields}")


def test_every_requirement_of_this_project_is_found() -> None:
    start = requirement_pages.read_pages(testdocs.REQUIREMENTS_ROOT)
    found = [need.need_id for page in start.walk() for need in page.content.every_requirement()]

    texts = [p.read_text(encoding="utf-8") for p in testdocs.REQUIREMENTS_ROOT.rglob("*.rst")]
    written = [name for text in texts for name in re.findall(r"^ +:id: (\S+)$", text, re.M)]
    assert sorted(found) == sorted(written)


def test_a_page_that_is_no_longer_generated_is_removed(tmp_path: Path) -> None:
    testdocs.write_chapter(tmp_path, {"old/page.rst": "old", "same.rst": "same"})
    before = (tmp_path / "same.rst").stat().st_mtime_ns

    testdocs.write_chapter(tmp_path, {"new/page.rst": "new", "same.rst": "same"})

    left = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    assert left == ["new", "new/page.rst", "same.rst"]
    assert (tmp_path / "same.rst").stat().st_mtime_ns == before


@pytest.mark.parametrize("name", ["notes.rst", "engine.rst"], ids=["another", "same-name"])
def test_a_file_of_a_person_stops_the_build_and_nothing_changes(tmp_path: Path, name: str) -> None:
    testdocs.write_chapter(tmp_path, {"old.rst": "old"})
    (tmp_path / name).write_text("My notes.", encoding="utf-8")

    with pytest.raises(ExtensionError, match=f"{name} is not a generated page"):
        testdocs.write_chapter(tmp_path, {"engine.rst": "new"})

    assert (tmp_path / name).read_text(encoding="utf-8") == "My notes."
    assert (tmp_path / "old.rst").is_file()


def test_only_a_page_of_system_requirements_points_to_the_software_requirements(
    root: Path,
) -> None:
    text = "System\n======\n\n.. sys:: One\n   :id: SYS-1\n"
    (root / "needs.rst").write_text(text, encoding="utf-8")

    pages = _pages(root, _spec("T1", "SYS-1"))

    assert "Software requirements refine these items." in pages["needs.rst"]
    assert "refine these items" not in pages["engine.rst"]
