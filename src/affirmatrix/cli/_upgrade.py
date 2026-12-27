"""``case upgrade``: the whole history of a case, written again in the present format.

An affirmation gets its person and its date from the commit that added it (ADR-0009). So
an upgrade that adds one commit would name one person for every affirmation. This verb
gives every commit of the old history a new one, with the same author, author date and
message (ADR-0020).

The adapter never writes to git (ADR-0010). The verb writes one file, a stream for ``git
fast-import``, and prints the commands that the person types. The stream makes a new
branch. The old branch stays as it is.
"""

from __future__ import annotations

import argparse
import re
import shlex
import tempfile
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from affirmatrix import commitment
from affirmatrix.case import AffirmationStore, AffirmationStoreError, upgrade
from affirmatrix.cli import _judgement, _outcome, _repository
from affirmatrix.config import Config, ConfigError, checked_namespace
from affirmatrix.identity import BASE

#: The kinds of the two ends of each edge that a person can affirm.
_ENDS = {
    "Refines": ("Requirement", "Requirement"),
    "Implements": ("Implementation", "Requirement"),
    "Verifies": ("TestSpecification", "Requirement"),
}
_TRAILER = "Upgraded-from"
_TRAILER_LINE = re.compile(rb"[A-Za-z][A-Za-z0-9-]*: .*")


def add_upgrade_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--output", required=True, help="the file to write, for git fast-import; it must be new"
    )
    parser.add_argument(
        "--branch", help="the new branch; without it, the present one with -upgraded at the end"
    )
    parser.add_argument(
        "--namespace", help=f"the namespace of the upgraded case; without it, {BASE}"
    )


def handle_upgrade(args: argparse.Namespace, config: Config | None, store: AffirmationStore) -> int:
    """Write the history of an old case in the present format, for ``git fast-import``.

    :implements: SEG-SREQ-485
    :implements: SEG-SREQ-492
    :implements: SEG-SREQ-494
    """
    output = Path(args.output)
    try:
        namespace = checked_namespace(args.namespace) if args.namespace else BASE
        _repository.check_own_repository(store.root)
        history = _history(store.root)
        if history is None:
            print("the case has the present format, nothing to upgrade")
            return _outcome.exit_for(_outcome.POSITIVE)
        branch = _new_branch(store.root, args.branch)
        committer = _repository.committer_line(store.root)
        contents = _repository.read_objects(
            store.root, {blob for commit in history for _, blob in commit.files.values()}
        )
    except ConfigError as error:
        raise _judgement.JudgementError(str(error)) from error
    except _repository.RepositoryError as error:
        raise _judgement.JudgementError(f"the case cannot be upgraded: {error}") from error

    commits: list[upgrade.Commit] = []
    acts: tuple[upgrade.Act, ...] = ()
    for old in history:
        files = {path: contents[blob] for path, (_, blob) in old.files.items()}
        try:
            commits.append(upgrade.upgraded(files, acts, namespace=namespace, edge_hash=_edge_hash))
        except (AffirmationStoreError, KeyError, ValueError) as error:
            raise _judgement.JudgementError(
                f"the commit {old.commit} of the case cannot be upgraded: {error}"
            ) from error
        acts = commits[-1].acts
    _check_last(history[-1], contents, commits[-1], namespace)

    try:
        with output.open("xb") as stream:
            stream.writelines(_stream(history, commits, branch, committer))
    except OSError as error:
        raise _judgement.JudgementError(f"{output} cannot be written: {error}") from error
    _report(store.root, history, commits, branch, output, namespace)
    return _outcome.exit_for(_outcome.POSITIVE)


def _history(root: Path) -> list[_repository.HistoricCommit] | None:
    """The commits of the case, the first one first, or ``None`` when it is not an old case.

    :implements: SEG-SREQ-491
    """
    if not _repository.has_commits(root):
        raise _judgement.JudgementError(f"the case at {root} has no commit, so nothing to upgrade")
    if _repository.is_shallow(root):
        raise _judgement.JudgementError(
            "the history of the case is cut short. Get all of it first: git fetch --unshallow"
        )
    history = _repository.read_history(root)
    if not upgrade.is_former(dict.fromkeys(history[-1].files, b"")):
        return None
    if _repository.has_changes(root):
        raise _judgement.JudgementError(
            f"the case at {root} has changes that no commit holds; commit or remove them first"
        )
    for commit in history:
        if len(commit.parents) > 1:
            raise _judgement.JudgementError(
                f"the commit {commit.commit} of the case is a merge. The acts of a case form one "
                "line, and the order of two merged lines is not known"
            )
    return history


def _new_branch(root: Path, given: str | None) -> str:
    branch = given or f"{_repository.current_branch(root) or 'case'}-upgraded"
    if _repository.branch_exists(root, branch):
        raise _judgement.JudgementError(
            f"the repository of the case already has a branch {branch}; give another name "
            "with --branch"
        )
    return branch


