"""The choices of the line differences of ``edge show -v`` at their edges.

The specifications cover the behaviour of the requirements. These tests cover a
hash that one side holds, a repository that is not configured, a path that
leads out of the repository, and files that are not plain UTF-8 text.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import drift
from affirmatrix.cli import _changes, _colour, _repository
from affirmatrix.records import ContentAnchor

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not on PATH")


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


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    return completed.stdout.strip()


class Repository:
    def __init__(self, root: Path, files: dict[str, bytes]) -> None:
        self.root = root
        root.mkdir()
        _git(root, "init", "-q")
        for name, data in files.items():
            (root / name).write_bytes(data)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "--allow-empty", "-m", "first commit")
        self.revision = _git(root, "rev-parse", "HEAD")
        self.changes = _changes.ContentChanges(case_configuration.repositories(content=root))

    def entry(self, *hashes: drift.HashComparison) -> dict:
        return self.changes.entry(hashes, self.revision)


def _anchor(path: str, data: bytes = b"", repository: str = "content") -> ContentAnchor:
    return ContentAnchor(
        digest=hashlib.sha256(data).digest(), repository=repository, path=path, locator="file"
    )


def _hash(
    name: str,
    recorded: ContentAnchor | None,
    current: ContentAnchor | None,
    status: drift.HashStatus = drift.HashStatus.DIFFERING,
) -> drift.HashComparison:
    return drift.HashComparison(
        name=name, status=status, recorded=recorded, current=current, source_revision="x"
    )


@pytest.mark.parametrize(
    ("status", "side"),
    [(drift.HashStatus.RECORDED_ONLY, 0), (drift.HashStatus.CURRENT_ONLY, 1)],
)
def test_a_hash_that_one_side_holds_uses_that_path_for_both(
    status: drift.HashStatus, side: int, tmp_path: Path
) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"old\n"})
    (repo.root / "a").write_bytes(b"new\n")
    anchors: list[ContentAnchor | None] = [None, None]
    anchors[side] = _anchor("a")

    entry = repo.entry(_hash("bodyHash", *anchors, status=status))

    assert entry["unchanged"] is False
    (item,) = entry["files"]
    assert (item["before"], item["after"]) == ("a", "a")
    assert "\n-old\n+new\n" in item["diff"]


def test_an_end_with_only_matching_hashes_reads_nothing(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {})
    anchor = _anchor("absent", repository="not-configured")

    entry = repo.entry(_hash("contentHash", anchor, anchor, drift.HashStatus.MATCHING))

    assert entry == {"revision": repo.revision, "unchanged": True, "files": []}


def test_a_changed_end_with_no_configured_repository_says_so(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {})
    anchor = _anchor("a", repository="elsewhere")

    entry = repo.entry(_hash("contentHash", anchor, anchor))

    assert entry["files"] is None
    assert entry["error"] == "elsewhere: no repository is configured for it"
    (line,) = _changes.text_lines("to", entry, set(), _colour.OFF)
    assert line == (
        f"  before-content @ to (revision {repo.revision}): not available: "
        "elsewhere: no repository is configured for it"
    )


def test_an_old_file_that_is_not_at_the_revision_takes_the_whole_end(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"old\n"})

    entry = repo.entry(
        _hash("apiHash", _anchor("a"), _anchor("a")),
        _hash("bodyHash", _anchor("never"), _anchor("a")),
    )

    assert entry["files"] is None
    assert entry["error"].startswith("content: ")


@pytest.mark.parametrize("how", ["parent", "absolute", "link"])
def test_a_present_path_that_leads_out_of_the_repository_is_not_read(
    how: str, tmp_path: Path
) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"old\n"})
    secret = tmp_path / "secret"
    secret.write_bytes(b"not for the report\n")
    path = {"parent": "../secret", "absolute": str(secret), "link": "link"}[how]
    (repo.root / "link").symlink_to(secret)

    entry = repo.entry(_hash("contentHash", _anchor("a"), _anchor(path)))

    (item,) = entry["files"]
    assert item["diff"] is None
    assert item["error"] == f"{path}: the path leads out of the repository"
    assert "not for the report" not in "\n".join(
        _changes.text_lines("to", entry, set(), _colour.OFF)
    )


def test_a_present_file_that_is_a_pipe_is_not_opened(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / "pipe")

    with pytest.raises(_repository.RepositoryError, match="not a regular file"):
        _repository.read_working_file(tmp_path, Path("pipe"))


def test_a_last_line_without_a_line_end_does_not_garble_the_difference(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"same\nold"})
    (repo.root / "a").write_bytes(b"same\nnew")

    (item,) = repo.entry(_hash("contentHash", _anchor("a"), _anchor("a")))["files"]

    marker = "\\ No newline at end of file\n"
    assert item["diff"].endswith(f" same\n-old\n{marker}+new\n{marker}")


def test_bytes_that_are_not_utf_8_are_replaced(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"old \xff\n"})
    (repo.root / "a").write_bytes(b"new \xfe\n")

    (item,) = repo.entry(_hash("contentHash", _anchor("a"), _anchor("a")))["files"]

    assert "\n-old �\n+new �\n" in item["diff"]


def test_the_headers_name_both_paths_and_the_short_revision(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"old\n"})
    (repo.root / "b").write_bytes(b"new\n")

    (item,) = repo.entry(_hash("contentHash", _anchor("a"), _anchor("b")))["files"]

    assert item["diff"].startswith(f"--- a ({repo.revision[:12]})\n+++ b (now)\n@@ ")


def test_a_moved_file_is_shown_once_and_named_by_its_present_path(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "repo", {"a": b"old\n"})
    (repo.root / "b").write_bytes(b"new\n")
    moved = _hash("contentHash", _anchor("a"), _anchor("b"))
    shown: set[_changes.Differences] = set()

    first = _changes.text_lines("to", repo.entry(moved), shown, _colour.OFF)
    further = _changes.text_lines("to", repo.entry(moved), shown, _colour.OFF)

    assert f"    --- a ({repo.revision[:12]})" in first
    assert further == [first[0], "    same differences as above: b"]


def test_the_same_path_in_two_repositories_is_two_files(tmp_path: Path) -> None:
    repositories = {}
    for name in ("one", "two"):
        repo = Repository(tmp_path / name, {"a": b"old\n"})
        (repo.root / "a").write_bytes(b"new\n")
        repositories[name] = repo.root
    changes = _changes.ContentChanges(case_configuration.repositories(**repositories))
    shown: set[_changes.Differences] = set()

    for name in repositories:
        anchor = _anchor("a", repository=name)
        entry = changes.entry((_hash("contentHash", anchor, anchor),), "HEAD")
        lines = _changes.text_lines("to", entry, shown, _colour.OFF)

        assert "    +new" in lines
