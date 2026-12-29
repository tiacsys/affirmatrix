"""A repeated build of the documentation shows the same as a clean one."""

from __future__ import annotations

import io
import json
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

pytest.importorskip("sphinx_needs")

from sphinx.application import Sphinx

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "doc" / "_extensions"))

import docrefs  # noqa: E402

#: sphinx-needs uses parts of Sphinx and docutils that they will remove later.
pytestmark = pytest.mark.filterwarnings(
    "ignore::DeprecationWarning", "ignore::PendingDeprecationWarning"
)

REGISTRY = {"documents": [{"id": "tests", "needs": True}, {"id": "report"}]}
Build = Callable[..., tuple[str, str]]


@pytest.fixture
def build(tmp_path: Path) -> Build:
    """Build two pages in the same folders as the time before: the first page and the warnings."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "conf.py").touch()

    def run(first: str, second: str = "", **config: object) -> tuple[str, str]:
        for name, text in (("index", first), ("second", second)):
            page = f":orphan:\n\n{name}\n======\n\n{text}\n"
            (source / f"{name}.rst").write_text(page, encoding="utf-8")
        warnings = io.StringIO()
        out = tmp_path / "out"
        needs = {"needs_id_regex": "^[A-Z0-9-]+", "needs_types": NEEDS, "needs_links": LINKS}
        extensions = {"extensions": ["sphinx_needs", "docrefs", "testdocs"]}
        app = Sphinx(
            *(source, source, out, tmp_path / "doctrees", "html"),
            confoverrides=extensions | needs | config,
            status=None,
            warning=warnings,
        )
        app.build()
        return (out / "index.html").read_text(encoding="utf-8"), warnings.getvalue()

    return run


NEEDS = [
    {"directive": name, "title": name, "prefix": "", "color": "#fff", "style": "node"}
    for name in ("sreq", "tspec")
]
LINKS = {"verifies": {"incoming": "is verified by", "outgoing": "verifies"}}


def _export(root: Path, needs: dict[str, dict]) -> Path:
    path = root / "tests" / "html" / "needs.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    needs = {name: {"id": name, "type": "tspec", "content": "", **n} for name, n in needs.items()}
    document = {"current_version": "1", "versions": {"1": {"needs": needs}}}
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_a_need_can_move_to_a_page_that_is_read_before_its_old_page(build: Build) -> None:
    need = ".. sreq:: One\n   :id: REQ-1\n"
    build("", need)

    page, warnings = build(need, "Nothing.")

    assert 'id="REQ-1"' in page
    assert "already exists" not in warnings


def test_a_need_that_another_document_no_longer_has_goes_away(build: Build, tmp_path: Path) -> None:
    requirement = ".. sreq:: One\n   :id: REQ-1\n"
    both = {
        name: {"title": name, "docname": "index", "verifies": ["REQ-1"]} for name in ("T1", "T2")
    }
    path = _export(tmp_path, both)
    source = {"base_url": "http://localhost", "json_path": str(path)}
    before, _ = build(requirement, needs_external_needs=[source])
    assert "#T1" in before and "#T2" in before

    _export(tmp_path, {"T2": both["T2"]})
    after, warnings = build(requirement + "\nNew.\n", needs_external_needs=[source])

    assert "#T1" not in after and "#T2" in after
    assert "already exists" not in warnings


@pytest.mark.parametrize(
    ("change", "is_seen"),
    [
        ({"docname": "other"}, True),
        ({"title": "New"}, True),
        ({"verifies": ["REQ-2"]}, True),
        ({"content": "New"}, False),
        ({"verifies_back": ["REQ-2"]}, False),
    ],
    ids=["page", "title", "links", "text", "backlinks"],
)
def test_the_other_documents_see_what_their_pages_show_of_a_need(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict, is_seen: bool
) -> None:
    monkeypatch.setenv("AFFIRMATRIX_DOC_DEPLOY", str(tmp_path))
    need = {"docname": "engine", "title": "Old", "content": "Old", "verifies": ["REQ-1"]}

    _export(tmp_path, {"T1": need})
    before = docrefs.need_digest(REGISTRY, "report")
    _export(tmp_path, {"T1": need | change})

    assert (docrefs.need_digest(REGISTRY, "report") != before) == is_seen
