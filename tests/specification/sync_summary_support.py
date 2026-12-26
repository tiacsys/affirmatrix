"""Shared helpers of the specifications of what ``case sync`` says it did.

Not a specification. The modules that realize specifications import these
helpers. This module is the one place that reads what the requirements leave
open in the output:

* the counts of the nodes read ``items: <n> new, <n> changed, <n> removed
  (<n> in the case)``;
* the counts of the edges read ``links: <n> new, <n> removed, <n> with a new
  state (<n> in the case)``;
* the number of affirmable edges reads ``<n> link(s) need(s) an affirmation``,
  and the statement that there is none reads ``no link needs an affirmation``;
* the command that lists them stands on a line of its own.

The white space between the words is not fixed.
"""

from __future__ import annotations

import dataclasses
import re
import shlex
from pathlib import Path

import pytest
import yaml

from affirmatrix import case
from affirmatrix.cli import main

from . import edge_diff_support as diff
from . import extraction_support as base
from . import needs_affirmation_support as needs
from . import repository_reads_support as reads

Edge = tuple[str, str, str]  # kind, from, to

#: A graph with one strong edge of each kind.
NODES = {
    "SYS-1": "Requirement",
    "REQ-A": "Requirement",
    "pkg.fn": "Implementation",
    "TS-A": "TestSpecification",
}
REFINES = ("Refines", "REQ-A", "SYS-1")
IMPLEMENTS = ("Implements", "pkg.fn", "REQ-A")
VERIFIES = ("Verifies", "TS-A", "REQ-A")
EDGES = [REFINES, IMPLEMENTS, VERIFIES]

#: Per node kind: the manifest of the stream and the names of its content hashes.
_MANIFESTS = {
    "Requirement": ("requirements.toml", ("contentHash",)),
    "Implementation": ("implementations.toml", ("apiHash", "bodyHash")),
    "TestSpecification": ("specifications.toml", ("specHash", "implHash")),
}


def file_of(local_id: str, hash_name: str, nodes: dict[str, str] = NODES) -> str:
    """The file of one content hash. Each hash of a node has a file of its own."""
    return f"{nodes[local_id].lower()}/{local_id}.{hash_name}.txt"


def write_stream(
    world: diff.World,
    *,
    nodes: dict[str, str] = NODES,
    edges: list[Edge] = EDGES,
    moved: dict[str, str] | None = None,
) -> None:
    """Replace the records of the current stream. A file that is not there yet is written.

    ``moved`` maps the usual path of a file to the path the stream names instead.
    """
    for kind, (manifest, hashes) in _MANIFESTS.items():
        lines = [f'kind = "{kind}"', "[nodes]"]
        for name in (name for name, its in nodes.items() if its == kind):
            entries = []
            for hash_name in hashes:
                usual = file_of(name, hash_name, nodes)
                path = (moved or {}).get(usual, usual)
                if not (world.content / path).exists():
                    world.write(path, diff.text_of(diff.lines_of(usual)))
                entries.append(f'{hash_name} = "{path}"')
            lines.append(f'"{name}" = {{ {", ".join(entries)} }}')
        base.write(world.root, f"nodes/{manifest}", "\n".join(lines) + "\n")
    table = ["[edges]"]
    for kind in sorted({kind for kind, _, _ in edges}):
        pairs = ", ".join(f'["{source}", "{target}"]' for k, source, target in edges if k == kind)
        table.append(f"{kind} = [{pairs}]")
    base.write(world.root, "edges/design.toml", "\n".join(table) + "\n")


def build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    nodes: dict[str, str] = NODES,
    edges: list[Edge] = EDGES,
) -> diff.World:
    """A committed would-be store and an empty case. The process runs in ``tmp_path``."""
    reads.isolate(monkeypatch, tmp_path)
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "store"
    content = base.init_repository(root / "content")
    case_root = tmp_path / "case"
    case.AffirmationStore(root=case_root).initialize()
    config = tmp_path / "affirmatrix.yaml"
    world = diff.World(root=root, content=content, checkout=content, case=case_root, config=config)
    configure(world, repositories={str(content): str(content)})
    write_stream(world, nodes=nodes, edges=edges)
    base.commit_all(content, "first commit")
    return world


