"""Verification suite for the tree of the links in ``edge show``.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

The expected trees are written out by hand, or they come from the second description of
the tree in ``tree_support``.
"""

from __future__ import annotations

import random

import pytest

from . import tree_support as support
from .tree_support import NEEDS, SHOW, TREE, not_yet, run, tree

NO_TREE = "edge show has no option for the tree"

#: The links of the example on the page of the requirements.
PAGE = [
    ("Refines", "SEG-A", "SEG-R1"),
    ("Refines", "SEG-C", "SEG-R1"),
    ("Refines", "SEG-B", "SEG-A"),
    ("Refines", "SEG-B", "SEG-R2"),
    ("Verifies", "SEG-T1", "SEG-B"),
]


def _refines(*pairs: str) -> list[support.Link]:
    """Links of the kind ``Refines``, each written as ``FROM>TO``."""
    return [("Refines", *pair.split(">")) for pair in pairs]


@not_yet(NO_TREE)
def test_the_tree_shows_where_the_links_are(tmp_path, capsys) -> None:
    """edge show prints the links as a tree, one line for each link.

    Five links of five items and two needs are affirmed. Then the text of one item changes.
    The option ``--tree`` of :cmd:`edge show` prints the two needs as root lines and each link
    under the item to which it points. Each line has the state of its link and names the
    changed end. An item with two parents stands under both, and its branch is written out
    once. The last line counts the links.

    :verifies: SEG-SREQ-570
    :verifies: SEG-SREQ-571
    :verifies: SEG-SREQ-572
    :verifies: SEG-SREQ-573
    :verifies: SEG-SREQ-574
    :verifies: SEG-SREQ-579
    :test-id: SEG-TS-806
    """
    world = support.build(tmp_path, PAGE, affirmed=PAGE, changed=["SEG-A"])

    assert tree(world, capsys).splitlines() == [
        "SEG-R1",
        "├── SEG-A (doublyOutdated, changed: SEG-A)",
        "│   └── SEG-B (directlyOutdated, changed: SEG-A)",
        "│       └── SEG-T1 Verifies (active)",
        "└── SEG-C (active)",
        "SEG-R2",
        "└── SEG-B (active) (see above)",
        "5 links, 2 need an affirmation",
    ]


