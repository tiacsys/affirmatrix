"""A judgement's inputs, explicit, discovered, or refused (SEG-SREQ-105…113).

An affirmation's role, reason, and source revisions, and the package gate's
implementation revision, are each supplied one of three ways: given
explicitly, discovered under one checked rule, or refused when neither is
available. This module is where that rule lives, once, for every judgement
that depends on it.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from affirmatrix.cli import _builds, _repository
from affirmatrix.config import LOCAL_FILE, Config, InputKind
from affirmatrix.records import NodeRecord, RecordSource
from affirmatrix.sources import SourceError, composed
from affirmatrix.sources.builds import BuildRecord
from affirmatrix.sources.store import StoreLoader


class JudgementError(Exception):
    """A judgement's inputs could not be resolved — explicit, discovered, or refused.

    Raised for a missing role or reason argparse itself would already
    refuse, for a dirty anchor a discovered revision cannot be recorded
    against, for an anchor with no repository and no explicit revision, for a
    given revision that identifies no single commit, and for a role outside a
    configured vocabulary. Every case is the command line's own request it
    could not judge (exit status 2).
    """


def endpoint_repository_name(node: NodeRecord) -> str | None:
    """The one repository name every named content hash of this node agrees on.

    ``None`` when the node's anchors do not all agree on one repository name
    — the would-be store's own anchors always do, since one node's content
    lives in one place — which reads the same as "no repository stands
    behind this anchor" (SEG-SREQ-110): either way a revision must be given
    explicitly.
    """
    names = {anchor.repository for anchor in node.content_anchors.values()}
    return next(iter(names)) if len(names) == 1 else None


def resolve_revision(node: NodeRecord, *, config: Config, given: str | None, label: str) -> str:
    """One endpoint's source revision: given, discovered, or refused.

    :implements: SEG-SREQ-107
    :implements: SEG-SREQ-108
    :implements: SEG-SREQ-110
    :implements: SEG-SREQ-363
    :implements: SEG-SREQ-429

    ``given`` overrides discovery entirely when present
    (:func:`_given_revision`). Otherwise, where the node's anchors name a
    repository the configuration maps (SEG-SREQ-107), the working tree's
    revision is discovered and the anchored paths checked clean before it is
    trusted (SEG-SREQ-108);
    lacking a mapped repository, a revision must be given explicitly
    (SEG-SREQ-110). Where the operator accepted an older documentation build, the
    content was read at the commit of the build, so that commit is the revision. A
    repository that cannot be read is refused, naming the
    repository as the configuration names it and giving the reason; the read
    comes before anything is written, so the refusal writes nothing.
    """
    if given is not None:
        return _given_revision(node, config=config, given=given, label=label)
    repository_name = endpoint_repository_name(node)
    repository_path = config.repository(repository_name) if repository_name is not None else None
    if repository_path is None:
        raise JudgementError(
            f"{label}: {_no_repository(repository_name, config)}; "
            "a revision must be given explicitly (--revision)"
        )
    if repository_name in config.commits:
        return config.commits[repository_name]
    anchored_paths = [Path(anchor.path) for anchor in node.content_anchors.values()]
    try:
        revision = _repository.discover_revision(repository_path)
        cleanliness = _repository.check_clean(repository_path, anchored_paths)
    except _repository.RepositoryError as error:
        raise JudgementError(
            f"{label}: the repository {repository_name} cannot be read: {error}"
        ) from error
    if not cleanliness.clean:
        raise JudgementError(
            f"{label}: the content at {', '.join(cleanliness.dirty_paths)} differs from what "
            f"is committed at {revision}; refusing to record a discovered revision"
        )
    return str(revision)


def _no_repository(name: str | None, config: Config) -> str:
    """Why no repository stands behind an endpoint: not declared, or without a location."""
    declared = None if name is None else config.inputs.get(name)
    if declared is not None and declared.kind is InputKind.REPOSITORY:
        return (
            f"the repository {name} has no location on this machine "
            f"({config.case / LOCAL_FILE}, or --input {name}=PATH)"
        )
    return "no repository is configured for this endpoint's anchor"


def _given_revision(node: NodeRecord, *, config: Config, given: str, label: str) -> str:
    """The full commit hash that a given revision stands for, or a refusal.

    :implements: SEG-SREQ-109
    :implements: SEG-SREQ-363
    :implements: SEG-SREQ-377
    :implements: SEG-SREQ-379

    A full hash is recorded as given, and no repository is read. The first
    digits of a hash are looked up in the repository behind the endpoint's
    anchor, and the full hash of the one commit they identify is recorded.
    Everything else is refused, a branch name and ``HEAD`` among it: the
    record must hold a commit, and a name means another commit tomorrow.
    """
    if _repository.is_full_hash(given):
        return given
    refused = f"{label}: the revision {given!r}"
    if not _repository.is_abbreviated_hash(given):
        raise JudgementError(
            f"{refused} is not a commit hash; give a full hash (40 or 64 lowercase hexadecimal "
            f"digits) or its first digits, at least {_repository.SHORTEST_ABBREVIATION}"
        )
    repository_name = endpoint_repository_name(node)
    repository_path = config.repository(repository_name) if repository_name is not None else None
    if repository_path is None:
        raise JudgementError(
            f"{refused} is not a full commit hash, and no repository is configured for this "
            "endpoint's anchor to look it up in; give the full hash"
        )
    try:
        commits = _repository.commits_starting_with(repository_path, given)
    except _repository.RepositoryError as error:
        raise JudgementError(
            f"{label}: the repository {repository_name} cannot be read: {error}"
        ) from error
    if not commits:
        raise JudgementError(
            f"{refused} is the start of no commit hash in the repository {repository_name}"
        )
    if len(commits) > 1:
        raise JudgementError(
            f"{refused} is the start of {len(commits)} commit hashes in the repository "
            f"{repository_name}; give more digits"
        )
    return str(commits[0])


def check_role(role: str, config: Config) -> None:
    """Refuse a role outside a configured vocabulary.

    :implements: SEG-SREQ-113

    Where no vocabulary is configured, every role is accepted — enforcement
    is opt-in, by configuring one at all.
    """
    if config.roles is not None and role not in config.roles:
        raise JudgementError(
            f"role {role!r} is outside the configured role vocabulary: "
            f"{', '.join(sorted(config.roles))}"
        )


def resolve_gate_revision(config: Config, *, given: str | None) -> str:
    """The proof gate's implementation revision, under the same rule as an endpoint's.

    :implements: SEG-SREQ-112
    :implements: SEG-SREQ-367

    ``given`` overrides discovery. Otherwise it is the revision of the repository
    that the declared verification runs tested, discovered there, and the whole
    repository is checked clean. A revision must be given explicitly when no run is
    declared, or when that repository has no location.
    """
    if given is not None:
        return given
    runs = config.locators.test_outcomes
    if not runs:
        raise JudgementError(
            "no verification run names a tested repository; a revision must be given "
            "explicitly (--revision)"
        )
    try:
        name = composed.one_tested(config, runs)
    except SourceError as error:
        raise JudgementError(str(error)) from error
    repository_path = config.repository(name)
    if repository_path is None:
        raise JudgementError(
            f"the tested repository {name} has no location on this machine: give it in "
            f"{config.case / LOCAL_FILE} or with --input {name}=PATH, or give a revision "
            "(--revision)"
        )
    try:
        revision = _repository.discover_revision(repository_path)
        cleanliness = _repository.check_clean(repository_path, [Path(".")])
    except _repository.RepositoryError as error:
        raise JudgementError(f"the tested repository {name} cannot be read: {error}") from error
    if not cleanliness.clean:
        raise JudgementError(
            f"the tested repository {name} is dirty at {', '.join(cleanliness.dirty_paths)}; "
            f"refusing to record a discovered revision at {revision}"
        )
    return str(revision)


def add_input_argument(parser: argparse.ArgumentParser) -> None:
    """``--input NAME=PATH``, repeatable: where one input lies, for this command only.

    A relative path is taken from the working directory. It wins over the local
    layer of the configuration.
    """
    parser.add_argument(
        "--input",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="where an input of the configuration lies, for this command; repeatable",
    )


def given_locations(entries: Sequence[str]) -> dict[str, Path]:
    """The locations that ``--input`` gives, by input name.

    :implements: SEG-SREQ-413
    """
    given: dict[str, Path] = {}
    for entry in entries:
        name, separator, path = entry.partition("=")
        if not (name and separator and path):
            raise JudgementError(f"--input {entry!r} is not of the form NAME=PATH")
        if name in given:
            raise JudgementError(f"--input gives the location of {name!r} twice")
        given[name] = Path(path)
    return given


def runs_given(config: Config) -> tuple[str, ...]:
    """The verification runs whose location this command line gives, in name order."""
    return _given(config, InputKind.VERIFICATION_RUN)


def builds_given(config: Config) -> tuple[str, ...]:
    """The documentation builds whose location this command line gives, in name order."""
    return _given(config, InputKind.DOCS_BUILD)


def _given(config: Config, kind: InputKind) -> tuple[str, ...]:
    return tuple(name for name in sorted(config.given) if config.inputs[name].kind is kind)


def split_runs(current: str | None, config: Config) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The runs that supply test evidence, and those that have no location.

    :implements: SEG-SREQ-229
    :implements: SEG-SREQ-233

    A given current stream holds its own evidence, so no run is read beside it,
    and a run whose location the command line gives as well is refused.
    """
    if current is not None:
        if runs_given(config):
            raise JudgementError(
                "the location of a verification run and a current stream are both given; a "
                "given stream holds its own test evidence, so give one or the other"
            )
        return (), ()
    declared = config.locators.test_outcomes
    located = tuple(run for run in declared if config.location(run) is not None)
    return located, tuple(run for run in declared if run not in located)


