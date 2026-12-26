"""Verification suite for ``edge show --needs-affirmation`` and the shared differences.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Each
test builds a would-be store over a git repository in ``tmp_path`` (see
``needs_affirmation_support``).

The world of every state holds edges that need an affirmation: pending,
directly outdated and doubly outdated strong edges. It also holds transitively
suspect, active and broken edges, and evidence edges. The requirement ``PEND``
is the source of two edges that need an affirmation and of one that does not.
"""

from __future__ import annotations

import json

import pytest

from affirmatrix.cli import main

from . import edge_diff_support as diff
from . import extraction_support as base
from . import needs_affirmation_support as support

pytestmark = base.requires_git

_STRICT_NARROW = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-388: edge show does not know --needs-affirmation"
)
_STRICT_NONE = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-389: nothing says that no edge needs an affirmation"
)
_STRICT_NO_MATCH = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-103: edge show does not know --needs-affirmation"
)
_STRICT_GROUPS = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-390: the text does not group the edges by their source"
)
_STRICT_ONCE = pytest.mark.xfail(
    strict=True, reason="SEG-SREQ-391: the same line differences are rendered for every endpoint"
)

_SELECTORS = [
    ["--below", "SYS"],
    ["--below", "TRANS"],
    ["--from", "PEND"],
    ["--to", "SYS"],
    ["--kind", "Refines"],
    ["--kind", "Implements", "--to", "DBL"],
]
_NONE_NEEDED = [
    ["--kind", "Confirms"],
    ["--from", "ACT"],
    ["--from", "TRANS"],
    ["--from", "DANG"],
    ["--below", "SYS", "--from", "ACT"],
    ["--to", "SYS-3"],
]


def _inside(edge: support.Edge, selector: list[str]) -> bool:
    """Whether a selector of ``_SELECTORS`` admits the edge of the world of every state."""
    kind, source, target = edge
    given = dict(zip(selector[::2], selector[1::2], strict=True))
    below = {
        "SYS": {"SYS", "PEND", "OUT", "DBL", "TRANS", "ACT"},
        "TRANS": {"TRANS"},
    }
    if "--below" in given:
        members = below[given["--below"]]
        if target not in members or (kind == "Refines" and source not in members):
            return False
    return (
        given.get("--kind", kind) == kind
        and given.get("--from", source) == source
        and given.get("--to", target) == target
    )


# --- the selection (SEG-SREQ-388) ---------------------------------------------


@_STRICT_NARROW
def test_the_report_holds_only_the_edges_that_need_an_affirmation(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With --needs-affirmation, the JSON report holds the affirmable edges only.

    The case holds edges in every state and evidence edges. The report with the
    option holds the pending, directly outdated and doubly outdated strong
    edges, and no other edge. Each of its rows is the row of the report without
    the option, with its comparison and its last affirmation.

    :verifies: SEG-SREQ-388
    :test-id: SEG-TS-490
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)
    everything = support.rows(world, capsys)

    narrowed = support.rows(world, capsys, support.OPTION)

    assert {edge: row["state"] for edge, row in narrowed.items()} == support.NEEDING
    assert narrowed == {edge: everything[edge] for edge in support.NEEDING}
    assert "comparison" in narrowed[("Refines", "OUT", "SYS")]
    assert "recordedInCaseHistory" in narrowed[("Refines", "OUT", "SYS")]


@_STRICT_NARROW
def test_the_text_lists_only_the_edges_that_need_an_affirmation(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With --needs-affirmation, the text lists the affirmable edges and their details.

    The case holds edges in every state and evidence edges. The text with the
    option has one edge line for each pending, directly outdated and doubly
    outdated strong edge, and none for another edge. The lines that follow an
    edge line are those of the text without the option.

    :verifies: SEG-SREQ-388
    :test-id: SEG-TS-491
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)
    everything = support.blocks(support.text_of_show(world, capsys))

    narrowed = support.blocks(support.text_of_show(world, capsys, support.OPTION))

    assert set(narrowed) == set(support.NEEDING)
    for edge, details in narrowed.items():
        assert details == everything[edge], edge
    assert any("→" in line for line in narrowed[("Refines", "OUT", "SYS")])


