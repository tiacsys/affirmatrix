"""Shared helpers of the verification suites for records that have vanished.

Not a specification. A record has vanished when the case holds it and the
current stream does not. An edge was affirmed when its record carries an edge
hash, whatever state the record names.

``says_affirmed`` and ``json_affirmed`` are the only places that read how the
command-line interface states whether an edge was affirmed.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from urllib.parse import unquote

from affirmatrix.case import AffirmationStore
from affirmatrix.records import LinkState

from .evidence_support import World, make_world, run

Edge = tuple[str, str, str]  # kind, from, to

#: Per node kind: the manifest of the stream and the hashes of one node.
MANIFESTS = {
    "Requirement": ("requirements.toml", 'contentHash = "req.txt"'),
    "Implementation": ("implementations.toml", 'apiHash = "api.txt", bodyHash = "body.txt"'),
    "TestSpecification": ("specifications.toml", 'specHash = "spec.txt", implHash = "impl.txt"'),
}

_NEGATED = re.compile(r"\b(never|not)\b[^,;:()]*\baffirmed\b|\bunaffirmed\b")


def says_affirmed(line: str) -> bool:
    """Whether a line of text says that its edge was affirmed. It must say one or the other."""
    text = line.lower()
    assert "affirmed" in text, f"the line does not say whether the edge was affirmed: {line!r}"
    return _NEGATED.search(text) is None


def json_affirmed(row: dict) -> bool:
    """The statement of one vanished row of ``graph status --json``."""
    assert "affirmed" in row, f"the row does not say whether the edge was affirmed: {row}"
    assert isinstance(row["affirmed"], bool)
    return row["affirmed"]


def lines_naming(out: str, edge: Edge) -> list[str]:
    """The lines of a report that name the edge by its kind and both ends."""
    return [line for line in out.splitlines() if all(_names(line, part) for part in edge)]


def _names(line: str, name: str) -> bool:
    return re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])", line) is not None


def names_record(out: str, local_id: str) -> bool:
    """Whether any line of a report names the record."""
    return any(_names(line, local_id) for line in out.splitlines())


def write_stream(world: World, *, nodes: dict[str, list[str]], edges: list[Edge]) -> None:
    """Replace the current stream's records by these nodes and edges."""
    for kind, (manifest, hashes) in MANIFESTS.items():
        lines = [f'kind = "{kind}"', "[nodes]"]
        lines += [f'"{local_id}" = {{ {hashes} }}' for local_id in nodes.get(kind, [])]
        (world.store / "nodes" / manifest).write_text("\n".join(lines) + "\n", encoding="utf-8")
    table = ["[edges]"]
    for kind in sorted({kind for kind, _, _ in edges}):
        pairs = ", ".join(f'["{source}", "{target}"]' for k, source, target in edges if k == kind)
        table.append(f"{kind} = [{pairs}]")
    (world.store / "edges" / "coverage.toml").write_text("\n".join(table) + "\n", encoding="utf-8")


def vanishing_world(tmp_path: Path, *, nodes: dict[str, list[str]], edges: list[Edge]) -> World:
    """A would-be store that holds these records, and an empty case."""
    world = make_world(tmp_path, outcomes=())
    write_stream(world, nodes=nodes, edges=edges)
    return world


def sync(capsys, world: World) -> tuple[int, str]:
    return run(capsys, "case", "sync", *world.args())


def affirm(capsys, world: World, edge: Edge) -> None:
    kind, source, target = edge
    status, _ = run(
        capsys,
        "edge",
        "affirm",
        *world.args(),
        "--kind",
        kind,
        "--from",
        source,
        "--to",
        target,
        "--role",
        "fixture-reviewer",
        "--reason",
        "",
    )
    assert status == 0


def restate(world: World, edge: Edge, state: LinkState) -> None:
    """Give a stored edge another state and keep its hash, as an earlier sync can leave it."""
    kind, source, target = edge
    store = AffirmationStore(root=world.case)
    (record,) = [e for e in store.edges() if (e.kind, e.from_id, e.to_id) == edge]
    assert record.edge_hash is not None
    store.write_edges([replace(record, state=state)])
    assert stored_edges(world)[(kind, source, target)]["seg:linkState"] == state.value


def _entries(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["@graph"]


def _local(iri: str) -> str:
    return unquote(iri.rsplit("/", 1)[1])


def stored_edges(world: World) -> dict[Edge, dict]:
    """Every edge record of the case, read as JSON."""
    return {
        (entry["type"].removeprefix("seg:"), _local(entry["seg:from"]), _local(entry["seg:to"])): (
            entry
        )
        for path in sorted((world.case / "edges").glob("*.jsonld"))
        for entry in _entries(path)
    }


def stored_nodes(world: World) -> dict[str, dict]:
    """Every node record of the case, read as JSON."""
    return {
        _local(entry["id"]): entry
        for path in sorted((world.case / "nodes").glob("*.jsonld"))
        for entry in _entries(path)
    }


def status_rows(capsys, world: World) -> tuple[int, dict[Edge, dict]]:
    """``graph status --json``: the exit status and the rows by edge."""
    status, out = run(capsys, "graph", "status", "--json", *world.args())
    rows = json.loads(out)["edges"]
    return status, {(row["kind"], row["from"], row["to"]): row for row in rows}
