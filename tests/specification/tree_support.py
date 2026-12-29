"""Shared helpers of the specifications of the tree in ``edge show``.

Not a specification. The modules that realize specifications import these helpers.

:func:`build` makes a would-be store and a case from a list of links. All items are
requirements, and each has a text of its own. So a graph can have any shape, also a cycle.

:func:`drawn` is a second description of the tree, written from the page of the requirements
and not from affirmatrix. It takes the links from the machine-readable list of the same
command, which has its own specifications. It works out the root lines, the branches, the
order, the links on the way and the last line itself.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import case
from affirmatrix.cli import main

from . import extraction_support as base
from . import terminal_support as terminal

SHOW = ("edge", "show")
TREE = (*SHOW, "--tree")
NEEDS = "--needs-affirmation"
#: The revision that the tests give for each affirmation. The store is no repository.
GIVEN = "d" * 40

#: The kinds of links that a person affirms, and the states in which they need it.
STRONG = ("Refines", "Verifies", "Implements")
WAITING = ("pending", "directlyOutdated", "doublyOutdated")

UNICODE = ("├── ", "└── ", "│   ")

Link = tuple[str, str, str]  # kind, from, to


def not_yet(reason: str, *, raises: type[Exception] = AssertionError) -> pytest.MarkDecorator:
    """The mark of a specification that affirmatrix does not meet yet."""
    return pytest.mark.xfail(reason=reason, raises=raises, strict=True)


# --- a store and a case -----------------------------------------------------------------


def write_store(store: Path, items: Iterable[str], links: Sequence[Link]) -> None:
    """The manifests of a store, with the items and the links in the given order."""
    lines = ['kind = "Requirement"', "[nodes]"]
    lines += [f'"{item}" = {{ contentHash = "{item}.txt" }}' for item in items]
    base.write(store, "nodes/requirements.toml", "\n".join(lines) + "\n")
    by_kind: dict[str, list[str]] = {}
    for kind, source, target in links:
        by_kind.setdefault(kind, []).append(f'["{source}", "{target}"]')
    rows = [f"{kind} = [{', '.join(pairs)}]" for kind, pairs in by_kind.items()]
    base.write(store, "edges/links.toml", "\n".join(["[edges]", *rows]) + "\n")


def items_of(links: Iterable[Link]) -> list[str]:
    return sorted({end for _, *ends in links for end in ends})


def build(
    root: Path,
    links: Sequence[Link],
    *,
    affirmed: Iterable[Link] = (),
    withdrawn: Iterable[Link] = (),
    changed: Iterable[str] = (),
    missing: Iterable[str] = (),
) -> terminal.World:
    """A case with these links. The changes and the missing items come after the acts."""
    store, case_root = root / "store", root / "case"
    items = items_of(links)
    for item in items:
        base.write(store / "content", f"{item}.txt", f"{item}\n")
    write_store(store, items, links)
    case.AffirmationStore(root=case_root).initialize()
    case_configuration.write(case_root, repositories={})
    world = terminal.World(store, case_root)
    assert main(["case", "sync", *world.place]) == 0
    act = ["--role", "Reviewer", "--reason", "Read."]
    for link in affirmed:
        place = [*world.place, *terminal.selection(link)]
        assert main(["edge", "affirm", *place, *act, "--revision", GIVEN]) == 0
    for link in withdrawn:
        place = ["--case", str(case_root), *terminal.selection(link)]
        assert main(["edge", "withdraw", *place, *act]) == 0
    for item in changed:
        base.write(store / "content", f"{item}.txt", f"{item}, second text\n")
    gone = set(missing)
    write_store(store, [item for item in items if item not in gone], links)
    return world


# --- the output ---------------------------------------------------------------------------


def run(capsys, *argv: str) -> tuple[int, str, str]:
    """The exit status, the output and the error output of one command."""
    capsys.readouterr()
    try:
        status = main(list(argv))
    except SystemExit as stopped:
        status = int(stopped.code or 0)
    captured = capsys.readouterr()
    return status, captured.out, captured.err


def tree(world: terminal.World, capsys, *options: str) -> str:
    status, out, err = run(capsys, *TREE, *world.place, *options)
    assert (status, err) == (0, ""), out + err
    return out


@dataclass(frozen=True)
class Shown:
    """What the list says of one link."""

    state: str
    changed: tuple[str, ...] = field(default=())

    def waits(self, kind: str) -> bool:
        return kind in STRONG and self.state in WAITING


def listed(world: terminal.World, capsys, *options: str) -> dict[Link, Shown]:
    """The links of the machine-readable list for the same selection."""
    status, out, _ = run(capsys, *SHOW, *world.place, *options, "--json")
    assert status == 0, out
    found = {}
    for row in json.loads(out)["edges"]:
        differing = {
            one["endpoint"] for one in row.get("comparison") or () if one["status"] == "differing"
        }
        ends = tuple(row[end] for end in ("from", "to") if end in differing)
        found[row["kind"], row["from"], row["to"]] = Shown(row["state"], ends)
    return found


# --- the second description of the tree ------------------------------------------------------


def with_the_way(links: Mapping[Link, Shown]) -> dict[Link, Shown]:
    """The links that need an affirmation, and the links on the way to them."""
    kept = {link for link, shown in links.items() if shown.waits(link[0])}
    while True:
        above = {target for _, _, target in kept}
        more = {link for link in links if link[1] in above} - kept
        if not more:
            return {link: shown for link, shown in links.items() if link in kept}
        kept |= more


def _roots(links: Iterable[Link]) -> list[str]:
    links = set(links)
    roots = {target for _, _, target in links} - {source for _, source, _ in links}
    remaining = links
    while True:
        reached = set(roots)
        while more := {source for _, source, target in links if target in reached} - reached:
            reached |= more
        remaining = {link for link in links if link[2] not in reached}
        if not remaining:
            return sorted(roots)
        roots.add(min(target for _, _, target in remaining))


def last_line(links: Mapping[Link, Shown]) -> str:
    waiting = sum(shown.waits(link[0]) for link, shown in links.items())
    count = "1 link" if len(links) == 1 else f"{len(links)} links"
    if not waiting:
        return f"{count}, no link needs an affirmation"
    return f"{count}, {waiting} {'needs' if waiting == 1 else 'need'} an affirmation"


def drawn(links: Mapping[Link, Shown], signs: Sequence[str] = UNICODE) -> str:
    """The text of the tree of these links, for items without a title."""
    under: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for kind, source, target in links:
        under[target].append((source, kind))
    middle, end, line_down = signs
    lines: list[str] = []
    written: set[str] = set()

    def branch(item: str, before: str) -> None:
        written.add(item)
        rows = sorted(under[item])
        for row in rows:
            source, kind = row
            shown = links[kind, source, item]
            parts = [source] if kind == "Refines" else [source, kind]
            changed = f", changed: {', '.join(shown.changed)}" if shown.changed else ""
            parts.append(f"({shown.state}{changed})")
            if source in written and source in under:
                parts.append("(see above)")
            lines.append(before + (end if row == rows[-1] else middle) + " ".join(parts))
            if source not in written and source in under:
                branch(source, before + ("    " if row == rows[-1] else line_down))

    for root in _roots(links):
        lines.append(root)
        branch(root, "")
    return "\n".join([*lines, last_line(links)]) + "\n"
