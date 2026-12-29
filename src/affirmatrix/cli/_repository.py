"""The read-only repository operations the command-line adapter may perform.

ADR-0010 narrows "the tool never runs git" to the library and the affirmation
store: the command-line adapter may read repository state, and this is the
one module where that happens. ADR-0010 admits three reads. ADR-0015, ADR-0017,
ADR-0018, ADR-0019, ADR-0020 and ADR-0021 add one each, so there are nine:

* **Revision discovery** — the working tree's current revision
  (:func:`discover_revision`, ``git rev-parse HEAD``).
* **Cleanliness of the anchored paths** — whether the paths an endpoint's
  anchors name match their committed content (:func:`check_clean`,
  ``git status --porcelain=v1 -z`` over exactly those paths, not the whole
  tree). A path that was never committed is not clean either, but ``git
  status`` is silent about a path it has never seen. :func:`committed_paths`
  (``git ls-tree``) names the paths a revision holds, so the verbs that
  record an extraction revision can tell the two cases apart.
* **Before-content recovery** — the bytes a path held at a given revision,
  for display only (:func:`read_before_content`, ``git show <rev>:<path>``).
* **The source files of a documentation build** — the same function, at the commit of a
  build that a person accepted.
* **The present content** — the bytes of a file in the working tree of a
  content repository, for display only (:func:`read_working_file`). It reads
  the file and runs no git. It never reads outside the repository.
* **A committed file of the case** — the bytes that a revision holds at one path
  (:func:`read_committed_file`, ``git cat-file``). The proof verbs compare them with the
  rules that judge the case.
* **The history of the case** — the commits that added the acts
  (:func:`find_recording_commits`), and the facts of those commits
  (:func:`read_commits`). To chain acts again, the adapter also asks which acts the last
  commit added (:func:`files_added_by_last_commit`), and whether that commit is
  published (:func:`published_as`). It needs three helpers:
  :func:`check_own_repository` (the case is the top level of a repository),
  :func:`has_commits` (the history is not empty) and :func:`is_shallow`.
* **The whole history of an earlier case** — every commit with its files, for the upgrade
  (:func:`read_history`).
* **Look-up of an abbreviated hash** — the commits whose hashes start with
  the digits an operator gives (:func:`commits_starting_with`,
  ``git rev-parse --disambiguate`` and ``git cat-file -t``).

The adapter never writes: no add, no commit, no branch, no checkout, no
stash, no edit to any tracked file. Every git call runs with optional locks
off (``--no-optional-locks``). Without it, ``git status`` refreshes the stat
data in the index of the repository, and that is a write. With it, git
compares the content of a file whose stat data is out of date, and gives the
same answer more slowly.

Every git call also ignores replacement objects (``--no-replace-objects``). With ``git
replace``, a repository can show other content in the place of a commit or a file. Nobody
has committed this content under the identifier that the adapter reads.

Every git call also runs without the seven variables that name a repository
or a part of one: ``GIT_DIR``, ``GIT_WORK_TREE``, ``GIT_INDEX_FILE``,
``GIT_OBJECT_DIRECTORY``, ``GIT_ALTERNATE_OBJECT_DIRECTORIES``,
``GIT_COMMON_DIR`` and ``GIT_NAMESPACE``. With one of them set, git would
answer from another repository than the one at the path (SEG-SREQ-332). The
rest of the environment stays: ``PATH``, ``GIT_CEILING_DIRECTORIES`` and the
``GIT_CONFIG_*`` settings are the operator's.

A read over many paths is made in parts. One call of git takes at most a
number of bytes of path arguments, and at most :data:`PATHS_PER_CALL` paths.
The byte bound decides on a real machine. The count is a large safety cap that
a test can lower. The byte bound comes from the machine: half
of ``SC_ARG_MAX`` minus the size of the environment that git gets, with each
argument counted as its bytes, one end byte and one pointer. It never falls
below :data:`PATH_BYTES_FLOOR` (64 KiB), which is half of the 128 KiB that Linux
promises, and that value is used when the system gives no limit. A system
refuses a call whose arguments are too long, and a count alone does not keep a
call short, because long paths make a long call. The answers of the parts are joined, and
they equal the answer of one call. A part that fails fails the whole read, so
the repository counts as one that cannot be read; the answer of the parts that
did succeed is never used alone. Every git failure — the binary absent,
the path not a repository, a bad revision — becomes one
:class:`RepositoryError`, so a handler never has to see a
``subprocess.CalledProcessError`` or import ``subprocess`` itself; this is
the only module in the package that does.

Cleanliness is checked with ``git status --porcelain=v1``, not
``git diff --quiet HEAD``: the latter has nothing to diff an untracked file
against and would call it clean, while an anchor pointing at content that was
never committed is exactly the case a discovered revision must not be
recorded against (SEG-SREQ-108). The ``-z`` form is used and its output split
on NUL rather than parsed line by line, because the line form quotes a path
containing a space or other unusual byte — exactly the kind of anchored path
this check must not misread.

A discovered revision is validated by :class:`Revision` on construction — the
one check that a value this module read out of git actually looks like a
revision. A full commit hash that the operator gives is recorded as given, and
no repository is asked about it (SEG-SREQ-109). An abbreviated one is looked up
here, and every other value is refused before this module reads anything
(SEG-SREQ-377, SEG-SREQ-379).
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

#: The least number of digits of an abbreviated hash. Git takes no fewer.
SHORTEST_ABBREVIATION = 4

_REVISION_PATTERN = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")
_ABBREVIATION_PATTERN = re.compile(rf"[0-9a-f]{{{SHORTEST_ABBREVIATION},63}}")

#: The most path arguments in one call of git. This is a safety cap and a seam
#: for tests: the byte bound (:func:`_byte_bound`) decides on a real machine,
#: and a test lowers this value to force parts. Read when a read starts.
PATHS_PER_CALL = 100000

#: The least number of bytes of path arguments in one call of git. Linux
#: promises at least 128 KiB for the arguments and the environment of a
#: program together. Half of that leaves room for the environment and for the
#: fixed arguments. The real bound is larger on most machines
#: (see :func:`_byte_bound`).
PATH_BYTES_FLOOR = 64 * 1024

#: The bytes that the system counts for a pointer to one argument.
_POINTER_BYTES = 8

#: The names that point git at a repository, or at a part of one. They are
#: removed from the environment of every call (SEG-SREQ-333).
_REPOSITORY_VARIABLES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
)


class RepositoryError(Exception):
    """One of the repository reads could not be carried out.

    Raised for every way a read can fail — ``git`` absent from ``PATH``, the
    given path not a repository, a revision or a path git does not know —
    so a caller catches one type rather than a menagerie of
    ``subprocess`` and ``OSError`` variants.
    """


@dataclass(frozen=True, slots=True)
class Revision:
    """A source revision discovered from a repository's working tree.

    Validated on construction against the same shape the case's own schema
    pins for a recorded revision (a git SHA-1 or SHA-256 hex string):
    every revision this module gives out is one, so this is the one place
    a value read out of git is checked to actually look like a revision
    before it travels any further. The commits that an abbreviated hash
    identifies pass through here too. A full hash that the operator gives does
    not: it is recorded as given.
    """

    value: str

    def __post_init__(self) -> None:
        if not _REVISION_PATTERN.fullmatch(self.value):
            raise RepositoryError(
                f"{self.value!r} is not a revision this adapter can discover: expected 40 or "
                "64 lowercase hex characters"
            )

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class Cleanliness:
    """Whether every path an endpoint's anchors name matches its committed content.

    ``dirty_paths`` names exactly the paths ``git status`` reported as
    differing or untracked, sorted — named, not merely counted, because a
    refusal built from this must name them (SEG-SREQ-108).
    """

    clean: bool
    dirty_paths: tuple[str, ...]


def _run(
    repo_path: Path, *args: str, accept: Collection[int] = (0,), stdin: bytes | None = None
) -> bytes:
    """Run one read-only git subcommand under ``repo_path`` and return its raw stdout.

    :implements: SEG-SREQ-115
    :implements: SEG-SREQ-116

    Optional locks are off for every call, so no read refreshes the index. Replacement
    objects are off too, so each identifier stands for the content that it was made from.
    The environment of the call is the one of the process without the seven
    names in ``_REPOSITORY_VARIABLES``, so git finds the repository from
    ``repo_path`` alone. This function and :func:`_read_blobs` are the only
    places where ``subprocess`` runs in this package. ``stdin`` is the input of
    the call, for a list that is too long for the arguments. A git failure of
    any kind becomes one :class:`RepositoryError`; nothing above this function
    ever sees a ``subprocess`` exception. A missing working directory and a
    missing ``git`` program both raise ``FileNotFoundError``; the reason tells
    them apart, so a path that does not exist is never reported as an absent
    git. An exit status in ``accept`` is an
    answer and not a failure: ``git rev-parse --verify --quiet`` uses status 1
    to say that a name does not resolve.
    """
    try:
        completed = subprocess.run(
            ["git", "--no-optional-locks", "--no-replace-objects", *args],
            cwd=repo_path,
            input=stdin,
            check=False,
            capture_output=True,
            env=_git_environment(),
        )
    except OSError as error:
        raise _not_run(repo_path, error) from error
    if completed.returncode not in accept:
        stderr = completed.stderr.decode("utf-8", errors="replace").strip()
        raise RepositoryError(f"git {' '.join(args)} failed in {repo_path}: {stderr}")
    return completed.stdout


def _not_run(repo_path: Path, error: OSError) -> RepositoryError:
    """The :class:`RepositoryError` for a call of git that the system could not carry out."""
    if not isinstance(error, FileNotFoundError):
        return RepositoryError(f"git could not run in {repo_path}: {error}")
    if not repo_path.exists():
        return RepositoryError(f"the path {repo_path} does not exist")
    return RepositoryError("git is not on PATH; the adapter's repository reads need it")


def _git_environment() -> dict[str, str]:
    """The environment of the process, without the names that point git at a repository."""
    return {name: value for name, value in os.environ.items() if name not in _REPOSITORY_VARIABLES}


def _argument_cost(text: str) -> int:
    """The bytes that one argument or one environment entry takes in a call."""
    return len(os.fsencode(text)) + 1 + _POINTER_BYTES


def _byte_bound() -> int:
    """The most bytes of path arguments for one call of git, on this machine.

    Half of what the system leaves for arguments after the environment that git
    gets: ``(SC_ARG_MAX - environment) // 2``, never below
    :data:`PATH_BYTES_FLOOR`. The floor is used when the system gives no limit
    (an error or -1). Computed at each call, because the environment can change.
    """
    try:
        limit = os.sysconf("SC_ARG_MAX")
    except (ValueError, OSError):
        return PATH_BYTES_FLOOR
    if limit <= PATH_BYTES_FLOOR:
        return PATH_BYTES_FLOOR
    environment = sum(
        _argument_cost(f"{name}={value}") for name, value in _git_environment().items()
    )
    return max(PATH_BYTES_FLOOR, (limit - environment) // 2)


def _parts(names: Sequence[str]) -> Iterator[Sequence[str]]:
    """Split ``names`` into runs, in order, that one call of git can take.

    A run holds at most :data:`PATHS_PER_CALL` names and at most
    the bytes that :func:`_byte_bound` gives. Every name is in exactly one run.
    The limits are read here, at call time. A name that alone exceeds the byte
    limit makes a run of its own.
    """
    bound = _byte_bound()
    start = 0
    size = 0
    for index, name in enumerate(names):
        cost = _argument_cost(name)
        if index > start and (index - start >= PATHS_PER_CALL or size + cost > bound):
            yield names[start:index]
            start, size = index, 0
        size += cost
    if start < len(names):
        yield names[start:]


def discover_revision(repo_path: Path) -> Revision:
    """The working tree's current revision (ADR-0010, point 1).

    ``git rev-parse HEAD``, each endpoint resolved against its own
    repository so a review event's two revision fields are filled without a
    caller supplying either by hand.
    """
    return Revision(_run(repo_path, "rev-parse", "HEAD").decode("ascii").strip())


def is_full_hash(text: str) -> bool:
    """Whether ``text`` has the form of a full commit hash: 40 or 64 lowercase digits."""
    return _REVISION_PATTERN.fullmatch(text) is not None


def is_abbreviated_hash(text: str) -> bool:
    """Whether ``text`` can be the first digits of a commit hash, and is not a full one."""
    return _ABBREVIATION_PATTERN.fullmatch(text) is not None and not is_full_hash(text)


def commits_starting_with(repo_path: Path, digits: str) -> tuple[Revision, ...]:
    """Every commit of the repository whose hash starts with ``digits`` (ADR-0017).

    :implements: SEG-SREQ-377

    ``git rev-parse --disambiguate`` lists the objects of every type, and
    ``git cat-file -t`` tells the commits from the others. The list looks at
    hashes only, so a branch whose name is the same digits is never taken for
    a commit. Git ignores the digits after a full hash, so each answer is
    compared with ``digits`` again.

    Git gives an empty list for a repository whose objects are missing. So an
    answer without a commit counts only when the commit at ``HEAD`` can be read.
    """
    listed = _run(repo_path, "rev-parse", f"--disambiguate={digits}").decode("ascii").split()
    commits = tuple(
        Revision(name)
        for name in sorted(listed)
        if name.startswith(digits) and _object_type(repo_path, name) == "commit"
    )
    if not commits:
        head = _run(repo_path, "rev-parse", "--verify", "--quiet", "HEAD", accept=(0, 1))
        if head.strip():
            _object_type(repo_path, head.decode("ascii").strip())
    return commits


def _object_type(repo_path: Path, name: str) -> str:
    """The type of one object, as git names it. An object that is missing is an error."""
    return _run(repo_path, "cat-file", "-t", name).decode("ascii").strip()


def check_clean(repo_path: Path, paths: Sequence[Path]) -> Cleanliness:
    """Whether every one of ``paths`` matches its committed content (ADR-0010, point 2).

    ``git status --porcelain=v1 -z`` over exactly the anchored paths, never
    the whole tree: a change elsewhere in the working tree must never refuse
    an affirmation whose endpoints do not touch it. An anchored path git has
    never seen committed — untracked — is reported dirty too: ``git diff
    --quiet`` alone would call it clean, having nothing to diff against, and
    an anchor pointing at content that was never committed is exactly the
    case this check exists to catch. Many paths are read in parts, and a part
    that fails fails the read.
    """
    if not paths:
        return Cleanliness(clean=True, dirty_paths=())
    dirty = tuple(
        sorted(
            name
            for part in _parts([str(path) for path in paths])
            for name in _dirty_paths(_run(repo_path, "status", "--porcelain=v1", "-z", "--", *part))
        )
    )
    return Cleanliness(clean=not dirty, dirty_paths=dirty)


def committed_paths(repo_path: Path, revision: str, paths: Sequence[Path]) -> frozenset[str]:
    """The subset of ``paths`` that ``revision`` holds, as repository-relative POSIX names.

    ``git ls-tree -r --name-only -z <revision> -- <paths>``, in parts when the
    paths are many (see the module docstring). Used with :func:`check_clean` to
    decide that a repository holds the committed content at every path an anchor
    names. A path the revision never held is missing from the answer.
    """
    if not paths:
        return frozenset()
    held: set[str] = set()
    for part in _parts([path.as_posix() for path in paths]):
        output = _run(repo_path, "ls-tree", "-r", "--name-only", "-z", revision, "--", *part)
        held.update(name for name in output.decode("utf-8").split("\0") if name)
    return frozenset(held)


def _dirty_paths(output: bytes) -> list[str]:
    """Every path named by a NUL-separated ``git status --porcelain=v1 -z`` report.

    Splitting on NUL rather than parsing line by line is what keeps a path
    containing a space, or any other byte the line form would quote, intact
    — an anchored path is exactly the kind of caller-supplied name this
    check must not misread. An entry whose status is a rename or a copy ('R'
    or 'C' in either column) carries a second NUL-terminated field, the
    original path, immediately after its own; that field is skipped rather
    than read as a further entry, since it is never one of the anchored
    paths this query named. Not expected for a query scoped to specific
    paths — git reports a rename only when both the old and new names are
    otherwise in scope — but handled rather than assumed away.
    """
    fields = output.decode("utf-8").split("\0")
    dirty: list[str] = []
    index = 0
    while index < len(fields):
        field = fields[index]
        if not field:
            index += 1
            continue
        status, path = field[:2], field[3:]
        dirty.append(path)
        if "R" in status or "C" in status:
            index += 1  # the rename/copy's original-path field, not an entry
        index += 1
    return dirty


def read_before_content(repo_path: Path, revision: str, path: Path) -> bytes:
    """The bytes ``path`` held at ``revision``, for display only (ADR-0010, point 3).

    ``git show <revision>:<path>``. ``path`` is relative to ``repo_path``,
    the same path an anchor names. The adapter never checks this content out
    or writes it anywhere; it is fetched once, rendered, and discarded.
    """
    return _run(repo_path, "show", f"{revision}:{path.as_posix()}")


def read_committed_file(repo_path: Path, revision: str, path: PurePosixPath) -> bytes | None:
    """The bytes that ``revision`` holds at ``path``, or ``None`` if it holds no file there.

    ``git cat-file --batch --follow-symlinks``. A symbolic link is followed as the revision
    holds it, and not as the working tree has it now. So the answer is the file that a
    reader of the commit gets. A link that leaves the repository gives no file.
    """
    name = f"{revision}:{path.as_posix()}"
    if "\n" in name:
        return None
    output = _run(
        repo_path, "cat-file", "--batch", "--follow-symlinks", stdin=os.fsencode(f"{name}\n")
    )
    header, _, content = output.partition(b"\n")
    match header.split(b" "):
        case [_, b"blob", size] if len(content) == int(size) + 1:
            return content[:-1]
    return None


def read_working_file(repo_path: Path, path: Path) -> bytes:
    """The bytes that ``path`` holds now in the working tree at ``repo_path``.

    For display only (ADR-0010). ``path`` is relative to ``repo_path``, as an
    anchor names it. A path that leads out of the repository, through ``..``,
    as an absolute path or through a symbolic link, is not read: the rule of
    the reader of the would-be store (:mod:`affirmatrix.sources.store`). Only a
    regular file is read. Each failure is a :class:`RepositoryError` whose text
    is the reason, without the path.
    """
    try:
        base = repo_path.resolve()
        target = (base / path).resolve()
        if not target.is_relative_to(base):
            raise RepositoryError("the path leads out of the repository")
        if target.exists() and not target.is_file():
            raise RepositoryError("this is not a regular file")
        return target.read_bytes()
    except OSError as error:
        raise RepositoryError(error.strerror or str(error)) from error
    except (ValueError, RuntimeError) as error:
        raise RepositoryError(f"the path cannot be resolved: {error}") from error


@dataclass(frozen=True, slots=True)
class Person:
    """A name, an e-mail address and a date, as a commit records them.

    The date is the ISO 8601 form with the offset that ``git log
    --format=%cI`` gives.
    """

    name: str
    email: str
    date: str


@dataclass(frozen=True, slots=True)
class RecordingCommit:
    """The facts of the commit that added an act.

    Every field is text that the commit holds, as written. The committer, the
    author and the sign-offs are what a person set when they made the commit.
    The tool does not check them. ``signature`` is the word for the status that
    git gives (see :data:`SIGNATURE_WORDS`). The tool runs no cryptography.
    """

    commit: Revision
    subject: str
    committer: Person
    author: Person
    signed_off_by: tuple[str, ...]
    signature: str


#: The word for each status letter of ``git log --format=%G?``. The two expired
#: letters, an expired signature and an expired key, share one word.
SIGNATURE_WORDS = {
    "N": "none",
    "G": "good",
    "B": "bad",
    "U": "unknownValidity",
    "X": "expired",
    "Y": "expired",
    "R": "revoked",
    "E": "cannotCheck",
}

# One field of each kind, separated by NUL. A commit message cannot hold a NUL,
# so no field can run into the next one. The sign-offs travel as one field, joined
# by the unit separator.
_FORMAT_FIELDS = (
    "%H",
    "%cn",
    "%ce",
    "%cI",
    "%an",
    "%ae",
    "%aI",
    "%G?",
    "%s",
    "%(trailers:key=Signed-off-by,valueonly,unfold,separator=%x1f)",
)
_FORMAT = "%x00".join(_FORMAT_FIELDS)


def check_own_repository(case_root: Path) -> None:
    """Make sure that ``case_root`` is the top level of a repository of its own (ADR-0015).

    :implements: SEG-SREQ-301

    ``git rev-parse --show-toplevel`` must name the case root. A worktree of
    another repository passes, because its top level is the worktree. A case
    that lies inside another repository fails: the history of the enclosing
    repository says nothing about the case. Git is never told where the
    repository is (no ``--git-dir``, no ``-C`` into a parent). Raises
    :class:`RepositoryError` when the case is not a repository, or when its
    top level is another directory.
    """
    top_level = _run(case_root, "rev-parse", "--show-toplevel").decode("utf-8", errors="replace")
    if Path(top_level.rstrip("\n")).resolve() != case_root.resolve():
        raise RepositoryError(
            f"{case_root} is not the top level of a repository: it lies inside {top_level.strip()}"
        )


def folder_in_repository(path: Path) -> PurePosixPath:
    """The folder ``path``, seen from the top level of the repository that it lies in."""
    prefix = _run(path, "rev-parse", "--show-prefix").decode("utf-8", errors="surrogateescape")
    return PurePosixPath(prefix.removesuffix("\n"))


def has_commits(case_root: Path) -> bool:
    """Whether the history of the case holds at least one commit (ADR-0015).

    ``git rev-parse --verify --quiet HEAD``. Status 1 with no output means that
    ``HEAD`` names no commit yet, as in a repository that was just created. Any
    other failure is a :class:`RepositoryError`.
    """
    return bool(_run(case_root, "rev-parse", "--verify", "--quiet", "HEAD", accept=(0, 1)).strip())


def is_shallow(case_root: Path) -> bool:
    """Whether the history of the case is cut short, as in a clone made with ``--depth``."""
    answer = _run(case_root, "rev-parse", "--is-shallow-repository").decode("ascii").strip()
    if answer not in {"true", "false"}:
        raise RepositoryError(f"git does not say whether {case_root} is shallow: {answer!r}")
    return answer == "true"


def find_recording_commits(
    case_root: Path, acts: Collection[PurePosixPath]
) -> dict[PurePosixPath, Revision]:
    """For each act, the earliest commit of the history that added its file.

    :implements: SEG-SREQ-293

    One search serves all the acts. The result has no entry for an act that no
    commit adds. A merge commit has no list of files, so it is never the answer.
    No setting of the user changes the answer: ``--root`` lists what the first commit
    added, when ``log.showRoot`` is false too, and ``--no-renames`` keeps the file of an
    act that was chained again an added file.
    """
    directories = sorted({act.parent.as_posix() for act in acts})
    if not directories:
        return {}
    found = _run(
        case_root,
        "log",
        "--reverse",
        "--format=commit:%H",
        "--name-only",
        "--diff-filter=A",
        "--no-renames",
        "--no-color",
        "--root",
        "--no-follow",
        "--",
        *directories,
    )
    wanted = {act.as_posix(): act for act in acts}
    recorded: dict[PurePosixPath, Revision] = {}
    commit = ""
    for line in found.decode("utf-8", errors="replace").split("\n"):
        if line.startswith("commit:"):
            commit = line.removeprefix("commit:")
        elif line in wanted:
            recorded.setdefault(wanted[line], Revision(commit))
    return recorded


def files_added_by_last_commit(case_root: Path, directory: PurePosixPath) -> frozenset[str]:
    """The files below ``directory`` that the last commit of the case added, by their names.

    ``git diff-tree HEAD``. A merge commit adds none.
    """
    found = _run(
        case_root,
        "diff-tree",
        "--root",
        "--no-commit-id",
        "--name-only",
        "--diff-filter=A",
        "--no-renames",
        "-r",
        "-z",
        "HEAD",
        "--",
        directory.as_posix(),
    )
    return frozenset(name for name in found.decode("utf-8", errors="replace").split("\0") if name)


@dataclass(frozen=True, slots=True)
class HistoricCommit:
    """One commit as git holds it. The author and the message are the bytes of the commit."""

    commit: str
    parents: tuple[str, ...]
    author: bytes
    message: bytes
    encoding: bytes | None
    #: The mode and the blob of each file, by its path.
    files: Mapping[str, tuple[str, str]]

    @property
    def author_name(self) -> str:
        """The name of the author, for a report."""
        return self.author.rpartition(b" <")[0].decode("utf-8", errors="replace")


def read_history(case_root: Path) -> list[HistoricCommit]:
    """Every commit that the last commit of the case descends from, a parent before its child.

    ``git rev-list``, ``git cat-file --batch`` for the commits, and ``git ls-tree`` for the
    files of each. A submodule is refused, because a case has none.
    """
    names = _run(case_root, "rev-list", "--reverse", "--topo-order", "HEAD").decode().split()
    objects = read_objects(case_root, names)
    return [_historic(case_root, name, objects[name]) for name in names]


def _historic(case_root: Path, name: str, content: bytes) -> HistoricCommit:
    head, _, message = content.partition(b"\n\n")
    # A header line that begins with a blank continues the one before, such as a signature.
    fields = [line.partition(b" ") for line in head.split(b"\n") if not line.startswith(b" ")]
    values = {key: value for key, _, value in fields}
    files: dict[str, tuple[str, str]] = {}
    for line in _run(case_root, "ls-tree", "-r", "-z", "--full-tree", name).split(b"\0"):
        if not line:
            continue
        facts, _, path = line.partition(b"\t")
        mode, kind, blob = facts.decode().split()
        if kind != "blob":
            raise RepositoryError(f"the commit {name} holds a {kind}, which a case cannot have")
        files[path.decode("utf-8", errors="surrogateescape")] = (mode, blob)
    return HistoricCommit(
        commit=name,
        parents=tuple(value.decode() for key, _, value in fields if key == b"parent"),
        author=values[b"author"],
        message=message,
        encoding=values.get(b"encoding"),
        files=files,
    )


def read_objects(repo_path: Path, names: Collection[str]) -> dict[str, bytes]:
    """The content of each object by its full hash, with one ``git cat-file --batch``."""
    wanted = sorted(set(names))
    if not wanted:
        return {}
    output = _run(
        repo_path, "cat-file", "--batch", stdin="".join(f"{name}\n" for name in wanted).encode()
    )
    contents: dict[str, bytes] = {}
    position = 0
    for name in wanted:
        end = output.index(b"\n", position)
        facts = output[position:end].decode().split()
        if len(facts) != 3:
            raise RepositoryError(f"{repo_path} does not hold the object {name}")
        start, size = end + 1, int(facts[2])
        contents[name] = output[start : start + size]
        position = start + size + 1
    return contents


def committer_line(repo_path: Path) -> bytes:
    """The person that git would name as the committer now, as a commit writes it.

    ``git var GIT_COMMITTER_IDENT``. Git refuses when nobody has told it who the person is.
    """
    return _run(repo_path, "var", "GIT_COMMITTER_IDENT").strip()


def current_branch(repo_path: Path) -> str | None:
    """The name of the present branch, or ``None`` when no branch is checked out."""
    found = _run(repo_path, "symbolic-ref", "--quiet", "--short", "HEAD", accept=(0, 1))
    return found.decode("utf-8", errors="replace").strip() or None


def branch_exists(repo_path: Path, branch: str) -> bool:
    """Whether the repository has a local branch with this name. A name git refuses is an error."""
    _run(repo_path, "check-ref-format", "--branch", branch)
    return bool(_run(repo_path, "for-each-ref", f"refs/heads/{branch}").strip())


def has_changes(repo_path: Path) -> bool:
    """Whether the working tree has a change, or a file, that no commit holds."""
    return bool(_run(repo_path, "status", "--porcelain=v1").strip())


def published_as(case_root: Path) -> tuple[str, ...]:
    """The branches of other repositories, as this one knows them, that hold the last commit.

    ``git for-each-ref --contains HEAD refs/remotes``. It asks no other repository, so a
    commit that someone fetched from another copy is not seen here.
    """
    found = _run(
        case_root, "for-each-ref", "--contains=HEAD", "--format=%(refname:short)", "refs/remotes"
    )
    return tuple(found.decode("utf-8", errors="replace").split())


def read_commits(case_root: Path, commits: Collection[Revision]) -> dict[Revision, RecordingCommit]:
    """The facts of each commit, from one call of git for all of them.

    :implements: SEG-SREQ-470
    :implements: SEG-SREQ-471
    :implements: SEG-SREQ-296
    :implements: SEG-SREQ-297
    :implements: SEG-SREQ-299

    ``git show`` shows the commits that it gets as arguments, and no other. So
    the signature check, which can start a program, runs for these commits
    only. A list too long for one call is read in parts (:func:`_parts`).
    The identity is as a commit records it: name, e-mail address and date, for
    the committer and for the author. No mailmap is applied (``--no-mailmap``).
    ``--no-show-signature`` keeps the signature text that ``log.showSignature``
    adds out of the output. A commit with a signature status that the adapter
    does not know has no entry.
    """
    asked = sorted(str(commit) for commit in commits)
    fields: list[str] = []
    for part in _parts(asked):
        records = _run(
            case_root,
            "show",
            "--no-patch",
            "--no-mailmap",
            "--no-show-signature",
            "--no-color",
            "-z",
            f"--format=format:{_FORMAT}",
            *part,
            "--",
        )
        fields += records.decode("utf-8", errors="replace").split("\0")
    width = len(_FORMAT_FIELDS)
    if len(fields) != width * len(asked) or fields[::width] != asked:
        raise RepositoryError(f"git gave an unexpected record for a commit in {case_root}")
    facts: dict[Revision, RecordingCommit] = {}
    for index, commit in enumerate(Revision(value) for value in asked):
        record = fields[index * width : (index + 1) * width]
        _, committer_name, committer_email, committer_date, *rest = record
        author_name, author_email, author_date, letter, subject, trailers = rest
        if letter not in SIGNATURE_WORDS:
            continue
        facts[commit] = RecordingCommit(
            commit=commit,
            subject=subject,
            committer=Person(committer_name, committer_email, committer_date),
            author=Person(author_name, author_email, author_date),
            signed_off_by=tuple(item for item in trailers.strip("\n").split("\x1f") if item),
            signature=SIGNATURE_WORDS[letter],
        )
    return facts


__all__ = [
    "PATHS_PER_CALL",
    "PATH_BYTES_FLOOR",
    "SHORTEST_ABBREVIATION",
    "SIGNATURE_WORDS",
    "Cleanliness",
    "Person",
    "RecordingCommit",
    "RepositoryError",
    "Revision",
    "check_clean",
    "check_own_repository",
    "commits_starting_with",
    "committed_paths",
    "discover_revision",
    "find_recording_commits",
    "folder_in_repository",
    "has_commits",
    "is_abbreviated_hash",
    "is_full_hash",
    "is_shallow",
    "read_before_content",
    "read_commits",
    "read_working_file",
]
