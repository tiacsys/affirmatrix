"""A judgement's inputs: explicit, discovered, or refused (SEG-SREQ-105…113).

Discovery and cleanliness are exercised against a real, throwaway git
repository — the same discipline ``test_cli_repository.py`` uses — since a
node's anchor must name a repository the configuration maps for either to
apply at all; the command-line test modules locate no repository for the
would-be store's anchors, which is why they pass ``--revision`` explicitly
throughout and do not exercise discovery end to end.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

import case_configuration
from affirmatrix import config, records
from affirmatrix.cli import _judgement

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not on PATH")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "Test")
    (root / "module.py").write_text("original content\n", encoding="utf-8")
    _git(root, "add", "module.py")
    _git(root, "commit", "-q", "-m", "first commit")
    return root


def _anchor(repository: str, path: str = "module.py") -> records.ContentAnchor:
    return records.ContentAnchor(
        digest=hashlib.sha256(b"x").digest(), repository=repository, path=path, locator="file"
    )


def _node(repository: str) -> records.NodeRecord:
    return records.NodeRecord("pkg.fn", "Implementation", {"contentHash": _anchor(repository)})


def test_a_given_revision_overrides_discovery(repo: Path) -> None:
    """SEG-SREQ-109."""
    node = _node("implementation")
    cfg = case_configuration.repositories(implementation=repo)
    assert _judgement.resolve_revision(node, config=cfg, given="a" * 40, label="x") == "a" * 40


def test_a_given_full_hash_reads_no_repository(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """SEG-SREQ-109."""

    def no_read(*_: object, **__: object) -> bytes:
        raise AssertionError("a repository was read")

    monkeypatch.setattr(_judgement._repository, "_run", no_read)
    cfg = case_configuration.repositories(implementation=repo)
    node = _node("implementation")
    assert _judgement.resolve_revision(node, config=cfg, given="b" * 64, label="x") == "b" * 64


@pytest.mark.parametrize("given", ["", "HEAD", "abc", "ABCDEF0", "a" * 65, "--all"])
def test_a_given_value_that_is_no_hash_is_refused_without_a_repository(given: str) -> None:
    """SEG-SREQ-379."""
    with pytest.raises(_judgement.JudgementError, match="is not a commit hash"):
        _judgement.resolve_revision(
            _node("not-configured-anywhere"),
            config=case_configuration.repositories(),
            given=given,
            label="x",
        )


def test_a_revision_is_discovered_when_the_repository_is_mapped(repo: Path) -> None:
    """SEG-SREQ-107."""
    node = _node("implementation")
    cfg = case_configuration.repositories(implementation=repo)
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
    )
    revision = _judgement.resolve_revision(node, config=cfg, given=None, label="x")
    assert revision == completed.stdout.strip()


def test_a_dirty_anchor_refuses_a_discovered_revision(repo: Path) -> None:
    """SEG-SREQ-108."""
    (repo / "module.py").write_text("changed after affirmation\n", encoding="utf-8")
    node = _node("implementation")
    cfg = case_configuration.repositories(implementation=repo)
    with pytest.raises(_judgement.JudgementError, match="module.py"):
        _judgement.resolve_revision(node, config=cfg, given=None, label="x")


def test_an_unmapped_repository_requires_an_explicit_revision() -> None:
    """SEG-SREQ-110."""
    node = _node("not-configured-anywhere")
    cfg = case_configuration.repositories()
    with pytest.raises(_judgement.JudgementError, match="repository"):
        _judgement.resolve_revision(node, config=cfg, given=None, label="x")


def test_a_configured_role_vocabulary_is_enforced() -> None:
    """SEG-SREQ-113."""
    cfg = config.Config(namespace="https://example.org/", roles=frozenset({"SoftwareEngineer"}))
    _judgement.check_role("SoftwareEngineer", cfg)  # does not raise
    with pytest.raises(_judgement.JudgementError, match="role"):
        _judgement.check_role("TestEngineer", cfg)


def test_no_configured_vocabulary_accepts_every_role() -> None:
    _judgement.check_role("anything at all", case_configuration.repositories())


def test_the_gates_revision_follows_the_same_rule_as_an_endpoints(repo: Path) -> None:
    """SEG-SREQ-112."""
    cfg = case_configuration.repositories(implementation=repo, tested="implementation")
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
    )
    assert _judgement.resolve_gate_revision(cfg, given=None) == completed.stdout.strip()
    assert _judgement.resolve_gate_revision(cfg, given="b" * 40) == "b" * 40


def test_the_gates_revision_requires_an_explicit_value_when_unconfigured() -> None:
    with pytest.raises(_judgement.JudgementError, match="revision"):
        _judgement.resolve_gate_revision(case_configuration.repositories(), given=None)


def _given(current: str | None) -> argparse.Namespace:
    return argparse.Namespace(current=current)


def test_resolve_current_requires_a_producer_when_neither_is_given() -> None:
    with pytest.raises(_judgement.JudgementError, match="no entry in 'records'"):
        _judgement.resolve_current(_given(None), case_configuration.repositories())


def test_resolve_current_with_a_directory_is_the_store_loader_despite_configured_readers(
    would_be_store_copy: Path, composed_config
) -> None:
    from affirmatrix.sources.store import StoreLoader

    loaded = config.load(composed_config().parent)
    source = _judgement.resolve_current(_given(str(would_be_store_copy)), loaded).stream
    assert isinstance(source, StoreLoader)
    assert source.root == would_be_store_copy


def test_resolve_current_folds_a_missing_reader_export_into_a_judgement_error(
    composed_config,
) -> None:
    path = composed_config(content=False)
    path.write_text(path.read_text(encoding="utf-8").replace("needs.json", "absent.json"))
    with pytest.raises(_judgement.JudgementError, match="cannot be read"):
        _judgement.resolve_current(_given(None), config.load(path.parent))


def test_resolve_timestamp_defaults_to_now_and_is_timezone_aware() -> None:
    stamp = _judgement.resolve_timestamp(None)
    assert stamp.tzinfo is not None


def test_resolve_evaluation_date_parses_an_explicit_iso_date() -> None:
    assert _judgement.resolve_evaluation_date("2030-01-02").isoformat() == "2030-01-02"


def test_the_gates_revision_of_a_repository_git_cannot_read_is_a_judgement_error(
    tmp_path: Path,
) -> None:
    """SEG-SREQ-208: no obtainable revision is a request the command line cannot judge."""
    cfg = case_configuration.repositories(implementation=tmp_path, tested="implementation")
    with pytest.raises(_judgement.JudgementError, match="cannot be read"):
        _judgement.resolve_gate_revision(cfg, given=None)
