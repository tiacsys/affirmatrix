"""The search for recording commits, compared with the pickaxe of git.

One search serves every event of a command. Its answer for one event must be
the answer of ``git log --reverse -S<pattern>`` for that event, which is a
search for each event. That command stays here, and only here, as the
reference.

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

DOCUMENT = PurePosixPath("events/review_events.jsonld")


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

    def write(self, text: str, path: PurePosixPath = DOCUMENT) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self, text: str | None = None) -> str:
        if text is not None:
            self.write(text)
        self._tick()
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", f"commit {self.clock}")
        return self.git("rev-parse", "HEAD").strip()

    def merge(self, branch: str, text: str) -> str:
        """Merge ``branch``, and give the document the content ``text``."""
        self._tick()
        self.git("merge", "-q", "--no-ff", "--no-commit", branch, check=False)
        return self.commit(text)

    def _tick(self) -> None:
        self.clock += 1
        for role in ("AUTHOR", "COMMITTER"):
            os.environ[f"GIT_{role}_DATE"] = f"{1_700_000_000 + self.clock} +0000"


def document(*entries: str) -> str:
    return '{"@graph": [\n' + ",\n".join(entries) + "\n]}\n"


def entry(identifier: str, *, colon: str = ": ", reason: str = "") -> str:
    return f'{{"id"{colon}"{identifier}", "seg:reason": "{reason}"}}'


def reference(history: History, identifier: str) -> str | None:
    """The search for one event: the pickaxe of git."""
    escaped = "".join(f"\\{one}" if one in "\\.[]{}()*+?^$|" else one for one in identifier)
    found = history.git(
        "log",
        "--reverse",
        "--format=%H",
        "--no-textconv",
        "--pickaxe-regex",
        f'-S"id"[[:space:]]*:[[:space:]]*"{escaped}"',
        "--",
        DOCUMENT.as_posix(),
    ).split()
    return found[0] if found else None


def assert_same(history: History, identifiers: list[str]) -> dict[str, str | None]:
    expected = {one: reference(history, one) for one in identifiers}
    found = _repository.find_recording_commits(history.root, DOCUMENT, identifiers)
    assert {one: str(found[one]) if one in found else None for one in identifiers} == expected
    return expected


def awkward_history(root: Path) -> tuple[History, list[str]]:
    history = History(root)
    created = entry("e/created")
    free = entry("e/free", reason='see \\"id\\": \\"e/later\\" and e/later')
    spaced = entry("e/spaced", colon=" \t:\n\n  ")
    special = entry("e/a.b+(c)[1]|$^*?{2}\\")
    again = entry("e/again")
    history.commit()  # the document is absent
    history.commit(document(created))
    history.commit(document(created, free, again))
    history.commit(document(created, free, spaced, special))  # "again" is removed
    history.commit(document(created, free, spaced, special, again))
    history.commit(document(created, free, spaced, special, again, entry("e/later")))

    (history.root / DOCUMENT).rename(history.root / "events" / "moved.jsonld")
    history.commit()
    history.write(document(created, entry("e/renamed")))
    (history.root / "events" / "moved.jsonld").unlink()
    history.commit()

    base = document(created, entry("e/renamed"))
    history.git("checkout", "-q", "-b", "side")
    history.commit(document(created, entry("e/renamed"), entry("e/side")))
    history.git("checkout", "-q", "main")
    history.commit(document(entry("e/main"), created, entry("e/renamed")))
    history.merge(
        "side",
        document(entry("e/main"), created, entry("e/renamed"), entry("e/side"), entry("e/merge")),
    )
    history.git("checkout", "-q", "-b", "dropped")
    history.commit(base + entry("e/dropped"))
    history.git("checkout", "-q", "main")
    history.merge("dropped", document(created))  # the merge keeps none of the branch
    history.write(document(created, entry("e/draft")))
    identifiers = [
        "e/created",
        "e/free",
        "e/spaced",
        "e/a.b+(c)[1]|$^*?{2}\\",
        "e/again",
        "e/later",
        "e/renamed",
        "e/side",
        "e/main",
        "e/merge",
        "e/dropped",
        "e/draft",
        "e/never",
        "e/creat",
    ]
    return history, identifiers


def test_one_search_gives_the_answers_of_a_pickaxe_for_each_event(tmp_path: Path) -> None:
    history, identifiers = awkward_history(tmp_path / "repo")

    answers = assert_same(history, identifiers)

    found = {one for one, commit in answers.items() if commit is not None}
    assert {"e/created", "e/spaced", "e/a.b+(c)[1]|$^*?{2}\\", "e/later", "e/side"} <= found
    assert {"e/draft", "e/never", "e/creat"}.isdisjoint(found)


def test_the_settings_of_the_user_do_not_change_the_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    history, identifiers = awkward_history(tmp_path / "repo")
    expected = assert_same(history, identifiers)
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

    found = _repository.find_recording_commits(history.root, DOCUMENT, identifiers)
    facts = _repository.read_commits(history.root, set(found.values()))

    assert {one: str(found[one]) if one in found else None for one in identifiers} == expected
    assert set(facts) == set(found.values())


@pytest.mark.parametrize("seed", range(6))
def test_one_search_and_the_pickaxe_agree_on_histories_with_branches(
    tmp_path: Path, seed: int
) -> None:
    chance = random.Random(seed)
    identifiers = [f"e/{number}" for number in range(8)]

    def some_document() -> str:
        chosen = chance.sample(identifiers, chance.randrange(len(identifiers)))
        return document(*(entry(one) for one in chosen for _ in range(chance.choice((1, 1, 2)))))

    history = History(tmp_path / "repo")
    history.commit(some_document())
    branches = ["main"]
    for step in range(20):
        action = chance.choice(("commit", "commit", "branch", "switch", "merge", "delete"))
        if action == "branch":
            branches.append(f"b{step}")
            history.git("checkout", "-q", "-b", branches[-1])
        elif action == "switch":
            history.git("checkout", "-q", chance.choice(branches))
        elif action == "merge":
            history.merge(chance.choice(branches), some_document())
        elif action == "delete":
            (history.root / DOCUMENT).unlink(missing_ok=True)
            history.commit()
        else:
            history.commit(some_document())

    assert_same(history, identifiers)


def test_a_blob_that_git_cannot_give_fails_the_search(tmp_path: Path) -> None:
    history = History(tmp_path / "repo")
    history.commit(document(entry("e/1")))
    history.commit(document(entry("e/1"), entry("e/2")))
    blob = history.git("rev-parse", f"HEAD~1:{DOCUMENT}").strip()
    (history.root / ".git" / "objects" / blob[:2] / blob[2:]).unlink()

    with pytest.raises(_repository.RepositoryError):
        _repository.find_recording_commits(history.root, DOCUMENT, ["e/1"])
