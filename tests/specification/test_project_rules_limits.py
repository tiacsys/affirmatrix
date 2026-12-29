"""Verification suite for the limits of time and memory of the rules of a project.

Each function below realizes one test specification (``SEG-TS-nnn``) and demonstrates the
software requirements named in its ``:verifies:`` markers.

The rules here are in the language, and each of these programs ends. But some of them need
more time or memory than anybody has. So a separate process runs each command, with a limit
of memory and of time. If affirmatrix does not stop such rules, the test fails and stops the
process.

One name is fixed here, because a test needs it: ``affirmatrix.satisfaction.TIME_LIMIT``, the
seconds that the evaluation of rules can take. It is read when an evaluation starts. No
option and no environment variable sets it, because that is a way around the limit.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from affirmatrix import satisfaction

from . import project_rules_support as support
from .evidence_support import EVALUATION_DATE, REVISION, TIMESTAMP, Session, scope_args
from .project_rules_support import LENIENT, RULES_FILE, VERDICT, Answer
from .proof_verify_support import bundle_args, copy_package

#: The seconds after which a test stops a command that does not end.
PATIENCE = 60
MEMORY = 768 * 1024 * 1024

COMMAND = f"""
import resource, signal, sys
# A shell can start a test run with this signal ignored, and a child keeps that.
signal.signal(signal.SIGINT, signal.default_int_handler)
resource.setrlimit(resource.RLIMIT_AS, ({MEMORY},) * 2)
from affirmatrix import cli, satisfaction
from affirmatrix.cli import _builds
# The builds of the fixture hold no record of their commit, as in tests/conftest.py.
_builds.settle = lambda config, accepted: (config, ())
seconds = int(sys.argv[1])
if seconds:
    assert hasattr(satisfaction, "TIME_LIMIT"), "the evaluation of rules has no limit of time"
    satisfaction.TIME_LIMIT = seconds
