"""Developer tests of the child process that evaluates the rules of a project."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from affirmatrix import _rules, _rules_process, satisfaction
from affirmatrix._rules import RulesError, Term
from specification.rules_support import build

FACTS = [Term("node", ('A "quoted" \\ ü \n line', "Requirement")), Term("expiry", ("W", 20261228))]
RULES = 'p(X, Y) :- node(X, Y). p(X, Y) :- expiry(X, Y). q(link(X, "a", Y), scope) :- p(X, Y).'
NUMBERS = "".join(f"n({one})." for one in range(1, 41))
RISING = [f"X{one}" for one in range(41)]
SLOW = (
    f"{NUMBERS} p :- {', '.join(f'n({one})' for one in RISING)}, "
    f"{', '.join(f'{low} < {high}' for low, high in zip(RISING, RISING[1:], strict=False))}."
)


def _dies_with(monkeypatch: pytest.MonkeyPatch, program: str) -> RulesError:
    monkeypatch.setattr(_rules_process, "_START", program)
    with pytest.raises(RulesError) as error:
        _rules_process.derive(RULES, FACTS, ("p",), seconds=20)
    return error.value


def test_the_answer_is_the_same_as_in_this_process() -> None:
    here = _rules.derive(RULES, FACTS, ("p", "q", "none"))
    assert _rules_process.derive(RULES, FACTS, ("p", "q", "none"), seconds=20) == here
    assert len(here["q"]) == 2


@pytest.mark.parametrize("identifier", ["a\0b", "\ud800"])
def test_an_error_of_the_child_is_the_error_of_the_parent(identifier: str) -> None:
    facts = [Term("node", (identifier,))]
    with pytest.raises(RulesError) as here:
        _rules.derive("p :- node(_).", facts, ("p",))
    with pytest.raises(RulesError) as there:
        _rules_process.derive("p :- node(_).", facts, ("p",), seconds=20)
    assert str(there.value) == str(here.value)


@pytest.mark.parametrize(
    "program",
    [
        "import os; os._exit(0)",
        "import os; os._exit(3)",
        "import os; os.abort()",
        "import sys; sys.stdin.buffer.readline()",
        'import sys; sys.stdin.buffer.readline(); print(\'{"answer": {"p": [\')',
        "raise SystemError",
        'print(\'{"answer": {"p": []}}\', flush=True); import os; os._exit(3)',
        'print(\'{"answer": {"q": []}}\')',
        "print('{\"answer\": {}}')",
        "print('{}')",
        "print('[]')",
    ],
    ids=[
        *("at once", "with a status", "by a signal", "after reading", "in the answer"),
        *("traceback", "status after the answer", "another name", "no name", "nothing", "a list"),
    ],
)
def test_a_child_that_dies_without_an_answer_gives_no_verdict(
    monkeypatch: pytest.MonkeyPatch, capfd, program: str
) -> None:
    error = _dies_with(monkeypatch, program)
    assert "ended without an answer" in str(error)
    assert capfd.readouterr() == ("", "")


def test_a_child_that_answers_and_does_not_end_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    program = (
        'import os, time; os.write(1, b\'{"answer": {"p": []}}\'); os.close(1); time.sleep(60)'
    )
    monkeypatch.setattr(_rules_process, "_START", program)
    with pytest.raises(RulesError, match="within 1 seconds"):
        _rules_process.derive(RULES, FACTS, ("p",), seconds=1)


def test_an_identifier_that_clingo_cannot_read_starts_no_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_rules_process, "_asked", lambda *_: pytest.fail("a child was asked"))
    with pytest.raises(RulesError, match="NUL character"):
        _rules_process.derive(RULES, [Term("node", ("a\0b", "Requirement"))], ("p",), seconds=1)


def test_the_verdict_of_a_child_that_dies_is_an_error_too(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_rules_process, "_START", "import os; os._exit(0)")
    with pytest.raises(RulesError, match="without an answer"):
        satisfaction.evaluate(build([]), 'satisfied("A"). blocks(scope, "x").')


def test_a_large_request_to_a_child_that_does_not_read_ends_in_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_rules_process, "_START", "import time; time.sleep(60)")
    facts = [Term("node", ("x" * 5_000_000,))]
    start = time.monotonic()
    with pytest.raises(RulesError, match="within 1 seconds"):
        _rules_process.derive(RULES, facts, ("p",), seconds=1)
    assert time.monotonic() - start < 10


def test_the_child_refuses_another_affirmatrix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(_rules_process, "__file__", str(tmp_path / "_rules_process.py"))
    with pytest.raises(RulesError, match="in the place of"):
        _rules_process.derive(RULES, FACTS, ("p",), seconds=20)


def test_the_present_directory_and_the_environment_do_not_change_the_child(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("affirmatrix", "clingo", "json", "sitecustomize"):
        (tmp_path / f"{name}.py").write_text("raise SystemExit(9)\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    monkeypatch.setenv("PYTHONSTARTUP", str(tmp_path / "json.py"))
    assert _rules_process.derive(RULES, FACTS, ("p",), seconds=20)["p"]


def test_the_rules_of_affirmatrix_start_no_process(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("a process for the starter rules")

    monkeypatch.setattr(_rules_process, "derive", refuse)
    satisfaction.evaluate(build([]), rules=satisfaction.starter_rules())
    content = satisfaction.starter_rules().content
    claimed = satisfaction.Rules(content, "the rules", satisfaction.RulesSource.CASE)
    satisfaction.evaluate(build([]), claimed)
    other = satisfaction.Rules(content + b"%", "x", satisfaction.RulesSource.AFFIRMATRIX)
    with pytest.raises(AssertionError):
        satisfaction.evaluate(build([]), other)


PARENT = f"""
import signal
signal.signal(signal.SIGINT, signal.default_int_handler)  # A shell can have it ignored.
from affirmatrix import _rules_process
_rules_process.derive({SLOW!r}, [], ("p",), seconds=60)
"""


@pytest.mark.skipif(not Path("/proc/self/stat").exists(), reason="looks for processes in /proc")
@pytest.mark.parametrize("sign", [signal.SIGKILL, signal.SIGTERM, signal.SIGINT])
def test_the_child_ends_with_its_parent(sign: signal.Signals) -> None:
    """No signal reaches the child itself, and the parent cannot do anything after SIGKILL."""
    parent = subprocess.Popen(
        [sys.executable, "-c", PARENT], start_new_session=True, stderr=subprocess.DEVNULL
    )
    try:
        assert _wait_for(lambda: len(_group(parent.pid)) == 2), "no child was started"
        time.sleep(0.5)
        os.kill(parent.pid, sign)
        assert parent.wait(timeout=10) != 0
        assert _wait_for(lambda: not _group(parent.pid)), "the child still runs"
    finally:
        for process in _group(parent.pid):
            os.kill(process, signal.SIGKILL)
        parent.wait()


def _group(group: int) -> list[int]:
    """The processes of a group that still run."""
    found = []
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            state, _, its_group = stat.read_text().rpartition(")")[2].split()[:3]
        except OSError:
            continue
        if int(its_group) == group and state != "Z":
            found.append(int(stat.parent.name))
    return found


def _wait_for(condition) -> bool:
    end = time.monotonic() + 10
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False