def require_runs(missing: Sequence[str], config: Config) -> None:
    """Refuse a verdict that would leave out a declared run in silence.

    :implements: SEG-SREQ-419
    """
    if missing:
        raise JudgementError(
            f"the verification run {', '.join(missing)} has no location on this machine, and "
            f"its results would be missing: give it in {config.case / LOCAL_FILE} or with "
            "--input NAME=PATH"
        )


@dataclass(frozen=True, slots=True)
class Current:
    """The current stream of one command, and how its sources are read.

    ``config`` is the configuration to resolve revisions with: it names the commit of
    each repository that an accepted build describes. ``builds`` says from which
    commit each documentation build is, and is empty for a given stream.
    """

    stream: RecordSource
    config: Config
    builds: tuple[BuildRecord, ...] = ()


def resolve_current(
    args: argparse.Namespace, config: Config, *, runs: Sequence[str] = ()
) -> Current:
    """The producer supplying the current stream: given, configured, or refused.

    :implements: SEG-SREQ-142
    :implements: SEG-SREQ-229

    ``--current`` names a store of stand-in records explicitly and wins when given.
    Otherwise the producer is composed from the locators of the configuration, after
    each documentation build is compared with the current commit of its repository
    (:mod:`affirmatrix.cli._builds`). ``runs`` are the names of the verification runs
    to read, and a verb that names none reads none. Absent all of them, or when a
    configured input cannot be read, the request cannot be judged — every such
    failure is a source error, folded into one exception here rather than asking
    each call site to catch several.
    """
    accepted = getattr(args, "accept_build", None)
    try:
        if args.current is not None:
            if accepted:
                raise SourceError(
                    "--accept-build and --current are both given; a given stream "
                    "comes from no documentation build"
                )
            return Current(StoreLoader(root=Path(args.current)), config)
        settled, records = _builds.settle(config, accepted)
        return Current(composed.from_config(settled, runs=runs, read_at=_read_at), settled, records)
    except SourceError as error:
        raise JudgementError(str(error)) from error


def _read_at(repository: Path, commit: str, path: Path) -> bytes:
    """A file as a commit holds it, for the readers of the library, which run no git."""
    try:
        return _repository.read_before_content(repository, commit, path)
    except _repository.RepositoryError as error:
        raise SourceError(f"at {commit}: {error}") from error


def resolve_evaluation_date(given: str | None) -> date:
    """The date a waiver's expiry is judged against, given or defaulting to today."""
    return date.fromisoformat(given) if given is not None else date.today()


def resolve_timestamp(given: str | None) -> datetime:
    """The snapshot timestamp, given or defaulting to now, always timezone-aware UTC."""
    if given is None:
        return datetime.now(UTC)
    parsed = datetime.fromisoformat(given)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


__all__ = [
    "Current",
    "JudgementError",
    "add_input_argument",
    "builds_given",
    "check_role",
    "endpoint_repository_name",
    "given_locations",
    "require_runs",
    "resolve_current",
    "resolve_evaluation_date",
    "resolve_gate_revision",
    "resolve_revision",
    "resolve_timestamp",
    "runs_given",
    "split_runs",
]
