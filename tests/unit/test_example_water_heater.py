"""The water-heater example (``examples/water-heater``), from an empty case to a proof.

The example has the files that real projects give the tool: a sphinx-needs
export, Doxygen XML and run bundles. These tests read the checked-in files.
Only the last one makes them again, and needs Doxygen, a C compiler and
sphinx-needs for that.
"""

from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

import affirmed_edges
from affirmatrix.cli import main
from specification.heater_support import name_the_rules

_EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "water-heater"
_SCOPE = ["--scope", "WH-NEED-1", "--scope", "WH-NEED-2"]


@pytest.fixture(autouse=True)
def _no_git_configuration_of_the_user(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def scripts(monkeypatch: pytest.MonkeyPatch):
    """The two scripts of the example, imported as ``generate.py`` imports them."""
    monkeypatch.syspath_prepend(str(_EXAMPLE))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    return importlib.import_module("workspace"), importlib.import_module("generate")


def _run(capsys, *argv: str) -> str:
    capsys.readouterr()
    status = main(list(argv))
    out = capsys.readouterr().out
    assert status == 0, out
    return out


def _to_affirm(capsys) -> list[dict[str, str]]:
    return json.loads(_run(capsys, "edge", "show", "--needs-affirmation", "--json"))["edges"]


def _affirm_all(capsys) -> None:
    for edge in _to_affirm(capsys):
        selector = ("--kind", edge["kind"], "--from", edge["from"], "--to", edge["to"])
        _run(capsys, "edge", "affirm", *selector, "--role", "software maintainer", "--reason", "ok")
    affirmed_edges.commit_case(Path("case"))


def _prove(capsys, run: str) -> None:
    location = f"test-run=runs/{run}"
    out = _run(capsys, "proof", "generate", *_SCOPE, "--input", location)
    snapshot = out.split("snapshot: ")[1].split()[0]
    _run(capsys, "proof", "verify", snapshot, "--input", location)


def _start(scripts, capsys, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A workspace in state 1 with every link affirmed."""
    workspace, _ = scripts
    workspace.set_up(tmp_path, "1-start")
    monkeypatch.chdir(tmp_path)
    name_the_rules(tmp_path / "case")
    _run(capsys, "case", "sync")
    assert len(_to_affirm(capsys)) == 9
    _affirm_all(capsys)
    return workspace


def _advance(workspace, capsys, tmp_path: Path, state: str) -> None:
    workspace.set_up(tmp_path, state)
    _run(capsys, "case", "sync")


def test_the_start_reaches_a_verified_proof(scripts, capsys, tmp_path, monkeypatch) -> None:
    _start(scripts, capsys, tmp_path, monkeypatch)

    _prove(capsys, "1-start")


def test_the_lower_limit_asks_for_three_affirmations(
    scripts, capsys, tmp_path, monkeypatch
) -> None:
    workspace = _start(scripts, capsys, tmp_path, monkeypatch)

    _advance(workspace, capsys, tmp_path, "2-limit-lowered")

    assert len(_to_affirm(capsys)) == 3
    _affirm_all(capsys)
    _prove(capsys, "2-limit-lowered")


def test_the_code_change_needs_its_own_run(scripts, capsys, tmp_path, monkeypatch) -> None:
    workspace = _start(scripts, capsys, tmp_path, monkeypatch)
    _advance(workspace, capsys, tmp_path, "2-limit-lowered")
    _affirm_all(capsys)

    _advance(workspace, capsys, tmp_path, "3-code-follows")

    assert len(_to_affirm(capsys)) == 3
    _affirm_all(capsys)
    old = ["proof", "generate", *_SCOPE, "--input", "test-run=runs/2-limit-lowered"]
    assert main(old) == 1
    assert "differs from the current revision" in capsys.readouterr().out
    _prove(capsys, "3-code-follows")


@pytest.mark.parametrize(
    "state", ["1-start", "2-limit-lowered", "3-code-follows"], ids=["start", "lowered", "follows"]
)
def test_the_run_names_the_commit_of_its_state(scripts, tmp_path: Path, state: str) -> None:
    workspace, _ = scripts

    revision = workspace.set_up(tmp_path, state)

    bundle = tmp_path / "runs" / state
    assert (bundle / "water-heater.sha").read_text(encoding="utf-8") == f"{revision}\n"
    assert (bundle / "water-heater.dirty").read_bytes() == b""


def test_a_workspace_never_replaces_a_project_of_another_origin(scripts, tmp_path: Path) -> None:
    workspace, _ = scripts
    other = tmp_path / "water-heater" / "mine.txt"
    other.parent.mkdir()
    other.write_text("keep", encoding="utf-8")

    with pytest.raises(ValueError, match="not a project that this script made"):
        workspace.set_up(tmp_path, "1-start")

    assert other.read_text(encoding="utf-8") == "keep"


def test_the_checked_in_files_are_current(scripts, capsys) -> None:
    _, generate = scripts
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    try:
        tools = generate.find_tools()
    except generate.ToolMissing as missing:
        pytest.skip(str(missing))
    version = generate.doxygen_version(tools["doxygen"])
    if version != generate.DOXYGEN_VERSION:
        pytest.skip(f"Doxygen {version} is not the pinned {generate.DOXYGEN_VERSION}")

    status = generate.main(["--check"])

    assert status == 0, capsys.readouterr()
