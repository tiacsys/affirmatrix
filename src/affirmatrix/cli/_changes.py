"""What changed in each end of an affirmed edge: the verbose part of ``edge show``.

For each end, the hashes of the last review event are compared with the hashes
of the present node. An end with no differing hash is unchanged, and nothing is
read for it. For a changed end, each pair of files that holds a differing hash
gives one unified line difference: the file at the path and revision of the
review event, against the working-tree file at the path of the present anchor.

A read that fails is reported and is never a traceback. When a repository or an
old file cannot be read, the whole end is not available. When a present file
cannot be read, only its own pair is not available. No result here changes an
exit status (SEG-SREQ-366).

The text report prints the same differences of the same files once, and refers
to them for each further end. The JSON report holds them for each end.
"""

from __future__ import annotations

import difflib
import functools
import re
from collections.abc import Hashable, Mapping
from pathlib import Path
from typing import Any

from affirmatrix import drift
from affirmatrix.cli import _colour, _repository
from affirmatrix.config import Config
from affirmatrix.records import ContentAnchor

KEY = "beforeContent"

#: The number of unchanged lines that a difference shows around a change.
_CONTEXT = 3

#: The number of characters of a revision in the header of a difference.
_SHORT = 12

#: One line with its line end, or a last line that has none. Only a line feed
#: ends a line, so no other character can cut a line in two.
_LINE = re.compile(r"[^\n]*\n|[^\n]+\Z")


#: What makes two differences the same: the two files, by repository and path,
#: and the text of the difference without its two header lines.
type Differences = tuple[str, str, str, str, str]


class _Item(dict[str, object]):
    """One item of ``files``, which also knows the repositories of its two files.

    The repositories are not part of the JSON object. Two files of one path in
    two repositories are two files, so the text report needs them.
    """

    repositories: tuple[str, str]


class _NotAvailable(Exception):
    """A repository or an old file cannot be read, so an end has no differences."""


class ContentChanges:
    """The changes of the ends of the edges of one command.

    A file at one revision, and a working-tree file, are each read once. A read
    that fails is not kept.
    """

    def __init__(self, config: Config) -> None:
        self._config = config
        self._old = functools.cache(_repository.read_before_content)
        self._new = functools.cache(_repository.read_working_file)

    def entry(self, hashes: tuple[drift.HashComparison, ...], revision: str) -> dict[str, object]:
        """The entry of one end, as the JSON object.

        :implements: SEG-SREQ-111
        :implements: SEG-SREQ-365
        :implements: SEG-SREQ-366
        :implements: SEG-SREQ-384
        :implements: SEG-SREQ-385

        ``hashes`` is the comparison of the end, and ``revision`` is the one
        that the review event records for it. A hash that only one side holds
        differs, and the anchor of that side stands for both. ``files`` has one
        item for each pair of files, in the order of the hash names. It is
        ``None``, and ``error`` gives the reason, when a repository is not
        configured or cannot be read, or an old file cannot be read.
        """
        pairs: dict[tuple[str, str, str, str], tuple[ContentAnchor, ContentAnchor]] = {}
        for item in hashes:
            if item.status is drift.HashStatus.MATCHING:
                continue
            was = item.recorded or item.current
            now = item.current or item.recorded
            assert was is not None and now is not None  # one side of a hash always exists
            pairs[was.repository, was.path, now.repository, now.path] = (was, now)
        if not pairs:
            return {"revision": revision, "unchanged": True, "files": []}
        try:
            files = [self._item(was, now, revision) for was, now in pairs.values()]
        except _NotAvailable as error:
            return {"revision": revision, "unchanged": False, "files": None, "error": str(error)}
        return {"revision": revision, "unchanged": False, "files": files}

    def _item(self, was: ContentAnchor, now: ContentAnchor, revision: str) -> dict[str, object]:
        """One pair of files and its line differences.

        :implements: SEG-SREQ-386
        :implements: SEG-SREQ-387

        ``diff`` is the empty text when the two files have no line difference.
        It is ``None``, and ``error`` names the file and gives the reason, when
        the present file cannot be read.
        """
        old_repository = self._location(was.repository)
        new_repository = self._location(now.repository)
        try:
            old = self._old(old_repository, revision, Path(was.path))
        except _repository.RepositoryError as error:
            raise _NotAvailable(f"{was.repository}: {error}") from error
        item = _Item(before=was.path, after=now.path)
        item.repositories = (was.repository, now.repository)
        try:
            new = self._present(now.repository, new_repository, Path(now.path))
        except _repository.RepositoryError as error:
            item.update(diff=None, error=f"{now.path}: {error}")
        else:
            item["diff"] = _difference(old, new, was.path, now.path, revision)
        return item

    def _present(self, name: str, repository: Path, path: Path) -> bytes:
        """The present file: at the commit of an accepted build, else in the working tree."""
        commit = self._config.commits.get(name)
        if commit is None:
            return self._new(repository, path)
        return self._old(repository, commit, path)

    def _location(self, repository: str) -> Path:
        location = self._config.repository(repository)
        if location is None:
            raise _NotAvailable(f"{repository}: no repository is configured for it")
        return location


