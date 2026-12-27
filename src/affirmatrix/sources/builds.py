"""The commit that a documentation build was made from, as the build records it.

A documentation build is a folder. At its top it says which commit of the
repository it was built from, in the two files a run bundle also has for a
checkout (ADR-0019): ``<repository>.sha`` holds the full commit hash, and
``<repository>.dirty`` is empty when the checkout was clean, and otherwise holds
what the status command printed. ``<repository>`` is a name that the
configuration gives in ``built-from``. A build from several repositories has two files
for each of them.

This module reads the record and judges nothing. Whether the commit is the current
one is a question to git, and only the command line asks git.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from affirmatrix.config import LOCAL_FILE, Config, InputKind
from affirmatrix.sources import SourceError

_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


class BuildError(SourceError):
    """A documentation build has no location or does not say which commit it came from."""


@dataclass(frozen=True, slots=True)
class BuildRecord:
    """One documentation build and one repository of it, with the commit it came from.

    ``changes`` holds the first line of the dirty flag, or ``None`` for a build from
    a clean checkout.
    """

    name: str
    repository: str
    revision: str
    changes: str | None = None

    @property
    def clean(self) -> bool:
        return self.changes is None


def location_of(config: Config, name: str) -> Path:
    """Where an input lies, or a refusal that says how to give its location.

    :implements: SEG-SREQ-418
    """
    location = config.location(name)
    if location is None:
        raise BuildError(
            f"the input {name!r} has no location on this machine: give it in "
            f"{config.case / LOCAL_FILE} ('affirmatrix config locate' writes that file) or "
            f"with --input {name}=PATH"
        )
    return location


def names(config: Config) -> tuple[str, ...]:
    """The documentation builds that the locators read, each once, in name order."""
    locators = config.locators
    listed = (*locators.requirements, *locators.implementations, *locators.test_specifications)
    return tuple(
        sorted(
            {
                locator.input
                for locator in listed
                if config.inputs[locator.input].kind is InputKind.DOCS_BUILD
            }
        )
    )


def records(config: Config) -> Iterator[BuildRecord]:
    """What each documentation build that the locators read says about its commits.

    There is one record for each repository that a build was built from.
    """
    for name in names(config):
        for repository in config.inputs[name].repositories:
            yield read(name, location_of(config, name), repository)


def read(name: str, location: Path, repository: str) -> BuildRecord:
    """What a documentation build records about one repository, or a refusal.

    :implements: SEG-SREQ-425
    """
    texts = {}
    for suffix in ("sha", "dirty"):
        path = location / f"{repository}.{suffix}"
        try:
            texts[suffix] = path.read_text(encoding="utf-8")
        except (OSError, ValueError) as cause:
            raise BuildError(
                f"the documentation build {name} does not say which commit of {repository} it "
                f"was built from: {path} cannot be read ({getattr(cause, 'strerror', cause)})"
            ) from cause
    revision = texts["sha"].strip()
    if not _COMMIT.fullmatch(revision):
        raise BuildError(
            f"the documentation build {name} does not say which commit of {repository} it was "
            f"built from: {location / f'{repository}.sha'} holds {revision!r} and no full "
            "commit hash"
        )
    changes = next((line for line in texts["dirty"].splitlines() if line.strip()), None)
    return BuildRecord(name, repository, revision, changes)


__all__ = ["BuildError", "BuildRecord", "location_of", "names", "read", "records"]
