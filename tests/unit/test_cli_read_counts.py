"""The reads of one command do not grow with the number of its edges.

``edge show`` and ``graph status --verbose`` read the review events once.
``edge show`` calls git a constant number of times for the history of the case,
and once for each old file that ``--verbose`` compares. It reads each present
file once.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import case
from affirmatrix.case import _acts
from affirmatrix.cli import _repository, main

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not on PATH")

ONE = ("--kind", "Refines", "--from", "SEG-SREQ-001", "--to", "SEG-SYS-001")
MANY = ("--kind", "Refines")
#: For the hashes of the edges, for the edges that the case lost, and for the last events.
ACT_READS = 3
#: edge show also reads which affirmations are withdrawn.
EDGE_SHOW_ACT_READS = ACT_READS + 1


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _commit(repo: Path) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "store act")


@pytest.fixture
def options(tmp_path: Path, would_be_store_copy: Path) -> list[str]:
    """A case with many affirmed edges, recorded in two commits, and its content."""
    content = tmp_path / "content"
    shutil.copytree(would_be_store_copy / "content" / "requirement", content / "requirement")
    _git(content, "init", "-q")
    _commit(content)
    root = tmp_path / "case"
    case.AffirmationStore(root=root).initialize()
    _git(root, "init", "-q")
    case_configuration.write(root, repositories={"content": content})
    options = ["--case", str(root), "--current", str(would_be_store_copy)]
    for selection in ((*MANY, "--to", "SEG-SYS-001"), MANY):
        status = main(
            ["edge", "affirm", *options, *selection, "--role", "system_architect", "--reason", ""]
        )
        assert status == 0
        _commit(root)
    return options


def _counted(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> tuple[Counter, Counter]:
    """The git calls by subcommand, and the documents read, of one command."""
    calls: Counter = Counter()
    reads: Counter = Counter()
    load = _acts.load

    def counting_load(root: Path, schemas):
        reads["acts"] += 1
        return load(root, schemas)

    class CountingPopen(subprocess.Popen):
        def __init__(self, args, *rest, **named) -> None:
            calls[args[3]] += 1  # git --no-optional-locks --no-replace-objects <subcommand>
            super().__init__(args, *rest, **named)

    with monkeypatch.context() as patch:
        patch.setattr(_acts, "load", counting_load)
        patch.setattr(subprocess, "Popen", CountingPopen)  # subprocess.run uses it too
        assert main(argv) in (0, 1)
    return calls, reads


def test_edge_show_makes_the_same_reads_for_one_edge_and_for_many(
    options: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    one_calls, one_reads = _counted(monkeypatch, ["edge", "show", *options, *ONE])
    assert capsys.readouterr().out.count("recorded in the case history as") == 1
    many_calls, many_reads = _counted(monkeypatch, ["edge", "show", *options, *MANY])
    assert capsys.readouterr().out.count("recorded in the case history as") > 100

    assert many_calls == one_calls == Counter({"rev-parse": 3, "log": 1, "show": 1})
    assert many_reads["acts"] == one_reads["acts"] == EDGE_SHOW_ACT_READS


def test_edge_show_verbose_reads_each_file_once(
    options: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    store = case.AffirmationStore(root=Path(options[options.index("--case") + 1]))
    edges = list(store.latest_review_events())
    nodes = {edge.from_id for edge in edges} | {edge.to_id for edge in edges}
    current = Path(options[options.index("--current") + 1])
    content = current.parent / "content"
    for directory in (current / "content", content):
        for node in nodes:
            with (directory / "requirement" / f"{node}.txt").open("a", encoding="utf-8") as file:
                file.write("one more line\n")
    present: Counter = Counter()
    read_working_file = _repository.read_working_file

    def counting_read(repo_path: Path, path: Path) -> bytes:
        present[path] += 1
        return read_working_file(repo_path, path)

    monkeypatch.setattr(_repository, "read_working_file", counting_read)

    calls, reads = _counted(monkeypatch, ["edge", "show", "-v", *options, *MANY])

    out = capsys.readouterr().out
    assert out.count("+one more line") == len(nodes)
    assert out.count("same differences as above: ") == 2 * len(edges) - len(nodes)
    assert len(nodes) < 2 * len(edges)
    assert calls["show"] == len(nodes) + 1  # and one for the facts of the commits
    assert len(present) == len(nodes) and set(present.values()) == {1}
    assert calls["log"] == 1
    assert reads["acts"] == EDGE_SHOW_ACT_READS


def test_graph_status_verbose_reads_the_acts_a_fixed_number_of_times(
    options: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, reads = _counted(monkeypatch, ["graph", "status", "-v", *options])

    assert reads["acts"] == ACT_READS
    assert not calls
