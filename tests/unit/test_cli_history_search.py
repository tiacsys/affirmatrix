"""The search for recording commits, compared with one search of git for each act.

One search serves every act of a command. Its answer for one act must be the first
answer of ``git log --reverse --diff-filter=A`` for the file of that act. That command
stays here, and only here, as the reference.

Each history is built in ``tmp_path`` with an identity of its own and with no
global or system configuration.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
from pathlib import Path, PurePosixPath

import pytest

from affirmatrix.cli import _repository

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not on PATH")

ACTS = PurePosixPath("acts")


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


class History:
    """A scratch repository whose commits have rising dates."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.clock = 0
        root.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str, check: bool = True) -> str:
        completed = subprocess.run(
            ["git", *args], cwd=self.root, check=check, capture_output=True, text=True
        )
        return completed.stdout

    def add(self, *names: str) -> None:
        for name in names:
            target = self.root / path_of(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f"act {name}\n", encoding="utf-8")

    def remove(self, *names: str) -> None:
        for name in names:
            (self.root / path_of(name)).unlink(missing_ok=True)

    def commit(self, *names: str) -> str:
        self.add(*names)
        self._tick()
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", f"commit {self.clock}")
        return self.git("rev-parse", "HEAD").strip()

    def merge(self, branch: str) -> str:
        self._tick()
        self.git("merge", "-q", "--no-ff", "--no-commit", branch, check=False)
        return self.commit()

    def _tick(self) -> None:
        self.clock += 1
        for role in ("AUTHOR", "COMMITTER"):
            os.environ[f"GIT_{role}_DATE"] = f"{1_700_000_000 + self.clock} +0000"


def path_of(name: str) -> PurePosixPath:
    return ACTS / f"{name}.jsonld"


def reference(history: History, name: str) -> str | None:
    """The search for one act: the commits that added its file, the earliest one first."""
    found = history.git(
        "log",
        "--reverse",
        "--format=%H",
        "--diff-filter=A",
        "--no-renames",
        "--root",
        "--",
        path_of(name).as_posix(),
    ).split()
    return found[0] if found else None


def assert_same(history: History, names: list[str]) -> dict[str, str | None]:
    expected = {one: reference(history, one) for one in names}
    assert answers(history, names) == expected
    return expected


def answers(history: History, names: list[str]) -> dict[str, str | None]:
    found = _repository.find_recording_commits(history.root, [path_of(one) for one in names])
    return {one: str(found[path_of(one)]) if path_of(one) in found else None for one in names}


def awkward_history(root: Path) -> tuple[History, list[str]]:
    history = History(root)
    history.commit("first")  # the root commit adds an act
    history.commit("again", "gone")
    history.remove("again", "gone")
    history.commit("renamed")  # the same content under a new name would be a rename
    history.commit("again")
    history.git("checkout", "-q", "-b", "side")
    history.commit("side")
    history.git("checkout", "-q", "main")
    history.commit("main")
    history.merge("side")
    history.add("draft")
    return history, ["first", "again", "gone", "renamed", "side", "main", "draft", "never"]


def test_one_search_gives_the_answers_of_one_search_for_each_act(tmp_path: Path) -> None:
    history, names = awkward_history(tmp_path / "repo")

    found = assert_same(history, names)

    assert {one for one, commit in found.items() if commit is None} == {"draft", "never"}
    assert found["first"] == history.git("rev-list", "--max-parents=0", "HEAD").strip()


def test_no_act_needs_no_search(tmp_path: Path) -> None:
    assert _repository.find_recording_commits(tmp_path / "missing", []) == {}


def test_the_settings_of_the_user_do_not_change_the_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    history, names = awkward_history(tmp_path / "repo")
    expected = assert_same(history, names)
    settings = tmp_path / "gitconfig"
    settings.write_text(
        "[log]\n showSignature = true\n follow = true\n showRoot = false\n"
        " abbrevCommit = true\n diffMerges = separate\n decorate = full\n"
        "[color]\n ui = always\n"
        "[core]\n abbrev = 7\n"
        "[diff]\n external = false\n noprefix = true\n renames = copies\n algorithm = patience\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(settings))

    assert answers(history, names) == expected
    commits = {_repository.Revision(commit) for commit in expected.values() if commit}
    assert set(_repository.read_commits(history.root, commits)) == commits


@pytest.mark.parametrize("seed", range(6))
def test_both_searches_agree_on_histories_with_branches(tmp_path: Path, seed: int) -> None:
    chance = random.Random(seed)
    names = [f"act{number}" for number in range(8)]

    def some() -> list[str]:
        return chance.sample(names, chance.randrange(1, 4))

    history = History(tmp_path / "repo")
    history.commit(*some())
    branches = ["main"]
    for step in range(20):
        action = chance.choice(("commit", "commit", "branch", "switch", "merge", "delete"))
        if action == "branch":
            branches.append(f"b{step}")
            history.git("checkout", "-q", "-b", branches[-1])
        elif action == "switch":
            history.git("checkout", "-q", chance.choice(branches))
        elif action == "merge":
            history.merge(chance.choice(branches))
        elif action == "delete":
            history.remove(*some())
            history.commit()
        else:
            history.commit(*some())

    assert_same(history, names)
