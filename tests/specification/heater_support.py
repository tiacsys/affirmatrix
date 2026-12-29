"""A workspace of the water-heater example, for the tests that need real git repositories.

Not a specification. The example (``examples/water-heater``) has a project of three
commits, and for each commit a documentation build and a test run that name it.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from affirmatrix.case import RULES_ENTRY
from affirmatrix.cli import main

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "water-heater"
FIRST, LOWERED, FOLLOWED = "1-start", "2-limit-lowered", "3-code-follows"


def _script():
    spec = importlib.util.spec_from_file_location("water_heater", EXAMPLE / "workspace.py")
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def set_up(root: Path, state: str = FIRST) -> str:
    """Bring the workspace to a state, and return the commit of the project."""
    return _script().set_up(root, state)


def name_the_rules(case: Path) -> None:
    """Bring the starter rules into the case and name them, as the first tutorial does."""
    assert main(["case", "init", "--case", str(case)]) == 0
    with (case / "affirmatrix.yaml").open("a", encoding="utf-8") as layer:
        layer.write(f"\n{RULES_ENTRY}\n")


def open_case(root: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    """A workspace in its first state, with the case synced, as the working directory."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    set_up(root)
    monkeypatch.chdir(root)
    name_the_rules(root / "case")
    assert main(["case", "sync"]) == 0
    capsys.readouterr()
    return root


def git(repository: Path, *argv: str) -> str:
    """Run git in a repository of a test, with a name of its own, and return its output."""
    identity = ["-c", "user.name=Tester", "-c", "user.email=tester@example.org"]
    done = subprocess.run(
        ["git", *identity, *argv], cwd=repository, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def build_of(root: Path, state: str) -> None:
    """Put the documentation build of a state into the workspace, whatever its commit is."""
    shutil.rmtree(root / "generated")
    shutil.copytree(EXAMPLE / state / "generated", root / "generated")


def run(capsys, *argv: str) -> tuple[int, str]:
    """The exit status and the whole output of one command."""
    capsys.readouterr()
    try:
        status = main(list(argv))
    except SystemExit as stopped:
        status = int(stopped.code or 0)
    captured = capsys.readouterr()
    return status, captured.out + captured.err


def files(root: Path) -> dict[str, bytes]:
    """Every file below a directory, by its path in it."""
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