def _difference(old: bytes, new: bytes, before: str, after: str, revision: str) -> str:
    """The unified line difference of two files, or the empty text.

    Bytes that are not valid UTF-8 are shown as U+FFFD. A last line with no
    line end is followed by the marker that git uses for it.
    """
    lines = difflib.unified_diff(
        _LINE.findall(old.decode("utf-8", errors="replace")),
        _LINE.findall(new.decode("utf-8", errors="replace")),
        fromfile=f"{before} ({revision[:_SHORT]})",
        tofile=f"{after} (now)",
        n=_CONTEXT,
    )
    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines
    )


def text_lines(
    end: str, entry: Mapping[str, Any], shown: set[Hashable], colours: _colour.Colours
) -> list[str]:
    """The lines that the text report prints for one end, indented under the edge line.

    :implements: SEG-SREQ-385
    :implements: SEG-SREQ-386
    :implements: SEG-SREQ-391

    ``shown`` holds the differences that the report has already printed, and
    this function adds to it. A difference that is in it gives one line that
    refers to it. The two header lines do not count, because the affirmed
    revision can differ between two edges.
    """
    revision = entry["revision"]
    if entry.get("error"):
        return [f"  before-content @ {end} (revision {revision}): not available: {entry['error']}"]
    if entry["unchanged"]:
        return [f"  {end}: unchanged since revision {revision}"]
    lines = [f"  {end}: changed since revision {revision}"]
    for item in entry["files"]:
        if item.get("error"):
            lines.append(f"    not available: {item['error']}")
        elif not item["diff"]:
            lines.append(
                f"    {item['after']}: no line difference from {item['before']} "
                f"at revision {revision[:_SHORT]}"
            )
        else:
            body = item["diff"].split("\n", 2)[2]
            was, now = item.repositories
            differences = (was, item["before"], now, item["after"], body)
            if differences in shown:
                lines.append(f"    same differences as above: {item['after']}")
            else:
                shown.add(differences)
                lines.extend(f"    {line}" for line in _coloured(item["diff"], colours))
    return lines


def _coloured(difference: str, colours: _colour.Colours) -> list[str]:
    """The lines of a difference, with each removed and each added line in its colour.

    The first two lines are the header. A removed line can also start with ``---``, so only
    its place tells the header from it.
    """
    meanings = {"-": _colour.REMOVED, "+": _colour.ADDED}
    lines = difference.split("\n")[:-1]
    return lines[:2] + [colours.paint(meanings.get(line[:1], ""), line) for line in lines[2:]]


__all__ = ["KEY", "ContentChanges", "Differences", "text_lines"]