sys.exit(cli.main(sys.argv[2:]))
"""

NUMBERS = "".join(f"number({one}).  " for one in range(1, 41))
RISING = [f"X{one}" for one in range(41)]
#: 41 numbers, each one larger than the one before, out of 40 numbers. There are none, and
#: the rules engine tries almost all of the 2 ** 40 ways to begin.
SLOW = (
    LENIENT
    + NUMBERS
    + '\nblocks(scope, "never") :- '
    + ", ".join(f"number({one})" for one in RISING)
    + ", "
    + ", ".join(f"{low} < {high}" for low, high in zip(RISING, RISING[1:], strict=False))
    + ".\n"
)
#: All rows of six values out of 40: about 4 000 000 000 statements.
LARGE = (
    LENIENT
    + NUMBERS
    + "\nrow(A, B, C, D, E, F) :- "
    + ", ".join(f"number({one})" for one in "ABCDEF")
    + '.\nblocks(scope, "never") :- row(0, _, _, _, _, _).\n'
)


def _start(*argv: str, limit: int = 0) -> subprocess.Popen:
    """Start one command in a process group of its own, with less memory and time."""
    return subprocess.Popen(
        [sys.executable, "-c", COMMAND, str(limit), *argv],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )


def _members(group: int) -> int:
    """The number of processes in a process group that still run."""
    listed = subprocess.run(
        ["ps", "-A", "-o", "pgid=", "-o", "stat="], capture_output=True, text=True, check=True
    )
    rows = [row.split() for row in listed.stdout.splitlines()]
    return sum(int(row[0]) == group and not row[1].startswith("Z") for row in rows)


def _stop(started: subprocess.Popen) -> None:
    """Stop all that a command of this module started, if something is left."""
    try:
        os.killpg(started.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    started.communicate()


def _run(*argv: str, limit: int = 0) -> Answer:
    """The answer of one command. Fails if it takes too long or leaves a process behind."""
    started = _start(*argv, limit=limit)
    try:
        out, err = started.communicate(timeout=PATIENCE)
        assert _members(started.pid) == 0, "a process still evaluates the rules"
    except subprocess.TimeoutExpired:
        raise AssertionError(f"no answer after {PATIENCE} seconds") from None
    finally:
        _stop(started)
    assert "Traceback" not in err, err[-600:]
    return Answer(started.returncode, out, err)


def _check(opened: Session) -> list[str]:
    moment = ("--timestamp", TIMESTAMP, "--evaluation-date", EVALUATION_DATE)
    asked = ("proof", "check", *opened.evidence_args(), *scope_args(), "--revision", REVISION)
    return [*asked, *moment]


def test_the_evaluation_of_rules_ends_after_120_seconds() -> None:
    """The limit of time for the rules of a project is 120 seconds.

    The satisfaction evaluator has one value for this limit. Its value is 120. The other
    tests of this module set a lower one, so that they do not wait so long.

    :verifies: SEG-SREQ-551
    :test-id: SEG-TS-758
    """
    assert getattr(satisfaction, "TIME_LIMIT", None) == 120


def test_proof_check_stops_rules_that_take_too_long(tmp_path: Path, capsys) -> None:
    """Proof check stops rules that do not end in time, and refuses them.

    One rule of a case asks for 41 rising numbers out of 40. The language holds this rule,
    and its evaluation takes longer than anybody waits. The limit is set to 2 seconds.
    :cmd:`proof check` ends with status 2. The message says that the time was not sufficient,
    and does not name the memory. No process of the command still runs afterwards.

    :verifies: SEG-SREQ-551
    :test-id: SEG-TS-759
    """
    opened = support.judged_case(tmp_path, capsys)
    support.bring_rules(opened.case, SLOW)

    answer = _run(*_check(opened), limit=2)

    assert answer.status == 2, answer.text
    assert "2 seconds" in answer.text
    assert "memory" not in answer.text
    assert "blocked:" not in answer.text


def test_an_interrupted_evaluation_leaves_no_process(tmp_path: Path, capsys) -> None:
    """A person who interrupts proof check stops the evaluation of the rules too.

    :cmd:`proof check` evaluates rules that take very long, and the limit is 40 seconds. Only
    the process of the command gets the signal of Ctrl-C. The command ends long before the
    limit, not with status 0, and no process of it still runs.

    :verifies: SEG-SREQ-551
    :test-id: SEG-TS-760
    """
    assert hasattr(satisfaction, "TIME_LIMIT"), "the evaluation of rules has no limit of time"
    opened = support.judged_case(tmp_path, capsys)
    support.bring_rules(opened.case, SLOW)

    started = _start(*_check(opened), limit=40)
    try:
        time.sleep(5)
        assert started.poll() is None, "the command ended before the signal"
        os.kill(started.pid, signal.SIGINT)
        started.communicate(timeout=15)
        assert started.returncode != 0
        assert _members(started.pid) == 0, "a process still evaluates the rules"
    except subprocess.TimeoutExpired:
        raise AssertionError("the command did not end after the signal") from None
    finally:
        _stop(started)


def test_proof_verify_stops_the_slow_rules_of_a_package(tmp_path: Path, capsys) -> None:
    """Proof verify does not judge the evidence of a package whose rules take too long.

    A person receives a package. Somebody has put a rule into its file ``verdict.lp`` whose
    evaluation takes longer than anybody waits. The limit is set to 2 seconds.
    :cmd:`proof verify` gives a report and does not end with status 0. The check of the
    rebuilt evidence is not judged, and its detail says that the time was not sufficient. The
    checks that need no rules are made as before. No process of the command still runs.

    :verifies: SEG-SREQ-551
    :verifies: SEG-SREQ-525
    :test-id: SEG-TS-761
    """
    opened = support.judged_case(tmp_path, capsys)
    package = copy_package(support.generate(capsys, opened), tmp_path, "received")
    (package / VERDICT).write_text(SLOW, encoding="utf-8")
    bundles = bundle_args(opened, *opened.bundles)

    answer = _run(*("proof", "verify", "--json", *opened.args(), str(package), *bundles), limit=2)

    assert answer.status in (1, 2), answer.text
    found = support.checks(answer)
    assert found["rebuilt-evidence"]["status"] == "not judged"
    assert "2 seconds" in found["rebuilt-evidence"]["detail"]
    assert found["root"]["status"] == found["bundle-digests"]["status"] == "passed"


def test_rules_that_need_too_much_memory_are_refused(tmp_path: Path, capsys) -> None:
    """Proof check refuses rules that need more memory than there is.

    One rule of a case makes all rows of six numbers out of 40. The command runs with 768 MiB
    of memory. :cmd:`proof check` ends with status 2. The message says that the memory was not
    sufficient, and it does not name the time. No process of the command still runs.

    :verifies: SEG-SREQ-551
    :test-id: SEG-TS-762
    """
    opened = support.judged_case(tmp_path, capsys)
    support.bring_rules(opened.case, LARGE)

    answer = _run(*_check(opened))

    assert answer.status == 2, answer.text
    assert "memory" in answer.text
    assert "seconds" not in answer.text


# ── The check of the rules itself ────────────────────────────────────────────

LINKS = 5000


def _chain(first: str, step: str) -> list[str]:
    """Rules in which each name needs the one before it."""
    steps = [step.format(name=one, before=one - 1) for one in range(1, LINKS)]
    return [first, *steps, f'blocks(scope, "never") :- step{LINKS - 1}("no such item").']


@pytest.mark.parametrize("upwards", [True, False], ids=["upwards", "downwards"])
@pytest.mark.parametrize(
    "step",
    [
        pytest.param("step{name}(X) :- step{before}(X).", id="plain"),
        pytest.param(
            "step{name}(X) :- node(X, _), not step{before}(X).",
            id="negated",
        ),
    ],
)
def test_a_long_chain_of_rules_gets_an_answer(
    tmp_path: Path, capsys, step: str, upwards: bool
) -> None:
    """Proof check gives an answer or a refusal for a chain of 5000 rules, and no traceback.

    Each of 5000 names in the rules of a case needs the name before it, or needs ``not`` of
    it. The names stand in the file from the first to the last, or the other way round. The
    command runs with 768 MiB of memory. :cmd:`proof check` gives the verdict with status 0,
    or it refuses the rules with status 2 and names the file. If the first name also needs
    ``not`` of the last one, the command always refuses the rules. It never prints a traceback.

    :verifies: SEG-SREQ-515
    :verifies: SEG-SREQ-552
    :test-id: SEG-TS-763
    """
    opened = support.judged_case(tmp_path, capsys)
    good = _chain('step0(X) :- node(X, "Waiver").', step)
    circle = _chain(f'step0(X) :- node(X, "Waiver"), not step{LINKS - 1}(X).', step)
    for rules, allowed in ((good, (0, 2)), (circle, (2,))):
        ordered = rules if upwards else rules[::-1]
        support.bring_rules(opened.case, LENIENT + "\n".join(ordered) + "\n")

        answer = _run(*_check(opened))

        assert answer.status in allowed, answer.text[-600:]
        assert answer.status == 0 or RULES_FILE in answer.text
