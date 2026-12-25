"""Shared helpers for the specifications of a revision that is given to edge affirm.

Not a specification. The modules that realize specifications import these
helpers. They make commits and other git objects whose hashes start with the
same digits, and they read the recorded review events of a case.

A pair of hashes with the same first digits is found by search. The search
counts up from zero over texts that differ in one number, so it finds the same
pair on each run for the same repository.

This module is also the one place that names the store interface which takes
review events together with node and edge records. When the final name differs,
this module changes and no test does.
"""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

from affirmatrix import case
from affirmatrix.records import EdgeRecord, NodeRecord, ReviewEvent

from . import extraction_support as base
from . import repository_reads_support as reads

#: The number of digits of an abbreviated hash in these specifications.
SHORT = 7


def affirm(
    fixture: base.Fixture, capsys: pytest.CaptureFixture[str], source: str, *extra: str
) -> tuple[int, str]:
    """Affirm the edge from ``source`` to REQ-A. A crash is an answer, not an error."""
    arguments = [
        "edge", "affirm", "--case", str(fixture.case), "--config", str(fixture.config),
        "--current", str(fixture.current), "--kind", "Refines", "--from", source,
        "--to", "REQ-A", "--role", "Reviewer", "--reason", "checked", *extra,
    ]  # fmt: skip
    return reads.attempt(arguments, capsys)


def recorded_revisions(case_root: Path) -> list[tuple[str, str]]:
    """The two source revisions of each review event, in the order recorded."""
    return [
        (event.from_source_revision, event.to_source_revision)
        for event in case.AffirmationStore(root=case_root).review_events()
    ]


def write_together(
    store: case.AffirmationStore,
    nodes: Iterable[NodeRecord],
    edges: Iterable[EdgeRecord],
    events: Iterable[ReviewEvent],
) -> None:
    """Request one write of node records, edge records and review events."""
    store.write_records(nodes, edges, events=events)


# --- git objects with chosen first digits ----------------------------------------


def _identifier(kind: str, content: bytes) -> str:
    """The SHA-1 identifier that git gives to an object."""
    header = f"{kind} {len(content)}\0".encode()
    return hashlib.sha1(header + content, usedforsecurity=False).hexdigest()


def _store(repository: Path, kind: str, content: bytes) -> str:
    """Write one object into the repository and give its identifier."""
    assert reads.REAL_GIT is not None
    completed = subprocess.run(
        [reads.REAL_GIT, "hash-object", "-t", kind, "-w", "--stdin"],
        cwd=repository,
        check=True,
        capture_output=True,
        input=content,
        env=reads.clean_environment(None),
    )
    identifier = completed.stdout.decode("ascii").strip()
    assert identifier == _identifier(kind, content)
    return identifier


def _commit_text(repository: Path) -> Callable[[int], bytes]:
    """A function from a number to the content of a commit of the current tree."""
    tree = reads.git(repository, "rev-parse", "HEAD^{tree}")
    person = "Test <test@example.com> 1700000000 +0000"

    def content(number: int) -> bytes:
        return f"tree {tree}\nauthor {person}\ncommitter {person}\n\nnumber {number}\n".encode()

    return content


def _blob_text(number: int) -> bytes:
    return f"number {number}\n".encode()


def _keep(repository: Path, branch: str, commit: str) -> None:
    reads.git(repository, "update-ref", f"refs/heads/{branch}", commit)


def commits_that_start_with(repository: Path, digits: str) -> list[str]:
    """Every commit of the repository whose hash starts with ``digits``."""
    listed = reads.git(repository, "rev-list", "--all").splitlines()
    return [commit for commit in listed if commit.startswith(digits)]


def two_commits_with_one_abbreviation(repository: Path) -> str:
    """Add two commits, each on a branch, whose hashes start with the same digits."""
    content = _commit_text(repository)
    seen: dict[str, int] = {}
    number = 0
    while (digits := _identifier("commit", content(number))[:SHORT]) not in seen:
        seen[digits] = number
        number += 1
    for branch, one in (("pair-one", seen[digits]), ("pair-two", number)):
        _keep(repository, branch, _store(repository, "commit", content(one)))
    assert len(commits_that_start_with(repository, digits)) == 2
    return digits


def commit_and_blob_with_one_abbreviation(repository: Path) -> str:
    """Add a commit on a branch, and a blob, whose hashes start with the same digits.

    Give the full hash of the commit.
    """
    content = _commit_text(repository)
    commits: dict[str, int] = {}
    blobs: dict[str, int] = {}
    number = 0
    while True:
        commits.setdefault(_identifier("commit", content(number))[:SHORT], number)
        blobs.setdefault(_identifier("blob", _blob_text(number))[:SHORT], number)
        for digits in (
            _identifier("commit", content(number))[:SHORT],
            _identifier("blob", _blob_text(number))[:SHORT],
        ):
            if digits in commits and digits in blobs:
                commit = _store(repository, "commit", content(commits[digits]))
                _keep(repository, "beside-a-blob", commit)
                _store(repository, "blob", _blob_text(blobs[digits]))
                assert commits_that_start_with(repository, digits) == [commit]
                return commit
        number += 1


def digits_of_no_object(repository: Path) -> str:
    """The first digits of a hash that no object of the repository has."""
    listed = reads.git(
        repository, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)"
    ).splitlines()
    number = 0
    while any(name.startswith(_identifier("blob", _blob_text(number))[:SHORT]) for name in listed):
        number += 1
    return _identifier("blob", _blob_text(number))[:SHORT]


def lines_with(text: str, word: str) -> list[str]:
    """The lines of ``text`` that hold ``word``, each with ``word`` cut out."""
    return [line.replace(word, " ") for line in text.splitlines() if word in line]
