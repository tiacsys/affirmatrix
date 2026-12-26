"""Shared helpers of the specifications of ``edge show --needs-affirmation``.

Not a specification. The modules that realize specifications import these
helpers. The world is the one of ``edge_diff_support``, with a graph that each
test chooses. This module is the one place that reads what the requirements
leave open in the text rendering:

* a group starts with a line ``<source>: <n> link(s) need(s) an affirmation
  (<selection>)``, where "edge" can stand for "link";
* an edge line reads as it does without the option, and the lines of its
  details follow it;
* a reference to differences that were already shown is one line that holds the
  present path of the file and one of "same ... differences", "as above" or
  "shown above";
* the statement that no edge needs an affirmation reads "no link needs an
  affirmation", where "edge" can stand for "link".
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

from affirmatrix import case
from affirmatrix.cli import main

from . import edge_diff_support as diff
from . import extraction_support as base
from . import repository_reads_support as reads

OPTION = "--needs-affirmation"

Edge = tuple[str, str, str]  # kind, from, to

#: Per node kind: the manifest of the stream and the names of its content hashes.
_MANIFESTS = {
    "Requirement": ("requirements.toml", ("contentHash",)),
    "Implementation": ("implementations.toml", ("apiHash", "bodyHash")),
    "TestSpecification": ("specifications.toml", ("specHash", "implHash")),
}


def requirement(local_id: str) -> str:
    """The file of a requirement, when a test gives no other one."""
    return f"requirement/{local_id}.txt"


def path_of(local_id: str, kind: str) -> str:
    return f"{kind.lower()}/{local_id}.txt"


def build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    nodes: dict[str, str],
    edges: list[Edge],
    paths: dict[str, str] | None = None,
    texts: dict[str, str] | None = None,
) -> diff.World:
    """A committed would-be store and an empty case.

    ``nodes`` maps each identifier to its kind. All hashes of a node are of one
    file. ``paths`` names another file for a node. ``texts`` replaces the first
    text of a file. A node of the kind ``TestOutcome`` gets a passed result.
    """
    reads.isolate(monkeypatch, tmp_path)
    root = tmp_path / "store"
    content = base.init_repository(root / "content")
    files = {name: (paths or {}).get(name, path_of(name, kind)) for name, kind in nodes.items()}
    for path in set(files.values()):
        base.write(content, path, (texts or {}).get(path, diff.text_of(diff.lines_of(path))))
    base.commit_all(content, "first commit")
    for kind, (manifest, hashes) in _MANIFESTS.items():
        lines = [f'kind = "{kind}"', "[nodes]"]
        for name in (name for name, its in nodes.items() if its == kind):
            entries = ", ".join(f'{key} = "{files[name]}"' for key in hashes)
            lines.append(f'"{name}" = {{ {entries} }}')
        base.write(root, f"nodes/{manifest}", "\n".join(lines) + "\n")
    outcomes = [name for name, kind in nodes.items() if kind == "TestOutcome"]
    if outcomes:
        lines = ['kind = "TestOutcome"', "[nodes]"]
        lines += [
            f'"{name}" = {{ contentHash = "{files[name]}", result = "passed", '
            f'revision = "{"1" * 40}" }}'
            for name in outcomes
        ]
        base.write(root, "nodes/outcomes.toml", "\n".join(lines) + "\n")
    table = ["[edges]"]
    for kind in sorted({kind for kind, _, _ in edges}):
        pairs = ", ".join(f'["{source}", "{target}"]' for k, source, target in edges if k == kind)
        table.append(f"{kind} = [{pairs}]")
    base.write(root, "edges/design.toml", "\n".join(table) + "\n")
    case_root = tmp_path / "case"
    case.AffirmationStore(root=case_root).initialize()
    config = tmp_path / "affirmatrix.yaml"
    config.write_text(yaml.safe_dump({"repositories": {str(content): str(content)}}))
    return diff.World(root=root, content=content, checkout=content, case=case_root, config=config)


def affirm(world: diff.World, capsys, *edges: Edge) -> None:
    for edge in edges:
        diff.affirm(world, capsys, edge)


# --- the world with an edge in every state -----------------------------------

STATE_NODES = {
    **dict.fromkeys(
        ["SYS", "SYS-2", "SYS-3", "PEND", "OUT", "DBL", "TRANS", "ACT", "DANG"], "Requirement"
    ),
    **dict.fromkeys(["pkg.dbl", "pkg.trans", "pkg.two"], "Implementation"),
    "TS": "TestSpecification",
    "run/TS": "TestOutcome",
}

#: The edges that need an affirmation, each with its state.
NEEDING = {
    ("Refines", "PEND", "SYS"): "pending",
    ("Refines", "PEND", "SYS-2"): "pending",
    ("Refines", "OUT", "SYS"): "directlyOutdated",
    ("Refines", "DBL", "SYS"): "doublyOutdated",
    ("Implements", "pkg.dbl", "DBL"): "pending",
    ("Implements", "pkg.trans", "TRANS"): "pending",
    ("Implements", "pkg.two", "PEND"): "pending",
    ("Verifies", "TS", "PEND"): "pending",
}
#: The strong edges that need none, each with its state.
NOT_NEEDING = {
    ("Refines", "PEND", "SYS-3"): "transitivelySuspect",
    ("Refines", "TRANS", "SYS"): "transitivelySuspect",
    ("Refines", "ACT", "SYS"): "active",
    ("Refines", "DANG", "SYS-GONE"): "broken",
}
EVIDENCE = [("Confirms", "run/TS", "TS"), ("Witnesses", "run/TS", "pkg.dbl")]
ALL_EDGES = [*NEEDING, *NOT_NEEDING, *EVIDENCE]


def state_world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> diff.World:
    """A world in which every state occurs (see ``NEEDING`` and ``NOT_NEEDING``)."""
    world = build(tmp_path, monkeypatch, nodes=STATE_NODES, edges=ALL_EDGES)
    affirm(
        world,
        capsys,
        ("Refines", "PEND", "SYS-3"),
        ("Refines", "OUT", "SYS"),
        ("Refines", "DBL", "SYS"),
        ("Refines", "TRANS", "SYS"),
        ("Refines", "ACT", "SYS"),
    )
    for name in ("OUT", "DBL"):
        world.change(requirement(name))
    return world


# --- edge show ----------------------------------------------------------------


def arguments(world: diff.World, verb: tuple[str, str], *extra: str) -> list[str]:
    place = ["--case", str(world.case), "--config", str(world.config)]
    if verb != ("case", "remove"):
        place += ["--current", str(world.root)]
    return [*verb, *place, *extra]


def show(world: diff.World, capsys, *extra: str) -> tuple[int, str]:
    """Run edge show. An option that the command does not know fails the assertion."""
    capsys.readouterr()
    try:
        status = main(arguments(world, ("edge", "show"), *extra))
    except SystemExit as stop:
        raise AssertionError(
            f"edge show ends in a usage error ({stop.code}): {capsys.readouterr().err}"
        ) from None
    captured = capsys.readouterr()
    return status, captured.out + captured.err


def rows(world: diff.World, capsys, *extra: str) -> dict[Edge, dict]:
    """The rows of the machine-readable report by edge. The exit status is 0."""
    status, text = show(world, capsys, *extra, "--json")
    assert status == 0, text
    found = json.loads(text)["edges"]
    by_edge = {(row["kind"], row["from"], row["to"]): row for row in found}
    assert len(by_edge) == len(found)
    return by_edge


def text_of_show(world: diff.World, capsys, *extra: str) -> str:
    status, text = show(world, capsys, *extra)
    assert status == 0, text
    return text


# --- what the text says -------------------------------------------------------

_EDGE_LINE = re.compile(r"^\s*(\S+) --\[(\w+)\]--> (\S+) \((\w+)\)")
_GROUP_LINE = re.compile(
    r"^\s*(?P<source>\S+): (?P<count>\d+) (?:links?|edges?) needs? (?:an )?affirmation"
    r" \((?P<selection>[^)]*)\)\s*$"
)
_NONE = re.compile(r"\bno (?:link|edge)s? needs? (?:an )?affirmation", re.IGNORECASE)
_REFERENCE = re.compile(r"\bsame\b[^:\n]*\bdifferences?\b|\bas above\b|\bshown above\b", re.I)


@dataclass
class Group:
    source: str
    count: int
    selection: list[str]
    edges: list[Edge]


def edge_of(line: str) -> Edge | None:
    found = _EDGE_LINE.match(line)
    return None if found is None else (found[2], found[1], found[3])


def blocks(text: str) -> dict[Edge, list[str]]:
    """For each edge line of the text, the lines of details that follow it."""
    found: dict[Edge, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        edge = edge_of(line)
        if edge is not None:
            assert edge not in found, f"the edge is listed twice: {line}"
            current = found[edge] = []
        elif not line.strip() or _GROUP_LINE.match(line):
            current = None
        elif current is not None:
            current.append(line.strip())
    return found


def groups(text: str) -> list[Group]:
    """The groups of the text. Every edge line must be in a group."""
    found: list[Group] = []
    for line in text.splitlines():
        header = _GROUP_LINE.match(line)
        if header:
            found.append(
                Group(header["source"], int(header["count"]), shlex.split(header["selection"]), [])
            )
            continue
        edge = edge_of(line)
        if edge is not None:
            assert found, f"an edge line comes before the first group: {line}"
            found[-1].edges.append(edge)
    assert found, f"the text has no group: {text}"
    return found


def says_that_none_needs(text: str) -> bool:
    return _NONE.search(text) is not None


def reference_lines(text: str, path: str) -> list[int]:
    """The numbers of the lines that refer to the differences of ``path``."""
    return [
        number
        for number, line in enumerate(text.splitlines())
        if path in line and _REFERENCE.search(line)
    ]


def line_numbers(text: str, marked: str) -> list[int]:
    """The numbers of the lines that add exactly ``marked``."""
    return [number for number, line in enumerate(text.splitlines()) if diff.added(line) == [marked]]
