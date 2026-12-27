"""The mark of a case whose records came from a build with uncommitted changes.

Nobody can make such a build again, so a proof over its records shows nothing
(ADR-0019). The mark is one small file in the case. It exists only while the mark
is set, so a case from clean builds holds no trace of its builds, and a sync that
changes no record changes no file.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from affirmatrix.case import _atomic
from affirmatrix.case._errors import AffirmationStoreError

FILE = "uncommitted-builds.json"


class BuildReference(Protocol):
    """What the mark says about a build: its name, its repository, and the commit it names."""

    @property
    def name(self) -> str: ...
    @property
    def repository(self) -> str: ...
    @property
    def revision(self) -> str: ...


def write(root: Path, builds: Iterable[BuildReference]) -> None:
    """Set the mark for these builds, or take it away when there is none."""
    listed = [
        {"name": one.name, "repository": one.repository, "revision": one.revision}
        for one in sorted(builds, key=lambda one: (one.name, one.repository))
    ]
    path = root / FILE
    if not listed:
        path.unlink(missing_ok=True)
        return
    text = json.dumps({"builds": listed}, indent=2, ensure_ascii=False) + "\n"
    _atomic.replace_file(path, text.encode("utf-8"))


def read(root: Path) -> tuple[str, ...]:
    """The names of the builds that the mark holds. A mark that cannot be read is refused."""
    path = root / FILE
    if not path.exists():
        return ()
    try:
        listed = json.loads(path.read_bytes())["builds"]
        return tuple(sorted({str(one["name"]) for one in listed}))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AffirmationStoreError(f"{path} cannot be read: {error}") from error
