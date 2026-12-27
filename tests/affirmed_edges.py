"""Edges that are affirmed in a test case, without the command that affirms.

An edge record holds no affirmed hash: the act that affirms the edge holds it
(ADR-0009). A test that only needs an affirmed edge writes the edge and such an act
with this helper. The other helpers read and write the files of the acts by the rule of
the manual alone, so a test never asks the tool for the value it checks.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from affirmatrix.case import AffirmationStore
from affirmatrix.records import ContentAnchor, EdgeRecord, ReviewEvent

_ANCHOR = ContentAnchor(digest=b"\x01" * 32, repository="repo", path="a.txt", locator="file")


def write_edges(store: AffirmationStore, edges: Iterable[EdgeRecord]) -> None:
    """Write the edges, and one act that affirms each edge which carries a hash."""
    edges = tuple(edges)
    store.write_records((), edges, events=[_event(edge) for edge in edges if edge.edge_hash])


def acts(case_root: Path) -> list[tuple[str, dict[str, Any]]]:
    """The name and the document of each act, from the first to the last one of the chain."""
    found = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in (case_root / "acts").glob("*.jsonld")
    }
    after = {act.get("seg:previousAct"): name for name, act in found.items()}
    assert len(after) == len(found), "the acts fork"
    line: list[str] = []
    while (name := after.get(line[-1] if line else None)) is not None:
        line.append(name)
    assert len(line) == len(found), "an act is missing"
    return [(name, found[name]) for name in line]


def affirmations(case_root: Path) -> list[dict[str, Any]]:
    """Every affirmation of every act, in the order of the chain."""
    return [one for _, act in acts(case_root) for one in act.get("seg:affirmations", ())]


def change_affirmations(
    case_root: Path, change: Callable[[list[dict[str, Any]]], list[dict[str, Any]]]
) -> None:
    """Change the affirmations of each act, and chain the acts again.

    An act without an affirmation goes away. The result is a chain that a reader accepts,
    as a person with their own tools could write it.
    """
    line = acts(case_root)
    for name, _ in line:
        (case_root / "acts" / f"{name}.jsonld").unlink()
    previous: str | None = None
    for _, act in line:
        kept = change(act["seg:affirmations"])
        if not kept:
            continue
        document = {k: v for k, v in act.items() if k != "seg:previousAct"}
        document["seg:affirmations"] = kept
        if previous is not None:
            document["seg:previousAct"] = previous
        payload = json.dumps(document, indent=2).encode("utf-8")
        previous = hashlib.sha256(payload).hexdigest()
        (case_root / "acts" / f"{previous}.jsonld").write_bytes(payload)


def commit_case(case_root: Path) -> None:
    """Commit the case, in a repository of its own, as a person does before a proof.

    A proof names the last act, so the proof verbs refuse an act that no commit holds. The
    commit does not depend on the git settings of the person who runs the tests.
    """
    nothing = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
    first = () if (case_root / ".git").exists() else (["init", "-q"],)
    for command in (*first, ["add", "--all"], ["commit", "-q", "--allow-empty", "-m", "case"]):
        subprocess.run(
            ["git", *identity, *command],
            cwd=case_root,
            check=True,
            capture_output=True,
            env={**os.environ, **nothing},
        )


def _event(edge: EdgeRecord) -> ReviewEvent:
    assert edge.edge_hash is not None
    return ReviewEvent(
        from_id=edge.from_id,
        to_id=edge.to_id,
        kind=edge.kind,
        from_source_revision="a" * 40,
        to_source_revision="b" * 40,
        role="Reviewer",
        reason="stands in for a review",
        from_content_anchors={"contentHash": _ANCHOR},
        to_content_anchors={"contentHash": _ANCHOR},
        edge_hash=edge.edge_hash,
    )
