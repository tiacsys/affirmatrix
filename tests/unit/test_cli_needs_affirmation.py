"""The group headers of ``edge show --needs-affirmation``, and what it reads.

The specifications cover which edges the option shows and that the selection of
a group selects the edges of the group. These tests cover the words of a header,
the order and the quoting of its selection, and the reads for edges that are
not shown.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from affirmatrix import case
from affirmatrix.cli import _colour, _edge, _selector, main
from affirmatrix.sources.store import StoreLoader


def _rows(*edges: tuple[str, str]) -> list[dict[str, object]]:
    return [
        {"from": source, "to": target, "kind": "Refines", "state": "pending"}
        for source, target in edges
    ]


def test_a_header_counts_its_links_in_the_singular_and_the_plural(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _edge._print_groups(
        _rows(("A", "X"), ("B", "X"), ("A", "Y")), _selector.Selector(), _colour.OFF
    )

    out = capsys.readouterr().out
    assert out.startswith("A: 2 links need an affirmation (--from A)\n")
    assert "\n\nB: 1 link needs an affirmation (--from B)\n" in out
    assert out.index("A --[Refines]--> Y") < out.index("B --[Refines]--> X")


def test_the_selection_of_a_group_has_a_fixed_order_and_is_quoted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    selector = _selector.Selector(kind="Refines", to_id="it's", below="TOP")

    _edge._print_groups(_rows(("A B", "it's")), selector, _colour.OFF)

    header = capsys.readouterr().out.splitlines()[0]
    assert header == (
        "A B: 1 link needs an affirmation "
        """(--kind Refines --below TOP --from 'A B' --to 'it'"'"'s')"""
    )


def test_nothing_is_read_for_an_edge_that_is_not_shown(
    tmp_path: Path,
    would_be_store_copy: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """With every selected edge active, the review events are not read at all."""
    root = tmp_path / "case"
    case.AffirmationStore(root=root).initialize()
    place = ["--case", str(root), "--current", str(would_be_store_copy)]
    one = ["--kind", "Refines", "--from", "SEG-SREQ-001", "--to", "SEG-SYS-001"]
    judgement = ["--role", "Reviewer", "--reason", "", "--revision", "a" * 40]
    assert main(["edge", "affirm", *place, *one, *judgement]) == 0
    capsys.readouterr()

    def refuse(self: case.AffirmationStore) -> None:
        raise AssertionError("the review events are read")

    monkeypatch.setattr(case.AffirmationStore, "latest_review_events", refuse)

    assert main(["edge", "show", *place, *one, "--needs-affirmation"]) == 0
    assert capsys.readouterr().out == "no link needs an affirmation\n"


@pytest.mark.parametrize("extra", [[], ["-v"]], ids=["plain", "verbose"])
def test_the_current_content_is_read_only_for_the_verbose_rendering_of_a_shown_edge(
    extra: list[str],
    tmp_path: Path,
    would_be_store_copy: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "case"
    case.AffirmationStore(root=root).initialize()
    reads: list[str] = []
    content = StoreLoader.content

    def counting(self: StoreLoader, local_id: str, hash_name: str) -> bytes | None:
        reads.append(local_id)
        return content(self, local_id, hash_name)

    monkeypatch.setattr(StoreLoader, "content", counting)
    place = ["--case", str(root), "--current", str(would_be_store_copy)]
    one = ["--kind", "Refines", "--from", "SEG-SREQ-001", "--to", "SEG-SYS-001"]

    assert main(["edge", "show", *place, *one, "--needs-affirmation", *extra]) == 0

    assert sorted(reads) == (["SEG-SREQ-001", "SEG-SYS-001"] if extra else [])
