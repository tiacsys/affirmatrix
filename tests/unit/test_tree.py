"""The calculation of the tree of links, apart from its text, and texts that no command gives.

The specifications compare the whole output with a second description of the tree. These
tests cover the parts on their own.
"""

from __future__ import annotations

import pytest

from affirmatrix.cli import _colour, _outcome, _tree
from affirmatrix.cli._tree import Line, Link


def _links(*pairs: str, waits: str = "") -> list[Link]:
    """Links of the kind ``Refines``, each written as ``FROM>TO``."""
    ends = [pair.split(">") for pair in pairs]
    return [
        Link(source, target, "Refines", "active", waits=f"{source}>{target}" in waits.split())
        for source, target in ends
    ]


def _text(*links: Link, colours: _colour.Colours = _colour.OFF) -> list[str]:
    return list(_tree.text_lines(links, lambda _: None, colours, "utf-8"))


def _shape(links: list[Link]) -> list[tuple[int, str, bool]]:
    return [(line.level, line.item, line.above) for line in _tree.arrange(links)]


def test_a_line_says_where_it_stands() -> None:
    links = _links("B>A", "C>A", "D>B")
    to_b, to_c, to_d = links

    assert list(_tree.arrange(links)) == [
        Line("A"),
        Line("B", to_b, 1),
        Line("D", to_d, 2, last=True),
        Line("C", to_c, 1, last=True),
    ]


def test_a_branch_is_written_under_its_first_line() -> None:
    assert _shape(_links("C>A", "C>B", "D>C", "D>B")) == [
        (0, "A", False),
        (1, "C", False),
        (2, "D", False),
        (0, "B", False),
        (1, "C", True),
        (1, "D", False),
    ]


def test_the_roots_of_cycles_stand_in_the_order_of_all_roots() -> None:
    """Two cycles, the second one above the first, and a root between them."""
    links = _links("Z>Y", "Y>Z", "A>B", "B>A", "Y>A", "M>N")

    assert [item for level, item, _ in _shape(links) if level == 0] == ["A", "N"]
    assert len(_shape(links)) == len(links) + 2


def test_the_way_leads_from_the_waiting_links_to_the_top() -> None:
    links = _links("A>TOP", "B>A", "C>B", "D>C", "SIDE>A", waits="C>B")

    kept = _tree.with_the_way(links)

    assert [(link.source, link.on_the_way) for link in kept] == [
        ("A", True),
        ("B", True),
        ("C", False),
    ]


def test_the_way_around_a_cycle_ends() -> None:
    links = _links("A>B", "B>A", "C>A", waits="C>A")

    assert [link.source for link in _tree.with_the_way(links)] == ["A", "B", "C"]
    assert _tree.with_the_way(_links("A>B", "B>A")) == []


def test_a_link_to_itself_names_its_changed_item_once() -> None:
    link = Link("A", "A", "Verifies", "doublyOutdated", ("A", "A"), waits=True)

    assert _text(link) == [
        "A",
        "└── A Verifies (doublyOutdated, changed: A) (see above)",
        "1 link, 1 needs an affirmation",
    ]


@pytest.mark.parametrize("state", ["active", "transitivelySuspect", "broken"])
def test_a_link_on_the_way_is_dim_unless_it_is_broken(state: str) -> None:
    colours = _colour.Colours({_colour.MATCHING: "dim"})
    link = Link("A", "TOP", "Refines", state, on_the_way=True)

    text = f"A ({state})"
    right = text if state == "broken" else f"\x1b[2m{text}\x1b[0m"
    assert _text(link, colours=colours)[1] == f"└── {right}"


def test_a_title_of_white_space_is_no_title() -> None:
    lines = _tree.text_lines(_links("A>B"), {"A": " ", "B": "Top"}.get, _colour.OFF, "utf-8")

    assert list(lines)[:2] == ["B Top", "└── A (active)"]


def test_a_very_deep_tree_needs_no_deep_calls() -> None:
    links = _links(*(f"{number + 1:06d}>{number:06d}" for number in range(100_000)))
    links[-1] = Link("100000", "099999", "Refines", "pending", waits=True)

    assert sum(1 for _ in _tree.arrange(_tree.with_the_way(links))) == 100_001


def test_signs_that_an_encoding_cannot_show_are_escaped() -> None:
    assert _outcome.encodable("°C Ω 🔥", "latin-1") == "°C \\u03a9 \\U0001f525"
    assert _outcome.encodable("°C Ω 🔥", "utf-8") == "°C Ω 🔥"
