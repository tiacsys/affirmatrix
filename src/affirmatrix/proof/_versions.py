"""The versions of the programs that judge a proof."""

from __future__ import annotations

from collections.abc import Mapping
from importlib import metadata

from affirmatrix import satisfaction


def affirmatrix_version() -> str:
    """The version of the installed affirmatrix, or ``unknown`` outside an installation.

    It is what ``affirmatrix --version`` prints. An installation from a working tree gives
    the version of its last installation, and nothing here asks git for more.
    """
    try:
        return metadata.version("affirmatrix")
    except metadata.PackageNotFoundError:
        return "unknown"


def running_versions() -> Mapping[str, str]:
    """The running version of each program that a package records, by name."""
    return {"affirmatrix": affirmatrix_version(), "clingo": satisfaction.engine_version()}


__all__ = ["affirmatrix_version", "running_versions"]
