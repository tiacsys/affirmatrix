"""Shared helpers of the specifications of the line differences in ``edge show``.

Not a specification. The modules that realize specifications import these
helpers. This module is the one place that reads what the requirements leave
open:

* a diff marks a removed line with ``-`` and an added line with ``+``, as the
  unified form does, and its two header lines start with ``---`` and ``+++``;
* the statement for an unchanged endpoint is one line with the word
  ``unchanged``, the endpoint (``from``, ``to`` or its identifier) and the full
  revision;
* text says that there is no line difference with "no ... difference", "do not
  differ" or "identical";
* text says that a file cannot be read with "not available" on a line that
  names the file;
* ``before`` and ``after`` are the paths as the anchors hold them.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

from affirmatrix import case

from . import extraction_support as base
from . import repository_reads_support as reads
from .diff_marks import added as added
from .diff_marks import removed as removed

REQUIREMENT = "requirement/REQ-A.txt"
PARENT = "requirement/SYS-1.txt"
API = "code/api.txt"
BODY = "code/body.txt"
MOVED = "moved/REQ-A.txt"
SINGLE = "code/one.txt"

IMPLEMENTS = ("Implements", "pkg.fn", "REQ-A")
REFINES = ("Refines", "REQ-A", "SYS-1")

#: The keys of an entry of ``beforeContent`` and of an item of its ``files``.
ENTRY_KEYS = {"revision", "unchanged", "files", "error"}
ITEM_KEYS = {"before", "after", "diff", "error"}

#: The number of lines of each file. A change is made at ``CHANGED`` and the
#: line ``FAR`` is far from it.
LINES = 40
CHANGED = 30
FAR = 2


def lines_of(path: str) -> list[str]:
    """The first text of a file: each line names the file and its own number."""
    return [f"{Path(path).stem} of {Path(path).parent} line {n:02d}" for n in range(1, LINES + 1)]


def text_of(lines: list[str]) -> str:
    return "".join(f"{line}\n" for line in lines)


def old_line(path: str) -> str:
    return lines_of(path)[CHANGED - 1]


def far_line(path: str) -> str:
    return lines_of(path)[FAR - 1]


def new_line(path: str) -> str:
    return f"{old_line(path)} CHANGED"


def changed_text(path: str) -> str:
    lines = lines_of(path)
    lines[CHANGED - 1] = new_line(path)
    return text_of(lines)


# --- the world ----------------------------------------------------------------


@dataclass(frozen=True)
class World:
    """A would-be store over a git repository, a configuration and a case.

    The producer reads the content of the store. The configuration maps the
    repository name of the anchors to ``checkout``. That is the content
    directory itself, or a second working copy of it.
    """

    root: Path
    content: Path
    checkout: Path
    case: Path
    config: Path

    @property
    def name(self) -> str:
        return str(self.content)

    def write(self, path: str, data: str | bytes) -> None:
        """Set the present text of a file, for the producer and for the checkout."""
        for directory in {self.content, self.checkout}:
            target = directory / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data.encode() if isinstance(data, str) else data)

    def change(self, path: str) -> None:
        self.write(path, changed_text(path))

    def head(self) -> str:
        return base.head(self.checkout)


def _manifests(world_root: Path, requirement: str, api: str, body: str) -> None:
    base.write(
        world_root,
        "nodes/requirements.toml",
        'kind = "Requirement"\n[nodes]\n'
        f'"REQ-A" = {{ contentHash = "{requirement}" }}\n'
        f'"SYS-1" = {{ contentHash = "{PARENT}" }}\n',
    )
    base.write(
        world_root,
        "nodes/implementations.toml",
        'kind = "Implementation"\n[nodes]\n'
        f'"pkg.fn" = {{ apiHash = "{api}", bodyHash = "{body}" }}\n',
    )


def build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    mirrored: bool = False,
    api: str = API,
    body: str = BODY,
    data: dict[str, bytes] | None = None,
) -> World:
    """Commit the files once and make an empty case. ``data`` replaces the text of files."""
    reads.isolate(monkeypatch, tmp_path)
    root = tmp_path / "store"
    content = base.init_repository(root / "content")
    for path in (REQUIREMENT, PARENT, api, body):
        base.write(content, path, text_of(lines_of(path)))
    for path, raw in (data or {}).items():
        (content / path).write_bytes(raw)
    base.commit_all(content, "first commit")
    _manifests(root, REQUIREMENT, api, body)
    base.write(
        root,
        "edges/design.toml",
        '[edges]\nRefines = [["REQ-A", "SYS-1"]]\nImplements = [["pkg.fn", "REQ-A"]]\n',
    )
    checkout = content
    if mirrored:
        checkout = tmp_path / "checkout"
        shutil.copytree(content, checkout)
    case_root = tmp_path / "case"
    case.AffirmationStore(root=case_root).initialize()
    config = tmp_path / "affirmatrix.yaml"
    config.write_text(yaml.safe_dump({"repositories": {str(content): str(checkout)}}))
    return World(root=root, content=content, checkout=checkout, case=case_root, config=config)


def move_requirement(world: World) -> None:
    """Move the file of REQ-A, in the repository and in the manifest."""
    (world.content / MOVED).parent.mkdir()
    base.git(world.content, "mv", REQUIREMENT, MOVED)
    _manifests(world.root, MOVED, API, BODY)


def _place(world: World) -> list[str]:
    return [
        "--case", str(world.case),
        "--config", str(world.config),
        "--current", str(world.root),
    ]  # fmt: skip


def _selector(edge: tuple[str, str, str]) -> list[str]:
    kind, source, target = edge
    return ["--kind", kind, "--from", source, "--to", target]


def affirm(world: World, capsys, edge: tuple[str, str, str] = IMPLEMENTS, *extra: str) -> None:
    status, text = reads.attempt(
        [
            "edge", "affirm", *_place(world), *_selector(edge),
            "--role", "Reviewer", "--reason", "checked", *extra,
        ],
        capsys,
    )  # fmt: skip
    assert status == 0, text


def affirmed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys, **options) -> World:
    """A world in which the edge from pkg.fn to REQ-A is affirmed."""
    world = build(tmp_path, monkeypatch, **options)
    affirm(world, capsys)
    return world


# --- edge show ------------------------------------------------------------------


def run_show(
    world: World, capsys, *extra: str, edge: tuple[str, str, str] = IMPLEMENTS
) -> tuple[int, str]:
    return reads.attempt(["edge", "show", *_place(world), *_selector(edge), *extra], capsys)


def verbose(world: World, capsys, *extra: str, edge: tuple[str, str, str] = IMPLEMENTS) -> str:
    """The verbose output. The exit status is the one of the run without ``--verbose``."""
    plain, _ = run_show(world, capsys, *extra, edge=edge)
    status, text = run_show(world, capsys, *extra, "-v", edge=edge)
    assert status == plain == 0, text
    return text


def entries(world: World, capsys, edge: tuple[str, str, str] = IMPLEMENTS) -> dict:
    """``beforeContent`` of the one row of the verbose machine-readable report."""
    (row,) = json.loads(verbose(world, capsys, "--json", edge=edge))["edges"]
    return row["beforeContent"]


def items(entry: dict) -> list[dict]:
    """The items of ``files``. The entry holds no other content of a file."""
    assert set(entry) <= ENTRY_KEYS, sorted(entry)
    assert isinstance(entry.get("files"), list), f"no list of files: {sorted(entry)}"
    assert all(set(item) <= ITEM_KEYS for item in entry["files"])
    return entry["files"]


# --- what text and a diff say -----------------------------------------------------


def unchanged_statements(text: str) -> list[str]:
    return [line for line in text.splitlines() if re.search(r"\bunchanged\b", line, re.I)]


def names_end(line: str, end: str, local_id: str) -> bool:
    return local_id in line or re.search(rf"\b{end}\b", line) is not None


def says_no_difference(text: str) -> bool:
    pattern = r"\bno\b[^.\n]*differen|\bnot differ|\bidentical\b"
    return re.search(pattern, text, re.IGNORECASE) is not None


def not_available_lines(text: str, path: str) -> list[str]:
    return [line for line in text.splitlines() if path in line and "not available" in line]


def gives_a_reason(message: str, path: str) -> bool:
    """Whether ``message`` names the file and says more than its name."""
    return path in message and len(re.findall(r"[A-Za-z]{2,}", message.replace(path, ""))) >= 2