def _edge_hash(
    kind: str,
    from_id: str,
    to_id: str,
    from_hashes: Mapping[str, bytes],
    to_hashes: Mapping[str, bytes],
) -> bytes:
    if kind not in _ENDS:
        raise ValueError(f"a link of the kind {kind} cannot have a review event")
    from_kind, to_kind = _ENDS[kind]
    return commitment.edge_hash(
        from_id,
        to_id,
        kind,
        commitment.node_hash(from_kind, from_hashes),
        commitment.node_hash(to_kind, to_hashes),
    )


def _check_last(
    old: _repository.HistoricCommit,
    contents: Mapping[str, bytes],
    new: upgrade.Commit,
    namespace: str,
) -> None:
    """Make sure that the last commit reads as a case and holds each affirmation of the old one.

    :implements: SEG-SREQ-490
    """
    files = {path: contents[blob] for path, (_, blob) in old.files.items()}
    lost = upgrade.lost_affirmations(files, new.acts, namespace)
    if lost:
        raise _judgement.JudgementError(
            f"the affirmed hash of {len(lost)} links is not the one of their last review event, "
            f"so the upgrade would lose it: {', '.join(lost[:5])}"
        )
    with tempfile.TemporaryDirectory(prefix="affirmatrix-") as directory:
        root = Path(directory)
        for path, content in new.files.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        store = AffirmationStore(root=root, namespace=namespace)
        for records in (store.nodes(), store.edges(), store.review_events()):
            for _ in records:
                pass


def _stream(
    history: Iterable[_repository.HistoricCommit],
    commits: Iterable[upgrade.Commit],
    branch: str,
    committer: bytes,
) -> Iterator[bytes]:
    """The new history in the form that ``git fast-import`` reads.

    :implements: SEG-SREQ-488

    The stream begins with ``feature done`` and ends with ``done``, so git refuses a file
    that is cut short.
    """
    yield b"feature done\n"
    marks: dict[bytes, int] = {}
    last = 0
    parent: int | None = None
    for old, new in zip(history, commits, strict=True):
        for content in new.files.values():
            if content not in marks:
                last += 1
                marks[content] = last
                yield b"blob\nmark :%d\n" % last + _data(content)
        last += 1
        yield b"commit refs/heads/%s\nmark :%d\n" % (branch.encode(), last)
        yield b"author %s\ncommitter %s\n" % (old.author, committer)
        if old.encoding is not None:
            yield b"encoding %s\n" % old.encoding
        yield _data(_message(old))
        if parent is not None:
            yield b"from :%d\n" % parent
        parent = last
        yield b"deleteall\n"
        for path, content in sorted(new.files.items()):
            mode = old.files[path][0] if path in old.files else "100644"
            yield b"M %s :%d %s\n" % (mode.encode(), marks[content], _quoted(path))
        yield b"\n"
    yield b"done\n"


def _data(content: bytes) -> bytes:
    return b"data %d\n" % len(content) + content + b"\n"


def _message(old: _repository.HistoricCommit) -> bytes:
    """The old message with one more line, which names the old commit.

    The line joins the last paragraph when that holds lines of the same form, such as
    Signed-off-by, so git still reads all of them.
    """
    text = old.message.rstrip(b"\n")
    paragraphs = text.split(b"\n\n")
    joins = len(paragraphs) > 1 and all(
        _TRAILER_LINE.fullmatch(line) for line in paragraphs[-1].split(b"\n")
    )
    return text + (b"\n" if joins else b"\n\n") + f"{_TRAILER}: {old.commit}\n".encode()


def _quoted(path: str) -> bytes:
    raw = path.encode("utf-8", errors="surrogateescape")
    if not raw.startswith(b'"') and b"\n" not in raw:
        return raw
    escaped = raw.replace(b"\\", b"\\\\").replace(b'"', b'\\"').replace(b"\n", b"\\n")
    return b'"' + escaped + b'"'


def _report(
    root: Path,
    history: list[_repository.HistoricCommit],
    commits: list[upgrade.Commit],
    branch: str,
    output: Path,
    namespace: str,
) -> None:
    """Say what the new history holds, and how the person makes it a branch of the case.

    :implements: SEG-SREQ-493
    """
    acts = commits[-1].acts
    people: Counter[str] = Counter()
    present = set(acts)
    for old, new in zip(history, commits, strict=True):
        people[old.author_name] += sum(len(act.events) for act in new.added if act in present)
    affirmations = sum(len(act.events) for act in acts)
    print(f"upgraded: {len(commits)} commits, {affirmations} affirmations in {len(acts)} acts")
    for name, count in sorted(people.items()):
        if count:
            print(f"  recorded in the case history as {name}: {count}")
    print(f"written: {output}")
    git = f"git -C {shlex.quote(str(root))}"
    print("the case is not changed. To make the upgraded history a branch, and to configure it:")
    print(f"  {git} fast-import < {shlex.quote(str(output))}")
    print(f"  {git} switch {shlex.quote(branch)}")
    print(
        f"  affirmatrix case init --case {shlex.quote(str(root))} "
        f"--namespace {shlex.quote(namespace)}"
    )


__all__ = ["add_upgrade_arguments", "handle_upgrade"]
