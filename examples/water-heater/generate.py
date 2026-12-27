"""Generate the files of the water-heater example that are checked in.

For each state: the sphinx-needs export and the Doxygen XML (``generated/``),
and the run bundle of the C tests (``test-run/``). Both name the commit that they
were made from. The script works in a
temporary directory, then replaces those two directories::

    python generate.py          # write the files
    python generate.py --check  # compare only; exit 1 if a file differs

It needs git, Doxygen, a C compiler, and the Python that runs it needs
sphinx-needs. The environment variables ``DOXYGEN`` and ``CC`` can name the
programs.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

import workspace  # noqa: E402

DOXYGEN_VERSION = "1.16.1"
#: The names that a Twister report gives the run. A test case need gives its suite.
SCENARIO, SUITE, PLATFORM = "water_heater.unit", "heater", "host"


class ToolMissing(Exception):
    """A program or package that the generation needs is not there."""


def find_tools() -> dict[str, str]:
    """The programs to run, by role."""
    found = {
        "git": shutil.which("git"),
        "doxygen": shutil.which(os.environ.get("DOXYGEN", "doxygen")),
        "C compiler": shutil.which(os.environ.get("CC", "cc")),
    }
    missing = [role for role, path in found.items() if path is None]
    if importlib.util.find_spec("sphinx_needs") is None:
        missing.append(f"sphinx-needs in {sys.executable} (the docs group installs it)")
    if missing:
        raise ToolMissing(f"not found: {', '.join(missing)}")
    return found


def doxygen_version(doxygen: str) -> str:
    return _run([doxygen, "--version"]).split()[0]


def generate(out: Path, tools: dict[str, str]) -> None:
    """Write ``generated/`` and ``test-run/`` of every state below ``out``."""
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        for state in workspace.STATES:
            revision = workspace.commit(scratch / "workspace", state)
            project = scratch / "workspace" / workspace.PROJECT
            build = scratch / "build" / state
            build.mkdir(parents=True)
            _export_needs(project, build, out / state / "generated")
            _export_code(project, out / state / "generated", tools["doxygen"])
            _run_tests(project, build, out / state / "test-run", state, tools["C compiler"])
            for part in ("generated", "test-run"):
                _record_checkout(project, out / state / part, revision)


def _export_needs(project: Path, build: Path, target: Path) -> None:
    html = build / "needs"
    _run(
        [
            sys.executable,
            "-m",
            "sphinx",
            "-q",
            "-b",
            "needs",
            "-d",
            str(build / "doctrees"),
            "doc",
            str(html),
        ],
        cwd=project,
    )
    target.mkdir(parents=True)
    shutil.copyfile(html / "needs.json", target / "needs.json")


def _export_code(project: Path, target: Path, doxygen: str) -> None:
    """The Doxygen XML, only the files that describe a member: the others are not read."""
    settings = (project / "Doxyfile").read_text(encoding="utf-8")
    settings += f'OUTPUT_DIRECTORY = "{target}"\n'
    _run([doxygen, "-"], cwd=project, input=settings)
    for path in (target / "xml").iterdir():
        if path.suffix != ".xml" or "<memberdef " not in path.read_text(encoding="utf-8"):
            path.unlink()


def _run_tests(project: Path, build: Path, bundle: Path, state: str, compiler: str) -> None:
    """Build and run the C tests, and write the results as a Twister report."""
    program = build / "test_heater"
    sources = ["src/heater.c", "tests/test_heater.c"]
    _run([compiler, "-Iinclude", *sources, "-o", str(program)], cwd=project)
    results = [line.split() for line in _run([str(program)], cwd=project).splitlines()]
    cases = [
        {"identifier": f"{SCENARIO}.{SUITE}.{name}", "status": status} for name, status in results
    ]
    status = "passed" if all(case["status"] == "passed" for case in cases) else "failed"
    suite = {"name": SCENARIO, "platform": PLATFORM, "status": status, "testcases": cases}
    bundle.mkdir(parents=True)
    _write(bundle / "twister.json", json.dumps({"testsuites": [suite]}, indent=2) + "\n")
    _write(bundle / "run.name", f"{state}\n")
    _write(bundle / "command.txt", f"cc -Iinclude {' '.join(sources)} -o test_heater\n")


def _record_checkout(project: Path, target: Path, revision: str) -> None:
    """The revision of the project, and its status: empty when nothing in it changed."""
    _write(target / f"{workspace.PROJECT}.sha", f"{revision}\n")
    changes = workspace.git(project, "status", "--porcelain")
    _write(target / f"{workspace.PROJECT}.dirty", f"{changes}\n" if changes else "")


def differences(out: Path) -> list[str]:
    """The files that differ between ``out`` and the checked-in ones, with the reason."""
    found = []
    for state in workspace.STATES:
        for part in ("generated", "test-run"):
            new = _files(out / state / part)
            old = _files(workspace.EXAMPLE / state / part)
            for name in sorted(new.keys() | old.keys()):
                if _comparable(name, new.get(name)) != _comparable(name, old.get(name)):
                    reason = (
                        "not checked in" if name not in old
                        else "no longer generated" if name not in new
                        else "differs"
                    )  # fmt: skip
                    found.append(f"{state}/{part}/{name}: {reason}")
    return found


def replace(out: Path) -> None:
    for state in workspace.STATES:
        for part in ("generated", "test-run"):
            target = workspace.EXAMPLE / state / part
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(out / state / part, target, copy_function=shutil.copyfile)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the files of the example.")
    parser.add_argument("--check", action="store_true", help="compare only, write nothing")
    args = parser.parse_args(argv)
    try:
        tools = find_tools()
        version = doxygen_version(tools["doxygen"])
        if version != DOXYGEN_VERSION:
            print(
                f"Doxygen {version} is not the pinned {DOXYGEN_VERSION}: the XML can differ",
                file=sys.stderr,
            )
        with tempfile.TemporaryDirectory() as out:
            generate(Path(out), tools)
            if not args.check:
                replace(Path(out))
                print("generated files and test runs written")
                return 0
            found = differences(Path(out))
    except (ToolMissing, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or ""
        print(f"generate.py: {error}\n{detail}".rstrip(), file=sys.stderr)
        return 2
    for line in found:
        print(line)
    if not found:
        print("no difference")
    return 1 if found else 0


def _comparable(name: str, data: bytes | None) -> object:
    """The content to compare. An export names the sphinx-needs version that wrote it.

    That version is left out, so that another version with the same output is no difference.
    """
    if data is None or name != "needs.json":
        return data
    export = json.loads(data)
    for version in export["versions"].values():
        version["creator"].pop("version", None)
    return export


def _files(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def _write(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))


def _run(command: list[str], *, cwd: Path | None = None, input: str | None = None) -> str:
    """Run a program. Its warnings go on to standard error."""
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run(
        command, cwd=cwd, input=input, env=environment, capture_output=True, text=True, check=True
    )
    sys.stderr.write(done.stderr)
    return done.stdout


if __name__ == "__main__":
    sys.exit(main())
