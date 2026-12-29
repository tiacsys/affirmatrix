"""The links as a tree: the form of ``edge show`` with ``--tree``.

The calculation is apart from the output. :func:`with_the_way` says which links are in a tree
of the links that need an affirmation, and :func:`arrange` gives the lines of a tree in
their order, without any text.
:func:`text_lines` makes the text of these lines.

One line is one link. A graph can have many millions of ways from an item to the top, so
the branch of an item is written out once and named on its other lines. A graph can also
be thousands of links deep. So no function here calls itself, and the text comes line by
line: the space before the lines alone can be 50 MB.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from operator import attrgetter

from affirmatrix.cli import _colour, _outcome

#: The signs before a line, before the last line of a branch, and beside a longer branch.
_SIGNS = ("├── ", "└── ", "│   ")
_PLAIN_SIGNS = ("|-- ", "`-- ", "|   ")
_SPACE = "    "


@dataclass(frozen=True, slots=True)
class Link:
    """One link as the tree shows it. ``changed`` names the items at its changed ends."""

    source: str
    target: str
    kind: str
    state: str
    changed: tuple[str, ...] = ()
    #: The link needs an affirmation.
    waits: bool = False
    #: The link is there only because it leads to one that needs an affirmation.
    on_the_way: bool = False


@dataclass(frozen=True, slots=True)
class Line:
    """One line of the tree: an item, and the link that starts from it.

    A root line has the level 0 and no link. ``last`` says that no line of the same
    branch and level follows, and ``above`` that the branch of the item is written out
    further up.
    """

    item: str
    link: Link | None = None
    level: int = 0
    last: bool = False
    above: bool = False


def with_the_way(links: Iterable[Link]) -> list[Link]:
    """The links that need an affirmation, and the links on the way to them.

    :implements: SEG-SREQ-576
    """
    links = list(links)
    targets: dict[str, list[str]] = defaultdict(list)
    for link in links:
        targets[link.source].append(link.target)
    reached: set[str] = set()
    _spread({link.target for link in links if link.waits}, targets, reached)
    return [
        link if link.waits else replace(link, on_the_way=True)
        for link in links
        if link.waits or link.source in reached
    ]


def _spread(
    starts: Iterable[str], neighbours: Mapping[str, Iterable[str]], reached: set[str]
) -> None:
    """Add to ``reached`` the start items and each item to which a way leads from them."""
    waiting = list(starts)
    while waiting:
        item = waiting.pop()
        if item not in reached:
            reached.add(item)
            waiting.extend(neighbours.get(item, ()))


def _roots(under: Mapping[str, Sequence[Link]]) -> list[str]:
    """The items of the root lines, in their order.

    :implements: SEG-SREQ-573
    :implements: SEG-SREQ-583

    ``under`` holds the links that point to an item. No link starts from a root. The links
    of a cycle can have no such item above them, so the first item that no root leads to is
    a further root, until a root leads to each item.
    """
    sources = {item: [link.source for link in links] for item, links in under.items()}
    roots = set(sources).difference(*sources.values())
    reached: set[str] = set()
    _spread(roots, sources, reached)
    for item in sorted(sources):
        if item not in reached:
            roots.add(item)
            _spread([item], sources, reached)
    return sorted(roots)


def arrange(links: Collection[Link]) -> Iterator[Line]:
    """The lines of the tree of these links, from the top to the bottom.

    :implements: SEG-SREQ-570
    :implements: SEG-SREQ-574
    :implements: SEG-SREQ-575
    :implements: SEG-SREQ-582
    """
    under: dict[str, list[Link]] = defaultdict(list)
    for link in sorted(links, key=attrgetter("source", "kind")):
        under[link.target].append(link)
    written: set[str] = set()
    for root in _roots(under):
        written.add(root)
        yield Line(root)
        # For each open branch, the links that have no line yet.
        open_branches = [iter(under[root])]
        rest = [len(under[root])]
        while open_branches:
            link = next(open_branches[-1], None)
            if link is None:
                open_branches.pop()
                rest.pop()
                continue
            rest[-1] -= 1
            branch = under.get(link.source)
            above = branch is not None and link.source in written
            yield Line(link.source, link, len(rest), last=rest[-1] == 0, above=above)
            if branch and not above:
                written.add(link.source)
                open_branches.append(iter(branch))
                rest.append(len(branch))


def text_lines(
    links: Collection[Link],
    title: Callable[[str], str | None],
    colours: _colour.Colours,
    encoding: str,
) -> Iterator[str]:
    """The text of the tree, one line at a time, and the line that counts the links.

    :implements: SEG-SREQ-571
    :implements: SEG-SREQ-572
    :implements: SEG-SREQ-577
    :implements: SEG-SREQ-578
    :implements: SEG-SREQ-579
    :implements: SEG-SREQ-581

    ``title`` gives the title of an item, or ``None``. ``encoding`` is the one of the
    output. A sign that it cannot show is escaped.
    """

    def shown(text: str) -> str:
        return _outcome.encodable(_outcome.escaped(text), encoding)

    fits = all(_outcome.encodable(sign, encoding) == sign for sign in _SIGNS)
    middle, end, beside = _SIGNS if fits else _PLAIN_SIGNS
    # What stands before the lines of each open level, apart from the sign of the line.
    before: list[str] = []
    for line in arrange(links):
        name = title(line.item) or ""
        words = [shown(name)] if name.strip() else []
        if line.link is None:
            yield " ".join([shown(line.item), *words])
            continue
        del before[line.level - 1 :]
        text = _link_text(line, words, colours, shown)
        yield f"{''.join(before)}{end if line.last else middle}{text}"
        before.append(_SPACE if line.last else beside)
    waiting = sum(link.waits for link in links)
    count = "1 link" if len(links) == 1 else f"{len(links)} links"
    needs = f"{waiting} {'needs' if waiting == 1 else 'need'}" if waiting else "no link needs"
    yield f"{count}, {needs} an affirmation"


def _link_text(
    line: Line, title: list[str], colours: _colour.Colours, shown: Callable[[str], str]
) -> str:
    """The line of a link without the signs of the tree, in its colours.

    :implements: SEG-SREQ-564
    """
    link = line.link
    assert link is not None

    def marked(item: str) -> str:
        return colours.paint(_colour.CHANGED, shown(item))

    # A link from an item to itself has one item at both ends.
    changed = ", ".join(marked(item) for item in dict.fromkeys(link.changed))
    parts = [
        marked(link.source) if link.source in link.changed else shown(link.source),
        *title,
        *([] if link.kind == "Refines" else [link.kind]),
        f"({link.state}, changed: {changed})" if changed else f"({link.state})",
        *(["(see above)"] if line.above else []),
    ]
    text = " ".join(parts)
    # A broken link needs attention too, so it is never dim.
    dim = link.on_the_way and not changed and link.state != "broken"
    return colours.paint(_colour.MATCHING, text) if dim else text


__all__ = ["Line", "Link", "arrange", "text_lines", "with_the_way"]