def configure(world: diff.World, **values: object) -> None:
    """Write the configuration file of the world again, with these keys."""
    world.config.write_text(yaml.safe_dump(values), encoding="utf-8")


def configure_producer(world: diff.World) -> None:
    """Let the configuration name the current stream, so that no option has to."""
    configure(
        world,
        repositories={str(world.content): str(world.content)},
        producer={"root": str(world.root)},
    )


def attempt(argv: list[str], capsys) -> tuple[int, str]:
    """Run one command: the exit status and standard output followed by standard error."""
    capsys.readouterr()
    status = main(argv)
    captured = capsys.readouterr()
    return status, captured.out + captured.err


def run(argv: list[str], capsys) -> str:
    status, text = attempt(argv, capsys)
    assert status == 0, text
    return text


def sync(world: diff.World, capsys) -> str:
    """Case sync with all three options. It exits with status 0."""
    return run(needs.arguments(world, ("case", "sync")), capsys)


def affirm(world: diff.World, capsys, *edges: Edge) -> None:
    needs.affirm(world, capsys, *edges)


# --- what the output says -----------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Items:
    new: int
    changed: int
    removed: int
    held: int


@dataclasses.dataclass(frozen=True)
class Links:
    new: int
    removed: int
    new_state: int
    held: int


ITEMS = re.compile(
    r"\bitems:\s+(\d+)\s+new,\s+(\d+)\s+changed,\s+(\d+)\s+removed\s+\((\d+)\s+in the case\)"
)
LINKS = re.compile(
    r"\blinks:\s+(\d+)\s+new,\s+(\d+)\s+removed,\s+(\d+)\s+with a new state\s+"
    r"\((\d+)\s+in the case\)"
)
NEEDING = re.compile(r"\b(\d+)\s+(links?)\s+(needs?)\s+an\s+affirmation\b")
NONE_NEEDING = re.compile(r"\bno\s+link\s+needs\s+an\s+affirmation\b")


def _one(pattern: re.Pattern[str], text: str, what: str) -> re.Match[str]:
    found = list(pattern.finditer(text))
    assert len(found) == 1, f"the output does not state {what} exactly once:\n{text}"
    return found[0]


def items(text: str) -> Items:
    return Items(*map(int, _one(ITEMS, text, "the counts of the nodes").groups()))


def links(text: str) -> Links:
    return Links(*map(int, _one(LINKS, text, "the counts of the edges").groups()))


def needing(text: str) -> int:
    """The stated number of affirmable edges, with the grammatical number checked."""
    count, noun, verb = _one(NEEDING, text, "how many links need an affirmation").groups()
    assert (noun, verb) == (("link", "needs") if count == "1" else ("links", "need")), text
    return int(count)


def command_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip().startswith("affirmatrix ")]


def command(text: str) -> list[str]:
    """The words of the one printed command, without the program name."""
    lines = command_lines(text)
    assert len(lines) == 1, f"the output does not print exactly one command:\n{text}"
    return shlex.split(lines[0])[1:]


def options_of(words: list[str]) -> dict[str, str]:
    """The values of ``--config``, ``--case`` and ``--current`` in a command."""
    values = {}
    for index, word in enumerate(words):
        name, equals, value = word.partition("=")
        if name in ("--config", "--case", "--current"):
            values[name] = value if equals else words[index + 1]
    return values


def prose(text: str) -> list[str]:
    """The lines that are not a command and do not name a missing extraction revision."""
    return [
        line
        for line in text.splitlines()
        if not line.strip().startswith(("affirmatrix ", "no extraction revision:"))
    ]
