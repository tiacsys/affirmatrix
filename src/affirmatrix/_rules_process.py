"""The evaluation of rules in a process of their own, with a limit of time.

A project can bring its own rules. Each program of their language ends, but it can take
longer than anybody can wait, and nothing can stop clingo from outside while it works. So
the rules of a project run in a child process, and this one can be stopped
(SEG-SREQ-551). The rules of affirmatrix do not need this, and they run in the process of
the command.

* **The same program.** The child gets the module path of its parent, and it refuses to work
  if it finds another affirmatrix there. It runs isolated (``-I``), so no variable of
  the environment changes what it loads. The present directory changes it only if it is on
  the module path of the parent, as with ``python -m``, and not with the installed command.
* **No file.** The rules and the facts go through the standard input, and the answer comes
  back through the standard output. Nothing lies on a disk where somebody can exchange it.
* **No child without a parent.** The parent stops the child when the time is over, and also
  when somebody interrupts the command. If the parent itself is stopped, the system closes
  the standard input of the child, and the child ends.
* **No answer is an error.** The child can die, for example because the system needs its
  memory. Then there is no verdict. An answer counts only if the child ended without an
  error, and if it holds each name that the parent asked for.

The module uses threads and no signals, because Windows cannot wait for a pipe with a limit
of time in another way.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path

from affirmatrix import _rules
from affirmatrix._rules import RulesError, Term, Value

#: The first program of the child. It imports nothing of affirmatrix before the module path
#: is the one of the parent.
_START = (
    "import json, sys; "
    "request = json.loads(sys.stdin.buffer.readline()); "
    "sys.path[:] = request['path']; "
    "from affirmatrix import _rules_process; "
    "_rules_process.answer(request)"
)
_NO_ANSWER = (
    "the process that evaluates the rules ended without an answer. A frequent cause is that the "
    "system has too little memory"
)
#: How long the parent waits before it looks again. An answer ends the wait at once. On
#: Windows, Ctrl-C has no effect during one wait.
_WAIT = 0.5


def derive(
    rules: str, facts: Iterable[Term], names: Collection[str], *, seconds: int
) -> Mapping[str, frozenset[tuple[Value, ...]]]:
    """As :func:`affirmatrix._rules.derive`, in a child process that gets ``seconds``.

    :implements: SEG-SREQ-551

    Raises :class:`~affirmatrix._rules.RulesError` also if the time or the memory is not
    sufficient, and if the child gives no answer.
    """
    if not sys.executable:
        raise RulesError("the rules cannot be evaluated: there is no Python to start")
    facts = list(facts)
    for fact in facts:
        for value in fact.arguments:
            if isinstance(value, str):
                _rules.checked_text(value)
    try:
        request = json.dumps(
            {
                "path": _module_path(),
                "module": __file__,
                "rules": rules,
                "facts": [_packed(fact) for fact in facts],
                "names": list(names),
            }
        ).encode("ascii")
        document = _asked(request + b"\n", seconds)
        if "error" in document:
            raise RulesError(document["error"])
        if set(document.get("answer", ())) != set(names):
            raise RulesError(_NO_ANSWER)
        return {
            name: frozenset(tuple(map(_unpacked, arguments)) for arguments in statements)
            for name, statements in document["answer"].items()
        }
    except MemoryError as error:
        raise RulesError(_rules.NO_MEMORY) from error


def _module_path() -> list[str]:
    """Where the parent looks for modules, with the place of this package as the last one.

    An entry of the parent can be relative, and an empty one is the present directory.
    """
    place = Path(__file__).resolve().parents[1]
    return [*(os.path.abspath(entry) for entry in sys.path), str(place)]


def _asked(request: bytes, seconds: int) -> dict:
    """What the child says to the request. The child has ended when this function returns."""
    received: list[bytes] = []
    failed: list[BaseException] = []
    end = time.monotonic() + seconds
    try:
        child = subprocess.Popen(
            [sys.executable, "-I", "-B", "-c", _START],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as error:
        raise RulesError(f"the process that evaluates the rules cannot start: {error}") from error

    def talk() -> None:
        try:
            # A child that has died does not read. Its missing answer says so below.
            with contextlib.suppress(OSError):
                child.stdin.write(request)
                child.stdin.flush()
            received.append(child.stdout.read())
        except BaseException as error:  # noqa: BLE001 - the parent raises it again
            failed.append(error)

    talking = threading.Thread(target=talk, daemon=True)
    try:
        talking.start()
        while talking.is_alive() and (left := end - time.monotonic()) > 0:
            talking.join(min(left, _WAIT))
        in_time = not talking.is_alive()
        if in_time:
            # The child has closed its output, so it is about to end, if it is not faulty.
            try:
                child.wait(max(end - time.monotonic(), _WAIT))
            except subprocess.TimeoutExpired:
                in_time = False
    finally:
        child.kill()
        child.wait()
        if talking.ident is not None:
            talking.join()
        child.stdout.close()
        with contextlib.suppress(OSError):
            child.stdin.close()
    if not in_time:
        raise RulesError(
            f"the evaluation of the rules did not end within {seconds} seconds, and it was stopped"
        )
    if failed:
        raise failed[0]
    if child.returncode != 0:
        raise RulesError(_NO_ANSWER)
    try:
        document = json.loads(received[0])
    except ValueError as error:
        raise RulesError(_NO_ANSWER) from error
    if not isinstance(document, dict):
        raise RulesError(_NO_ANSWER)
    return document


# ---- In the child ---------------------------------------------------------------


def answer(request: Mapping) -> None:
    """Evaluate the rules of the request, print the answer, and end this process.

    The process ends without the usual work of Python, because a thread still waits for the
    standard input.
    """
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # The parent decides what Ctrl-C does.
    threading.Thread(target=_end_with_the_parent, daemon=True).start()
    if Path(__file__).resolve() != Path(request["module"]).resolve():
        document = {
            "error": f"the rules cannot be evaluated: the process for them found {__file__} in "
            f"the place of {request['module']}"
        }
    else:
        document = _evaluated(request)
    sys.stdout.buffer.write(json.dumps(document).encode("ascii"))
    sys.stdout.buffer.flush()
    os._exit(0)


def _end_with_the_parent() -> None:
    """End this process when the parent closes the pipe, or when the parent has ended."""
    while os.read(0, 1):
        pass
    os._exit(1)


def _evaluated(request: Mapping) -> dict:
    try:
        facts = [_unpacked(fact) for fact in request["facts"]]
        found = _rules.derive(request["rules"], facts, request["names"])
    except RulesError as error:
        return {"error": str(error)}
    except MemoryError:
        return {"error": _rules.NO_MEMORY}
    return {
        "answer": {
            name: [list(map(_packed, arguments)) for arguments in statements]
            for name, statements in found.items()
        }
    }


# ---- What goes through the pipe --------------------------------------------------


def _packed(value: Value) -> object:
    """The value as JSON holds it: a name with arguments is a list."""
    if isinstance(value, Term):
        return [value.name, *map(_packed, value.arguments)]
    return value


def _unpacked(value: object) -> Value:
    if isinstance(value, list):
        return Term(value[0], tuple(map(_unpacked, value[1:])))
    return value


__all__ = ["answer", "derive"]
