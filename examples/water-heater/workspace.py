"""Set up a workspace of the water-heater example in one of its three states.

A workspace is a directory with the project as a git repository, the generated
files, the test runs and the folder of the case, which holds the configuration::

    python3 workspace.py <directory> <state>

The project gets one commit for each state, with a fixed name and date. So the
commit of a state has the same revision on every machine, and it is the
revision that the test run of that state names. A workspace moves forward
through the states and never back. The script needs git only.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parent
STATES = ("1-start", "2-limit-lowered", "3-code-follows")
PROJECT = "water-heater"
CASE = "case"
CONFIG = ("affirmatrix.yaml", "affirmatrix.local.yaml")

_AUTHOR = {"NAME": "Water Heater Example", "EMAIL": "example@example.com"}
#: Settings of the user that can change what a commit holds, or run a program.
_SETTINGS = (
    f"core.hooksPath={os.devnull}",
    f"core.attributesFile={os.devnull}",
    f"core.excludesFile={os.devnull}",
    "core.autocrlf=false",
    "commit.gpgSign=false",
)


def git(repository: Path, *arguments: str, day: int = 1) -> str:
    """Run git in ``repository``, cut off from the configuration of the user."""
    environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    for role in ("AUTHOR", "COMMITTER"):
        for field, value in _AUTHOR.items():
            environment[f"GIT_{role}_{field}"] = value
        environment[f"GIT_{role}_DATE"] = f"2026-01-{day:02}T00:00:00Z"
    command = ["git", "-C", str(repository)]
    for setting in _SETTINGS:
        command += ["-c", setting]
    done = subprocess.run(
        [*command, *arguments], env=environment, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def states_in(workspace: Path) -> int:
    """How many states the project of the workspace holds.

    A directory that holds anything else is refused, because the next commit
    replaces all files of the project.
    """
    project = workspace / PROJECT
    if not project.exists() or not any(project.iterdir()):
        return 0
    if (project / ".git").is_dir():
        subjects = git(project, "log", "--reverse", "--format=%s").splitlines()
        if subjects == list(STATES[: len(subjects)]):
            return len(subjects)
    raise ValueError(f"{project} is not a project that this script made")


def commit(workspace: Path, state: str) -> str:
    """Make the project of ``state`` the next commit. Return its revision."""
    project = workspace / PROJECT
    if not (project / ".git").is_dir():
        project.mkdir(parents=True, exist_ok=True)
        options = ["--quiet", "--initial-branch=main", "--template=", "--object-format=sha1"]
        git(project, "init", *options)
    for entry in project.iterdir():
        if entry.name != ".git":
            shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
    source = EXAMPLE / state / "project"
    shutil.copytree(source, project, dirs_exist_ok=True, copy_function=shutil.copyfile)
    day = STATES.index(state) + 1
    git(project, "add", "--all")
    git(project, "commit", "--quiet", "--message", state, day=day)
    return git(project, "rev-parse", "HEAD")


def place_evidence(workspace: Path, state: str) -> None:
    """Put the generated files of ``state`` and its test run into the workspace."""
    for source, target in (
        ("generated", workspace / "generated"),
        ("test-run", workspace / "runs" / state),
    ):
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(EXAMPLE / state / source, target, copy_function=shutil.copyfile)


def set_up(workspace: Path, state: str) -> str:
    """Bring the workspace to ``state``, through every state before it.

    Return the revision of the project. Each configuration file is written only
    when the case holds none, and nothing else in the case is touched.
    """
    wanted = STATES.index(state) + 1
    held = states_in(workspace)
    if held > wanted:
        raise ValueError(f"the workspace is past {state}; use a new directory")
    (workspace / CASE).mkdir(parents=True, exist_ok=True)
    for name in CONFIG:
        if not (workspace / CASE / name).exists():
            shutil.copyfile(EXAMPLE / name, workspace / CASE / name)
    for earlier in STATES[held:wanted]:
        commit(workspace, earlier)
        place_evidence(workspace, earlier)
    return git(workspace / PROJECT, "rev-parse", "HEAD")


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in STATES:
        print(f"usage: workspace.py <directory> {'|'.join(STATES)}", file=sys.stderr)
        return 2
    if shutil.which("git") is None:
        print("workspace.py: git is not installed", file=sys.stderr)
        return 2
    try:
        revision = set_up(Path(argv[0]), argv[1])
    except (ValueError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or ""
        print(f"workspace.py: {error}\n{detail}".rstrip(), file=sys.stderr)
        return 2
    print(f"{argv[0]} is in state {argv[1]}; the project is at {revision}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