@_STRICT_NARROW
@pytest.mark.parametrize("selector", _SELECTORS, ids=" ".join)
def test_the_option_narrows_what_the_selector_selects(
    selector: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--needs-affirmation narrows the edges that the selector selects.

    The case holds edges in every state. Edge show runs with the option and
    with a selector of --below, --from, --to or --kind. The JSON report and the
    text hold the edges that the selector selects and that need an
    affirmation, and no other edge.

    :verifies: SEG-SREQ-388
    :test-id: SEG-TS-492
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)
    expected = {edge for edge in support.NEEDING if _inside(edge, selector)}
    assert expected

    narrowed = support.rows(world, capsys, support.OPTION, *selector)
    text = support.text_of_show(world, capsys, support.OPTION, *selector)

    assert set(narrowed) == expected
    assert set(support.blocks(text)) == expected


def test_without_the_option_edge_show_holds_every_edge(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without --needs-affirmation, edge show holds the edges of every state.

    The case holds edges in every state and evidence edges. The JSON report and
    the text without the option hold every one of them, each with its state.

    :verifies: SEG-SREQ-388
    :test-id: SEG-TS-493
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)

    report = support.rows(world, capsys)
    text = support.text_of_show(world, capsys)

    states = {edge: row["state"] for edge, row in report.items()}
    assert set(states) == set(support.ALL_EDGES)
    expected = {**support.NEEDING, **support.NOT_NEEDING}
    assert {edge: states[edge] for edge in expected} == expected
    assert set(support.blocks(text)) == set(support.ALL_EDGES)


