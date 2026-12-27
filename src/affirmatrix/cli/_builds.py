"""Whether a documentation build describes the current commit of its repository.

A documentation build names the commit it was made from
(:mod:`affirmatrix.sources.builds`). For each build that a command reads, this
module compares that commit with the current one of the repository:

* The two are the same: the sources are read from the working tree, as always.
* They differ: the command is refused, and the refusal names both. The operator can
  accept the build by its name, with ``--accept-build``, for that one command. Then
  the repository is read at the commit of the build, and that commit is the revision
  that a record gets. No key of the configuration accepts a build, and the proof
  verbs have no such option.

Which files changed between the two commits is no part of the rule.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import replace

from affirmatrix.cli import _repository
from affirmatrix.config import Config
from affirmatrix.sources import builds
from affirmatrix.sources.builds import BuildError, BuildRecord


def add_accept_argument(parser: argparse.ArgumentParser) -> None:
    """``--accept-build NAME``, repeatable: use a build from another commit, one time."""
    parser.add_argument(
        "--accept-build",
        action="append",
        default=[],
        metavar="NAME",
        help="use this documentation build although it is not from the current commit; "
        "its repository is then read at the commit of the build; repeatable",
    )


def settle(
    config: Config, accepted: Sequence[str] | None
) -> tuple[Config, tuple[BuildRecord, ...]]:
    """The configuration to read the builds with, and what each build says about itself.

    :implements: SEG-SREQ-426
    :implements: SEG-SREQ-427
    :implements: SEG-SREQ-428
    :implements: SEG-SREQ-430
    :implements: SEG-SREQ-431

    The configuration that comes back reads the repository of each accepted build at
    the commit of the build. ``accepted`` is ``None`` for a verb that has no option to
    accept a build, and then no refusal names the option. Raises
    :class:`~affirmatrix.sources.builds.BuildError`.
    """
    names = builds.names(config)
    for name in accepted or ():
        if name not in names:
            raise BuildError(
                f"--accept-build names {name!r}, which is no documentation build that the "
                f"configuration reads (it reads: {', '.join(names) or 'none'})"
            )
    records = tuple(builds.records(config))
    _refuse_two_commits(records)
    commits = {}
    for record in records:
        current = _current_commit(config, record)
        if record.revision == current:
            continue
        if record.name not in (accepted or ()):
            other_way = (
                ""
                if accepted is None
                else f", or use the build all the same with --accept-build {record.name}"
            )
            raise BuildError(
                f"the documentation build {record.name} was built from {record.repository} at "
                f"{record.revision}, but the repository is at {current}: build the "
                f"documentation again{other_way}"
            )
        commits[record.repository] = record.revision
    return replace(config, commits=commits), records


def _refuse_two_commits(records: Sequence[BuildRecord]) -> None:
    """Refuse builds that describe one repository at two commits: a case holds one state of it."""
    first: dict[str, BuildRecord] = {}
    for record in records:
        other = first.setdefault(record.repository, record)
        if other.revision != record.revision:
            raise BuildError(
                f"two documentation builds are from different commits of {record.repository}: "
                f"{other.name} from {other.revision}, {record.name} from {record.revision}"
            )


def _current_commit(config: Config, record: BuildRecord) -> str:
    location = builds.location_of(config, record.repository)
    try:
        return str(_repository.discover_revision(location))
    except _repository.RepositoryError as error:
        raise BuildError(
            f"the documentation build {record.name} cannot be compared with the current commit "
            f"of {record.repository}: the repository cannot be read: {error}"
        ) from error


def refuse_uncommitted(records: Sequence[BuildRecord]) -> None:
    """Refuse a build that was made with uncommitted changes: nobody can make it again."""
    for record in records:
        if not record.clean:
            raise BuildError(uncommitted(record))


def uncommitted(record: BuildRecord) -> str:
    """What to say about a build that was made with uncommitted changes."""
    return (
        f"the documentation build {record.name} was made from {record.repository} with "
        f"uncommitted changes ({record.changes}), so nobody can make it again"
    )


__all__ = ["add_accept_argument", "refuse_uncommitted", "settle", "uncommitted"]
