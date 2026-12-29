"""Replacing one file's contents, all at once or not at all.

ADR-0008 requires that an interrupted run never leave a half-written record
behind. With a per-kind collection document as the unit of atomicity, that is
one operation: write the new contents beside the target, then rename over it.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Sequence
from pathlib import Path


def replace_file(path: Path, payload: bytes) -> None:
    """Give ``path`` these bytes, atomically.

    :implements: SEG-SREQ-022

    The temporary file is created in the target's **own directory**, which is
    what makes the rename a same-filesystem operation and therefore atomic; a
    temporary file elsewhere would degrade into a copy and reintroduce exactly
    the half-written document this exists to prevent.

    The contents are flushed to the device before the rename, so a power loss
    between the two cannot leave a file that has been renamed into place but is
    still empty. On any failure the temporary file is removed, so an
    interrupted run leaves neither a partial document nor a stray file for the
    next reader to wonder about.
    """
    temporary = _staged(path, payload)
    try:
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def replace_files(payloads: Sequence[tuple[Path, bytes]], *, without: Path | None = None) -> None:
    """Give several files of one directory their bytes, in this order.

    Everything that needs space on the disk comes first: all contents are written to
    temporary files before the first file changes. So a full disk leaves every file as it was.
    Then ``without`` is deleted, if it is given, and each file gets its content with a rename.
    An error or an interruption leaves no temporary file.
    """
    staged: list[tuple[Path, Path]] = []
    try:
        for path, payload in payloads:
            staged.append((_staged(path, payload), path))
        if without is not None:
            without.unlink(missing_ok=True)
        for temporary, path in staged:
            os.replace(temporary, path)
    except BaseException:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)
        raise


def _staged(path: Path, payload: bytes) -> Path:
    """A new temporary file beside ``path`` that holds the bytes, also after a power loss."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return Path(temporary)


__all__ = ["replace_file", "replace_files"]