@pytest.mark.parametrize(
    ("verb", "extra"),
    [
        (("edge", "affirm"), ["--role", "Reviewer", "--reason", "checked"]),
        (("case", "remove"), []),
    ],
    ids=["edge affirm", "case remove"],
)
def test_no_other_verb_takes_the_option(
    verb: tuple[str, str],
    extra: list[str],
    tmp_path,
    capsys,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """edge affirm and case remove do not accept --needs-affirmation.

    The case holds edges in every state. The verb runs with the option and with
    a selector that matches an edge. The run ends in a usage error with exit
    status 2, and every file of the case is byte for byte as before.

    :verifies: SEG-SREQ-388
    :test-id: SEG-TS-494
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)
    before = base.snapshot(world.case)
    argv = support.arguments(world, verb, "--from", "OUT", support.OPTION, *extra)

    with pytest.raises(SystemExit) as stop:
        main(argv)

    assert stop.value.code == 2
    assert support.OPTION in capsys.readouterr().err
    assert base.snapshot(world.case) == before


# --- no edge needs one (SEG-SREQ-389) -----------------------------------------


@_STRICT_NONE
@pytest.mark.parametrize("selector", _NONE_NEEDED, ids=" ".join)
def test_the_text_says_that_no_edge_needs_an_affirmation(
    selector: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A selection with edges of which none is affirmable says so and exits with status 0.

    The selector selects at least one edge and only edges that are active,
    transitively suspect, broken or evidence. Edge show with the option says
    that no edge needs an affirmation, lists no edge and exits with status 0.

    :verifies: SEG-SREQ-389
    :test-id: SEG-TS-495
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)
    assert support.rows(world, capsys, *selector)

    status, text = support.show(world, capsys, support.OPTION, *selector)

    assert status == 0, text
    assert support.says_that_none_needs(text)
    assert support.blocks(text) == {}


@_STRICT_NARROW
@pytest.mark.parametrize("selector", _NONE_NEEDED, ids=" ".join)
def test_the_report_of_a_selection_without_such_an_edge_is_empty(
    selector: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A selection without an affirmable edge gives an empty list in JSON and status 0.

    The selector selects edges of which none is affirmable. The JSON report
    with the option has an empty list ``edges``, and the exit status is 0.

    :verifies: SEG-SREQ-389
    :test-id: SEG-TS-496
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)

    assert support.rows(world, capsys, support.OPTION, *selector) == {}


@_STRICT_NO_MATCH
@pytest.mark.parametrize("rendering", [[], ["--json"]], ids=["text", "json"])
def test_a_selector_that_matches_no_edge_still_cannot_be_judged(
    rendering: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A selector that matches no edge exits with status 2 also with the option.

    The selector names a source that no edge has. Edge show with the option
    says that the selector matched no edge and exits with status 2.

    :verifies: SEG-SREQ-103
    :test-id: SEG-TS-497
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)

    status, text = support.show(world, capsys, support.OPTION, "--from", "NOBODY", *rendering)

    assert status == 2
    assert "matched no edge" in text


# --- groups (SEG-SREQ-390) ----------------------------------------------------

_GIVEN = [[], ["--below", "SYS"], ["--kind", "Refines", "--to", "SYS"], ["--from", "PEND"]]
_GIVEN_IDS = ["no selector", "below", "kind and to", "from"]


@_STRICT_GROUPS
@pytest.mark.parametrize("rendering", [[], ["-v"]], ids=["plain", "verbose"])
@pytest.mark.parametrize("given", _GIVEN, ids=_GIVEN_IDS)
def test_the_text_groups_the_edges_by_their_source(
    given: list[str], rendering: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The text has one group for each source, and each group states its number of edges.

    The case holds edges in every state. In the text with the option, every
    listed edge is in exactly one group, every edge of a group has the source
    that the group names, no two groups name one source, and the stated number
    is the number of edges of the group. The text holds the same edges as the
    JSON report.

    :verifies: SEG-SREQ-390
    :test-id: SEG-TS-498
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)
    expected = set(support.rows(world, capsys, support.OPTION, *given))

    found = support.groups(support.text_of_show(world, capsys, support.OPTION, *given, *rendering))

    listed = [edge for group in found for edge in group.edges]
    assert sorted(listed) == sorted(expected)
    assert sorted(group.source for group in found) == sorted({edge[1] for edge in expected})
    for group in found:
        assert {edge[1] for edge in group.edges} == {group.source}
        assert group.count == len(group.edges)


@_STRICT_GROUPS
@pytest.mark.parametrize("given", _GIVEN, ids=_GIVEN_IDS)
def test_the_selection_that_a_group_states_shows_its_edges(
    given: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The selection that a group states selects exactly the edges of that group.

    Edge show runs with the option, without a selector, with --below, with
    --from, or with --kind and --to. For each group, edge show runs again with the option and
    the selection that the group states. That run holds exactly the edges of
    the group. The stated selection keeps the given fields and adds the source.

    :verifies: SEG-SREQ-390
    :test-id: SEG-TS-499
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)

    found = support.groups(support.text_of_show(world, capsys, support.OPTION, *given))

    for group in found:
        stated = dict(zip(group.selection[::2], group.selection[1::2], strict=True))
        assert stated == {**dict(zip(given[::2], given[1::2], strict=True)), "--from": group.source}
        again = support.rows(world, capsys, support.OPTION, *group.selection)
        assert sorted(again) == sorted(group.edges), group.selection


@_STRICT_NARROW
def test_the_machine_readable_report_has_no_groups(
    tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The JSON report with the option is one list of edges, without groups.

    The report with the option has the key ``edges`` and no other key. Each
    entry of the list is an edge with its source, target, kind and state.

    :verifies: SEG-SREQ-390
    :test-id: SEG-TS-500
    """
    world = support.state_world(tmp_path, monkeypatch, capsys)

    status, text = support.show(world, capsys, support.OPTION, "--json")

    assert status == 0
    report = json.loads(text)
    assert list(report) == ["edges"]
    assert all({"from", "to", "kind", "state"} <= set(row) for row in report["edges"])
    assert len(report["edges"]) == len(support.NEEDING)


# --- the same differences once (SEG-SREQ-391) ---------------------------------


def _with_and_without(reason_without: pytest.MarkDecorator | None = _STRICT_ONCE):
    """Run without and with the option. Without it, the mark is ``reason_without``."""
    marks = [] if reason_without is None else [reason_without]
    return pytest.mark.parametrize(
        "option",
        [
            pytest.param([], marks=marks, id="all edges"),
            pytest.param([support.OPTION], marks=_STRICT_ONCE, id="needs affirmation"),
        ],
    )


def _shared(tmp_path, capsys, monkeypatch, others: list[support.Edge]) -> diff.World:
    """REQ-A refines SYS, and ``others`` also name REQ-A. All are affirmed; then REQ-A changes."""
    edges = [("Refines", "A", "SYS"), *others]
    nodes = {"A": "Requirement", "SYS": "Requirement"}
    for _, source, target in others:
        nodes.setdefault(source, "Implementation" if source.startswith("pkg") else "Requirement")
        nodes.setdefault(target, "Requirement")
    world = support.build(tmp_path, monkeypatch, nodes=nodes, edges=edges)
    support.affirm(world, capsys, *edges)
    world.change(support.requirement("A"))
    return world


def _assert_once(text: str, path: str, further: int) -> None:
    """The differences of ``path`` are in the text once, then ``further`` references to them."""
    assert len(support.line_numbers(text, diff.new_line(path))) == 1, text
    assert diff.removed(text).count(diff.old_line(path)) == 1, text
    references = support.reference_lines(text, path)
    assert len(references) == further, text
    assert all(number > support.line_numbers(text, diff.new_line(path))[0] for number in references)


@_with_and_without()
@pytest.mark.parametrize(
    "others",
    [
        [("Refines", "A", "SYS-2"), ("Refines", "A", "SYS-3")],
        [("Implements", "pkg.fn", "A")],
    ],
    ids=["one source", "two sources"],
)
def test_edges_that_share_a_changed_endpoint_show_its_differences_once(
    others: list[support.Edge],
    option: list[str],
    tmp_path,
    capsys,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The differences of a shared changed endpoint are rendered once and referred to.

    Two or three edges name the requirement A, as their source or also as their
    target, and then A changes. The verbose text, with and without
    --needs-affirmation, shows the differences of the file of A once. For every
    further endpoint it has one line that names the file and refers to them.

    :verifies: SEG-SREQ-391
    :test-id: SEG-TS-501
    """
    world = _shared(tmp_path, capsys, monkeypatch, others)

    text = support.text_of_show(world, capsys, *option, "-v")

    _assert_once(text, support.requirement("A"), len(others))


@_with_and_without()
def test_both_ends_of_an_edge_in_one_changed_file_show_it_once(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two ends of one edge that are in the same changed file show its differences once.

    The two requirements of a Refines edge are in one file. The edge is
    affirmed and then the file changes. The verbose text shows the differences
    once, and for the second end one line that names the file and refers to
    them.

    :verifies: SEG-SREQ-391
    :test-id: SEG-TS-502
    """
    edge = ("Refines", "A", "SYS")
    shared = "requirement/both.txt"
    world = support.build(
        tmp_path,
        monkeypatch,
        nodes={"A": "Requirement", "SYS": "Requirement"},
        edges=[edge],
        paths={"A": shared, "SYS": shared},
    )
    support.affirm(world, capsys, edge)
    world.change(shared)

    text = support.text_of_show(world, capsys, *option, "-v")

    _assert_once(text, shared, 1)


@_with_and_without()
def test_the_same_differences_from_two_revisions_are_rendered_once(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Equal differences of one file since two affirmed revisions are rendered once.

    One edge from A is affirmed. Then a commit changes another file, and a
    second edge from A is affirmed at the new revision. Then A changes. The
    file of A was the same at both revisions, so the verbose text shows the
    differences once and refers to them for the second edge.

    :verifies: SEG-SREQ-391
    :test-id: SEG-TS-503
    """
    first, second = ("Refines", "A", "SYS"), ("Refines", "A", "SYS-2")
    nodes = dict.fromkeys(["A", "SYS", "SYS-2"], "Requirement")
    world = support.build(tmp_path, monkeypatch, nodes=nodes, edges=[first, second])
    support.affirm(world, capsys, first)
    base.write(world.content, "unrelated.txt", "another file\n")
    base.commit_all(world.content, "an unrelated change")
    support.affirm(world, capsys, second)
    path = support.requirement("A")
    world.change(path)

    report = support.rows(world, capsys, "-v")
    text = support.text_of_show(world, capsys, *option, "-v")

    assert len({row["beforeContent"]["from"]["revision"] for row in report.values()}) == 2
    _assert_once(text, path, 1)


@_with_and_without(None)
def test_different_differences_of_one_file_are_both_rendered_in_full(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two different differences of one file are both rendered in full.

    One edge from A is affirmed. Then line 2 of the file of A is changed and
    committed, and a second edge from A is affirmed. Then line 30 changes. The
    differences since the first affirmation hold both lines, and those since
    the second hold line 30 only. The verbose text renders both in full, so the
    change of line 30 occurs twice, and it refers to none of them.

    :verifies: SEG-SREQ-391
    :test-id: SEG-TS-504
    """
    first, second = ("Refines", "A", "SYS"), ("Refines", "A", "SYS-2")
    nodes = dict.fromkeys(["A", "SYS", "SYS-2"], "Requirement")
    world = support.build(tmp_path, monkeypatch, nodes=nodes, edges=[first, second])
    path = support.requirement("A")
    lines = diff.lines_of(path)
    support.affirm(world, capsys, first)
    early = f"{lines[diff.FAR - 1]} CHANGED"
    lines[diff.FAR - 1] = early
    world.write(path, diff.text_of(lines))
    base.commit_all(world.content, "change line 2")
    support.affirm(world, capsys, second)
    lines[diff.CHANGED - 1] = diff.new_line(path)
    world.write(path, diff.text_of(lines))

    text = support.text_of_show(world, capsys, *option, "-v")

    assert len(support.line_numbers(text, diff.new_line(path))) == 2, text
    assert len(support.line_numbers(text, early)) == 1, text
    assert support.reference_lines(text, path) == []


@_with_and_without(None)
def test_two_files_with_their_own_differences_are_both_rendered_in_full(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two files whose differences read alike are both rendered in full.

    The files of the requirements A and B hold the same text and get the same
    change. An edge from each is affirmed before the change. The verbose text
    renders the differences of both files and refers to none of them.

    :verifies: SEG-SREQ-391
    :test-id: SEG-TS-505
    """
    edges = [("Refines", "A", "SYS"), ("Refines", "B", "SYS")]
    nodes = dict.fromkeys(["A", "B", "SYS"], "Requirement")
    one, two = support.requirement("A"), support.requirement("B")
    text_of_both = diff.text_of(diff.lines_of(one))
    world = support.build(
        tmp_path,
        monkeypatch,
        nodes=nodes,
        edges=edges,
        texts={one: text_of_both, two: text_of_both},
    )
    support.affirm(world, capsys, *edges)
    for path in (one, two):
        world.write(path, diff.changed_text(one))

    text = support.text_of_show(world, capsys, *option, "-v")

    assert len(support.line_numbers(text, diff.new_line(one))) == 2, text
    assert support.reference_lines(text, one) == support.reference_lines(text, two) == []


@pytest.mark.parametrize(
    "option",
    [
        pytest.param([], id="all edges"),
        pytest.param([support.OPTION], marks=_STRICT_NARROW, id="needs affirmation"),
    ],
)
def test_the_machine_readable_report_keeps_the_differences_of_every_edge(
    option: list[str], tmp_path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In JSON, each edge keeps its own complete files, also for a shared endpoint.

    Two edges name the changed requirement A. The verbose JSON report holds for
    each of them an item of ``files`` with the whole differences of the file
    of A.

    :verifies: SEG-SREQ-391
    :test-id: SEG-TS-506
    """
    world = _shared(tmp_path, capsys, monkeypatch, [("Refines", "A", "SYS-2")])
    path = support.requirement("A")

    report = support.rows(world, capsys, *option, "-v")

    assert len(report) == 2
    for row in report.values():
        (item,) = row["beforeContent"]["from"]["files"]
        assert diff.added(item["diff"]) == [diff.new_line(path)]
        assert diff.removed(item["diff"]) == [diff.old_line(path)]
