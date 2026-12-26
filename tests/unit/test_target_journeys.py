"""The listener for target journeys (``tests/scenarios/targets.py``).

Each test runs Robot Framework on small scenario files in a temporary directory.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("robot", reason="Robot Framework is not installed (group 'scenarios')")

from robot.api import ExecutionResult  # noqa: E402

_LISTENER = Path(__file__).resolve().parents[1] / "scenarios" / "targets.py"

_KEYWORDS = """
*** Keywords ***
a step that works
    No Operation
a step that fails
    Fail    the reason
"""
_REMOVE = "The target is reached. Remove the tag 'target' from this scenario."


def _scenario(*lines: str, tag: str = "target", settings: str = "") -> str:
    head = f"*** Settings ***\n{settings}\n" if settings else ""
    tags = [f"[Tags]    {tag}"] if tag else []
    body = "".join(f"    {line}\n" for line in [*tags, *lines])
    return f"{head}*** Test Cases ***\nthe scenario\n{body}{_KEYWORDS}"


def _robot(tmp_path: Path, text: str, *, listener: bool = True):
    """Run one scenario file: the exit status, the scenario and the console."""
    suite = tmp_path / "suite.robot"
    suite.write_text(text, encoding="utf-8")
    options = ["--listener", str(_LISTENER)] if listener else []
    done = subprocess.run(
        [sys.executable, "-B", "-m", "robot", *options, "--outputdir", str(tmp_path / "out")]
        + ["--log", "NONE", "--report", "NONE", str(suite)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    (test,) = ExecutionResult(tmp_path / "out" / "output.xml").suite.tests
    return done.returncode, test, done.stdout


@pytest.mark.parametrize(
    ("step", "reason"),
    [
        ("Then a step that fails", "the reason"),
        ("Then nobody wrote this", "No keyword with name 'Then nobody wrote this' found."),
    ],
    ids=["failing", "no-keyword"],
)
@pytest.mark.parametrize("tag", ["target", "Target"], ids=["lower", "capital"])
def test_open_target_is_skipped_and_listed(
    tmp_path: Path, tag: str, step: str, reason: str
) -> None:
    text = _scenario("Given a step that works", step, tag=tag)

    status, test, console = _robot(tmp_path, text)

    assert status == 0, console
    assert test.status == "SKIP"
    assert test.message == f"Target not reached yet, stopped at: {step}\n{reason}"
    assert f"Open targets: 1\n  the scenario (at: {step})\n" in console


@pytest.mark.parametrize("tag", ["target", "Target"], ids=["lower", "capital"])
def test_reached_target_fails(tmp_path: Path, tag: str) -> None:
    status, test, console = _robot(tmp_path, _scenario("Given a step that works", tag=tag))

    assert (status, test.status, test.message) == (1, "FAIL", _REMOVE)
    assert "Open targets" not in console


@pytest.mark.parametrize(
    ("lines", "tag", "expected"),
    [
        (["a step that works"], "", (0, "PASS", "")),
        (["a step that fails"], "", (1, "FAIL", "the reason")),
        (["Skip    not here"], "target", (0, "SKIP", "not here")),
    ],
    ids=["pass", "failure", "own-skip"],
)
def test_other_scenario_stays_as_it_is(
    tmp_path: Path, lines: list[str], tag: str, expected: tuple[int, str, str]
) -> None:
    status, test, console = _robot(tmp_path, _scenario(*lines, tag=tag))

    assert (status, test.status, test.message) == expected
    assert "Open targets" not in console


@pytest.mark.parametrize(
    ("lines", "settings"),
    [
        (["[Setup]    a step that fails", "a step that works"], ""),
        (["[Teardown]    a step that fails", "a step that works"], ""),
        (["[Teardown]    a step that fails", "a step that fails"], ""),
        (["a step that works"], "Suite Setup    Fail    broken"),
        (["a step that fails"], "Suite Teardown    Fail    broken"),
    ],
    ids=["setup", "teardown", "step-and-teardown", "suite-setup", "suite-teardown"],
)
def test_broken_setup_or_teardown_fails_the_run(
    tmp_path: Path, lines: list[str], settings: str
) -> None:
    status, _, console = _robot(tmp_path, _scenario(*lines, settings=settings))

    assert status == 1, console
    assert "Open targets" not in console


def test_without_the_listener_an_open_target_fails(tmp_path: Path) -> None:
    status, test, _ = _robot(tmp_path, _scenario("a step that fails"), listener=False)

    assert (status, test.status) == (1, "FAIL")


def test_second_run_in_one_process_starts_empty(tmp_path: Path) -> None:
    suite = tmp_path / "suite.robot"
    suite.write_text(_scenario("a step that fails"), encoding="utf-8")
    program = (
        "import sys, robot\n"
        "for _ in range(2):\n"
        "    robot.run(sys.argv[1], listener=sys.argv[2], output=None, log=None, report=None)\n"
    )

    done = subprocess.run(
        [sys.executable, "-B", "-c", program, str(suite), str(_LISTENER)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    assert done.stdout.count("Open targets: 1\n") == 2, done.stdout