def _any_graph(seed: int) -> tuple[random.Random, dict]:
    """A graph with several parents, cycles, all kinds, and links in every state."""
    dice = random.Random(seed)
    # The order of the numbers in the names is not the order of the names.
    items = [f"I-{number}" for number in dice.sample(range(1, 200), 14)]
    pairs = [(a, b) for at, a in enumerate(items) for b in items[:at]]
    links = [("Refines", *pair) for pair in dice.sample(pairs, 14)]
    links += [(kind, *dice.choice(pairs)) for kind in ("Verifies", "Implements") for _ in range(4)]
    # Affirmed links that a person judges cannot make a cycle, but evidence links can.
    links += [("Confirms", dice.choice(items), dice.choice(items)) for _ in range(6)]
    links = sorted(set(links))
    strong = [link for link in links if link[0] in support.STRONG]
    affirmed = dice.sample(strong, len(strong) * 3 // 4)
    return dice, {
        "links": links,
        "affirmed": affirmed,
        "withdrawn": affirmed[:1],
        "changed": dice.sample(items, 2),
        "missing": [dice.choice(affirmed)[2]],
    }


@not_yet(NO_TREE)
@pytest.mark.parametrize("seed", range(12))
def test_each_link_of_any_graph_has_its_line(seed: int, tmp_path, capsys) -> None:
    """The tree of any graph has one line for each selected link, in the right place.

    A graph comes from a random number. It has items with several parents, cycles through evidence
    links, links of four kinds, and links in every state. A second
    description of the tree takes the links from the machine-readable list of the same
    selection, and draws them. For the whole graph, for a kind, for a source, for a target,
    for a subtree, and for the links that need an affirmation, both trees are equal.

    :verifies: SEG-SREQ-570
    :verifies: SEG-SREQ-571
    :verifies: SEG-SREQ-572
    :verifies: SEG-SREQ-573
    :verifies: SEG-SREQ-574
    :verifies: SEG-SREQ-575
    :verifies: SEG-SREQ-576
    :verifies: SEG-SREQ-579
    :verifies: SEG-SREQ-583
    :test-id: SEG-TS-807
    """
    dice, graph = _any_graph(seed)
    world = support.build(tmp_path, **graph)
    kind, source, target = dice.choice(graph["links"])
    refined = dice.choice([link[2] for link in graph["links"] if link[0] == "Refines"])

    drawings = 0
    for options in (
        [],
        ["--kind", kind],
        ["--from", source],
        ["--to", target],
        ["--below", refined],
    ):
        if run(capsys, *SHOW, *world.place, *options)[0] == 2:
            continue
        links = support.listed(world, capsys, *options)
        assert tree(world, capsys, *options) == support.drawn(links)
        waiting = support.with_the_way(links)
        if waiting:
            assert tree(world, capsys, *options, NEEDS) == support.drawn(waiting)
        drawings += 1
    assert drawings >= 4


@not_yet(NO_TREE)
def test_the_order_of_the_input_does_not_count(tmp_path, capsys) -> None:
    """The tree is the same for every order of the items and the links in the input.

    The sources give the items and the links of a graph in five different orders. The tree is
    the same text each time, and its lines are in the order of the identifiers.

    :verifies: SEG-SREQ-575
    :test-id: SEG-TS-808
    """
    dice, graph = _any_graph(100)
    world = support.build(tmp_path, **graph)
    first = tree(world, capsys)
    assert first == support.drawn(support.listed(world, capsys))

    links, items = list(graph["links"]), support.items_of(graph["links"])
    for _ in range(4):
        dice.shuffle(links)
        dice.shuffle(items)
        present = [item for item in items if item not in graph["missing"]]
        support.write_store(world.store, present, links)
        assert tree(world, capsys) == first


@not_yet(NO_TREE)
def test_the_way_to_the_waiting_links_is_shown(tmp_path, capsys) -> None:
    """With only the links that need an affirmation, the tree also shows the way to them.

    A tree of three levels has one new link at its lowest level. With the option
    ``--needs-affirmation``, the tree holds this link and the two links on the way to it, each
    with its state. It holds no link beside the way, none below the new link and no other
    root. The last line counts the links on the way too.

    :verifies: SEG-SREQ-576
    :verifies: SEG-SREQ-579
    :test-id: SEG-TS-809
    """
    way = _refines("MID>TOP", "LOW>MID")
    beside = _refines("SIDE>TOP", "NEXT>MID", "UNDER>NEW", "OTHER>ROOT")
    world = support.build(tmp_path, [*way, *beside, *_refines("NEW>LOW")], affirmed=[*way, *beside])

    assert tree(world, capsys, NEEDS).splitlines() == [
        "TOP",
        "└── MID (transitivelySuspect)",
        "    └── LOW (transitivelySuspect)",
        "        └── NEW (pending)",
        "3 links, 1 needs an affirmation",
    ]


@not_yet(NO_TREE)
def test_a_selection_cuts_the_way(tmp_path, capsys) -> None:
    """A link on the way is shown only if it is selected.

    A new link stands under an affirmed link of another kind. The selection of one kind with
    the option ``--needs-affirmation`` gives a tree with the new link only. The item to which
    it points is the root line.

    :verifies: SEG-SREQ-576
    :verifies: SEG-SREQ-573
    :test-id: SEG-TS-810
    """
    above = ("Implements", "CODE", "TOP")
    world = support.build(tmp_path, [above, *_refines("NEW>CODE")], affirmed=[above])

    assert tree(world, capsys, NEEDS, "--kind", "Refines").splitlines() == [
        "CODE",
        "└── NEW (pending)",
        "1 link, 1 needs an affirmation",
    ]


@not_yet(NO_TREE)
def test_without_a_waiting_link_there_is_no_tree(tmp_path, capsys) -> None:
    """If no link needs an affirmation, edge show says so in place of the tree.

    Every link is affirmed. With ``--tree`` and ``--needs-affirmation``, :cmd:`edge show` gives
    the one line that it gives without ``--tree``, and exits with status 0. If every link
    waits, the tree is the same with and without ``--needs-affirmation``.

    :verifies: SEG-SREQ-576
    :verifies: SEG-SREQ-389
    :test-id: SEG-TS-811
    """
    quiet = support.build(tmp_path / "quiet", PAGE, affirmed=PAGE)
    answer = run(capsys, *TREE, *quiet.place, NEEDS)
    assert answer == run(capsys, *SHOW, *quiet.place, NEEDS)
    assert answer == (0, "no link needs an affirmation\n", "")

    new = support.build(tmp_path / "new", PAGE)
    assert tree(new, capsys, NEEDS) == tree(new, capsys)


@not_yet(NO_TREE)
def test_an_empty_selection_is_refused_as_in_the_list(tmp_path, capsys) -> None:
    """A selection that matches no link is refused with and without the tree.

    The selection names an item that the case does not have. With ``--tree``, :cmd:`edge show`
    gives the message and the exit status 2 that it gives without it.

    :verifies: SEG-SREQ-570
    :verifies: SEG-SREQ-103
    :test-id: SEG-TS-812
    """
    world = support.build(tmp_path, PAGE)

    for options in (["--from", "NOBODY"], ["--below", "NOBODY", NEEDS]):
        answer = run(capsys, *TREE, *world.place, *options)
        assert answer == run(capsys, *SHOW, *world.place, *options)
        assert answer[0] == 2


@not_yet(NO_TREE)
def test_a_cycle_hides_no_link(tmp_path, capsys) -> None:
    """The links of a cycle stand under a root line of their own.

    Two items point to each other with links of two kinds, and a third item points into the
    cycle. A fourth item points to itself. The tree has a root line for the first identifier
    of each cycle, in the order of all root lines. Each link has one line, and a second place
    of an item gets the words "(see above)".

    :verifies: SEG-SREQ-583
    :verifies: SEG-SREQ-574
    :verifies: SEG-SREQ-575
    :test-id: SEG-TS-813
    """
    links = [
        ("Refines", "D-TWO", "D-ONE"),
        ("Verifies", "D-ONE", "D-TWO"),
        ("Refines", "A-IN", "D-TWO"),
        ("Verifies", "B-SELF", "B-SELF"),
        ("Refines", "E-LOW", "C-ROOT"),
        ("Refines", "G-LOW", "F-ROOT"),
    ]
    world = support.build(tmp_path, links)

    assert tree(world, capsys).splitlines() == [
        "B-SELF",
        "└── B-SELF Verifies (pending) (see above)",
        "C-ROOT",
        "└── E-LOW (pending)",
        "D-ONE",
        "└── D-TWO (pending)",
        "    ├── A-IN (pending)",
        "    └── D-ONE Verifies (pending) (see above)",
        "F-ROOT",
        "└── G-LOW (pending)",
        "6 links, 6 need an affirmation",
    ]


@not_yet(NO_TREE)
def test_two_links_between_the_same_items_have_two_lines(tmp_path, capsys) -> None:
    """Links of several kinds between the same two items each have a line.

    Three links of three kinds start from one item and point to another. Their lines are in the
    order of the kinds. The branch of the item is written out under the first of them.

    :verifies: SEG-SREQ-570
    :verifies: SEG-SREQ-574
    :verifies: SEG-SREQ-575
    :test-id: SEG-TS-814
    """
    links = [(kind, "LOW", "TOP") for kind in ("Verifies", "Refines", "Implements")]
    world = support.build(tmp_path, [*links, *_refines("LEAF>LOW")], affirmed=links[:1])

    assert tree(world, capsys).splitlines() == [
        "TOP",
        "├── LOW Implements (pending)",
        "│   └── LEAF (pending)",
        "├── LOW (pending) (see above)",
        "└── LOW Verifies (transitivelySuspect) (see above)",
        "4 links, 3 need an affirmation",
    ]


@not_yet(NO_TREE)
def test_missing_items_and_withdrawn_links_are_in_the_tree(tmp_path, capsys) -> None:
    """The tree shows a link with a missing end as broken, and a withdrawn link as pending.

    The case has a link whose target is absent, a link whose source is absent, and a link whose
    affirmation was withdrawn. Each missing item stands in the tree with its identifier. The
    broken links do not count as links that need an affirmation, but the withdrawn link does.
    None of the three has a changed end, although the texts of the other ends have changed.

    :verifies: SEG-SREQ-571
    :verifies: SEG-SREQ-572
    :verifies: SEG-SREQ-579
    :test-id: SEG-TS-815
    """
    links = _refines("LOW>GONE", "LOST>TOP", "BACK>TOP")
    world = support.build(
        tmp_path,
        links,
        affirmed=links,
        withdrawn=links[2:],
        changed=["LOW", "TOP"],
        missing=["GONE", "LOST"],
    )

    assert tree(world, capsys).splitlines() == [
        "GONE",
        "└── LOW (broken)",
        "TOP",
        "├── BACK (pending)",
        "└── LOST (broken)",
        "3 links, 1 needs an affirmation",
    ]


@not_yet(NO_TREE)
def test_evidence_links_are_in_the_tree_only_if_selected(tmp_path, capsys) -> None:
    """The tree has the evidence links that the selection has, and they need no affirmation.

    A result confirms a requirement that is new. Without a selection, the tree shows both links
    and counts only the new requirement as one that needs an affirmation. The selection of the
    kind ``Refines`` leaves the result out. The result alone gives a tree in which no link
    needs an affirmation. With ``--needs-affirmation``, the result is not in the tree.

    :verifies: SEG-SREQ-570
    :verifies: SEG-SREQ-576
    :verifies: SEG-SREQ-579
    :test-id: SEG-TS-816
    """
    world = support.build(tmp_path, [*_refines("LOW>TOP"), ("Confirms", "RESULT", "LOW")])
    links = support.listed(world, capsys)
    state = links["Confirms", "RESULT", "LOW"].state
    refinement = ["TOP", "└── LOW (pending)"]

    assert tree(world, capsys).splitlines() == [
        *refinement,
        f"    └── RESULT Confirms ({state})",
        "2 links, 1 needs an affirmation",
    ]
    only = [*refinement, "1 link, 1 needs an affirmation"]
    assert tree(world, capsys, "--kind", "Refines").splitlines() == only
    assert tree(world, capsys, NEEDS).splitlines() == only
    assert tree(world, capsys, "--kind", "Confirms").splitlines() == [
        "LOW",
        f"└── RESULT Confirms ({state})",
        "1 link, no link needs an affirmation",
    ]


@not_yet(NO_TREE)
@pytest.mark.parametrize(("number", "waiting"), [(1, 0), (1, 1), (2, 0), (2, 1), (2, 2)])
def test_the_last_line_counts_the_links(number: int, waiting: int, tmp_path, capsys) -> None:
    """The last line counts the links of the tree and the links that need an affirmation.

    A case has one or two links, and none, one or both are new. The last line gives both
    numbers, with "link" or "links" and with "needs" or "need". If no link is new, it says that
    no link needs an affirmation.

    :verifies: SEG-SREQ-579
    :test-id: SEG-TS-817
    """
    links = _refines("A>TOP", "B>TOP")[:number]
    world = support.build(tmp_path, links, affirmed=links[waiting:])

    count = {1: "1 link", 2: "2 links"}[number]
    need = {
        0: "no link needs an affirmation",
        1: "1 needs an affirmation",
        2: "2 need an affirmation",
    }[waiting]
    assert tree(world, capsys).splitlines()[-1] == f"{count}, {need}"


@not_yet(NO_TREE)
@pytest.mark.parametrize(
    ("options", "named"),
    [
        (["--verbose"], ["--verbose"]),
        (["-v"], ["--verbose"]),
        (["--json"], ["--json"]),
        (["--json", NEEDS], ["--json"]),
    ],
    ids=" ".join,
)
def test_the_tree_has_no_verbose_and_no_machine_readable_form(
    options, named, tmp_path, capsys
) -> None:
    """edge show refuses the tree together with the verbose or the machine-readable form.

    :cmd:`edge show` gets ``--tree`` with ``--verbose`` or with ``--json``. It exits with
    status 2, names both options, and prints no line of a tree.

    :verifies: SEG-SREQ-580
    :test-id: SEG-TS-818
    """
    world = support.build(tmp_path, PAGE)

    status, out, err = run(capsys, *TREE, *world.place, *options)

    text = out + err
    assert status == 2
    assert all(option in text for option in ["--tree", *named]), text
    assert "unrecognized" not in text
    assert "SEG-T1" not in text


@not_yet(NO_TREE)
def test_many_ways_to_an_item_give_one_branch(tmp_path, capsys) -> None:
    """The tree of items with many ways to the top stays small.

    A graph has thirty levels of two items, and each item points to both items above it. So
    the lowest item has more than a hundred million ways to the top. The lowest link is new.
    The tree has one line for each link, also with ``--needs-affirmation``.

    :verifies: SEG-SREQ-574
    :verifies: SEG-SREQ-576
    :test-id: SEG-TS-819
    """
    links = [
        ("Refines", f"L{level:02d}-{a}", f"L{level - 1:02d}-{b}")
        for level in range(1, 30)
        for a in "AB"
        for b in "AB"
    ]
    world = support.build(tmp_path, links)

    text = tree(world, capsys)

    assert text == support.drawn(support.listed(world, capsys))
    assert text == tree(world, capsys, NEEDS)
    assert text.count("\n") == len(links) + 3
