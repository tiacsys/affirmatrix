"""A case of the earlier format, turned into the present one, commit by commit (ADR-0020).

The earlier format held every review event in one document, and the affirmed hash and the
state in the record of each edge. The present one holds one file for each act. An act has
no person and no time: the commit that adds its file has them. So the upgrade keeps the
commits of the history, and each new commit adds the acts of the events that the old one
added.

This module gets the files of one commit as bytes and returns those of the new commit. It
reads no repository and writes nothing. The command line reads the history.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from importlib import resources
from itertools import groupby
from typing import Any

from affirmatrix.case import _acts, _documents, _layout
from affirmatrix.case._errors import AffirmationStoreError
from affirmatrix.identity import Identifiers
from affirmatrix.records import digest_from_hex, hex_digest

#: The hash of an edge from its kind, its two ends and the named content hashes of both.
type EdgeHash = Callable[[str, str, str, Mapping[str, bytes], Mapping[str, bytes]], bytes]
type Files = Mapping[str, bytes]

_EVENTS = "/".join(_layout.FORMER_EVENTS_DOCUMENT)
_FORMER_SCHEMA = f"{_layout.SCHEMA_DIRECTORY}/{_layout.FORMER_EVENT_SCHEMA}"
#: What an event held that an affirmation does not. The hashes of the two nodes were there
#: for a short time; the affirmed hash of the edge covers both.
_DROPPED = frozenset({"id", "type", "seg:fromNodeHash", "seg:toNodeHash"})
_ROLE, _REASON = "seg:affirmingRole", "seg:reason"
_PACKAGE_DATA = resources.files("affirmatrix.case")


@dataclass(frozen=True, slots=True)
class Act:
    """One act of the new history: its hash, its bytes and the old events it holds."""

    digest: str
    payload: bytes
    events: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Commit:
    """The files of one new commit, the acts of the case at it, and those it adds."""

    files: Files
    acts: tuple[Act, ...]
    added: tuple[Act, ...]


def is_former(files: Files) -> bool:
    """Whether the files of a commit are a case of the earlier format."""
    return _EVENTS in files or _FORMER_SCHEMA in files


def upgraded(
    files: Files, before: tuple[Act, ...], *, namespace: str, edge_hash: EdgeHash
) -> Commit:
    """The files of one old commit in the present format.

    :implements: SEG-SREQ-486
    :implements: SEG-SREQ-487
    :implements: SEG-SREQ-489

    ``before`` are the acts at the commit before this one. An act stays when its events are
    still there. The events after them become new acts: one for each run of events with the
    same role and the same reason, because an act has one of each. The old format does
    not say more about which events were one run of the command. When a commit removed the
    last events, their acts go too, as the events did.
    """
    names = Identifiers(namespace)
    events = [_canonical(event) for event in _entries(files, _EVENTS)]
    acts = _kept(before, events)
    remaining = events[sum(len(act.events) for act in acts) :]
    _refuse_moved_events(before[len(acts) :], remaining)
    added = _new_acts(remaining, acts[-1].digest if acts else None, names, edge_hash)
    line = (*acts, *added)
    result = {
        path: _converted(path, content, names)
        for path, content in files.items()
        if path != _EVENTS and not path.startswith(f"{_layout.SCHEMA_DIRECTORY}/")
    }
    if any(path.startswith(f"{_layout.SCHEMA_DIRECTORY}/") for path in files):
        for source in (_PACKAGE_DATA / _layout.SCHEMA_DIRECTORY).iterdir():
            result[f"{_layout.SCHEMA_DIRECTORY}/{source.name}"] = source.read_bytes()
    for act in line:
        result[_layout.act_document_name(act.digest).as_posix()] = act.payload
    return Commit(files=result, acts=line, added=added)


def lost_affirmations(files: Files, acts: tuple[Act, ...], namespace: str) -> tuple[str, ...]:
    """The edges of an old commit whose affirmed hash is not the one of their last act.

    :implements: SEG-SREQ-490
    """
    names = Identifiers(namespace)
    affirmed = {
        (one["seg:relation"], one["seg:from"], one["seg:to"]): one["seg:edgeHash"]
        for act in acts
        for one in json.loads(act.payload)["seg:affirmations"]
    }
    return tuple(
        str(entry["id"])
        for path in sorted(files)
        if path.startswith(f"{_layout.EDGES_DIRECTORY}/")
        for entry in _entries(files, path)
        if "seg:edgeHash" in entry
        and affirmed.get(
            (entry["type"], _moved(entry["seg:from"], names), _moved(entry["seg:to"], names))
        )
        != entry["seg:edgeHash"]
    )


def _kept(before: tuple[Act, ...], events: list[str]) -> tuple[Act, ...]:
    kept: list[Act] = []
    position = 0
    for act in before:
        end = position + len(act.events)
        if tuple(events[position:end]) != act.events:
            break
        kept.append(act)
        position = end
    return tuple(kept)


def _refuse_moved_events(removed: tuple[Act, ...], events: list[str]) -> None:
    """Refuse a commit that removed an event and kept another one behind it.

    :implements: SEG-SREQ-489

    The kept event would be in a new act of this commit, and so get its author.
    """
    if Counter(text for act in removed for text in act.events) & Counter(events):
        raise AffirmationStoreError(
            f"it removes a review event from {_EVENTS} and keeps one of the same act or of a "
            "later one. The upgrade would record the kept one under another person and date"
        )


def _new_acts(
    events: list[str], previous: str | None, names: Identifiers, edge_hash: EdgeHash
) -> tuple[Act, ...]:
    acts: list[Act] = []
    parsed = [(text, json.loads(text)) for text in events]
    for (role, reason), run in groupby(parsed, key=lambda one: (one[1][_ROLE], one[1][_REASON])):
        members = list(run)
        document: dict[str, object] = {
            "type": "seg:Act",
            _ROLE: role,
            _REASON: reason,
            "seg:affirmations": [_affirmation(event, names, edge_hash) for _, event in members],
        }
        if previous is not None:
            document[_documents.PREVIOUS_ACT] = previous
        previous, payload = _acts.serialized(document)
        acts.append(Act(previous, payload, tuple(text for text, _ in members)))
    return tuple(acts)


def _affirmation(event: dict[str, Any], names: Identifiers, edge_hash: EdgeHash) -> dict[str, Any]:
    old = Identifiers()
    digest = edge_hash(
        str(event["seg:relation"]).removeprefix("seg:"),
        old.node_local_id(event["seg:from"]),
        old.node_local_id(event["seg:to"]),
        _digests(event["seg:fromContentAnchors"]),
        _digests(event["seg:toContentAnchors"]),
    )
    kept = {name: value for name, value in event.items() if name not in (_ROLE, _REASON)}
    return {
        **kept,
        "seg:from": _moved(event["seg:from"], names),
        "seg:to": _moved(event["seg:to"], names),
        "seg:edgeHash": hex_digest(digest),
    }


def _digests(anchors: Mapping[str, Any]) -> dict[str, bytes]:
    return {
        name.removeprefix("seg:"): digest_from_hex(value)
        for name, value in anchors.items()
        if isinstance(value, str)
    }


def _converted(path: str, content: bytes, names: Identifiers) -> bytes:
    """One file of the old commit. A file that the new format does not change stays as it is."""
    if path == _layout.CONTEXT_FILE:
        return (_PACKAGE_DATA / _layout.CONTEXT_FILE).read_bytes()
    is_edges = path.startswith(f"{_layout.EDGES_DIRECTORY}/")
    is_nodes = path.startswith(f"{_layout.NODES_DIRECTORY}/")
    if not (is_edges or is_nodes and names != Identifiers()):
        return content
    entries = []
    for entry in _entries({path: content}, path):
        changed = {
            name: _moved(value, names) if name in ("id", "seg:from", "seg:to") else value
            for name, value in entry.items()
            if not (is_edges and name in ("seg:linkState", "seg:edgeHash"))
        }
        entries.append(changed)
    return _documents.collection(entries, _layout.COLLECTION_CONTEXT)


def _moved(iri: str, names: Identifiers) -> str:
    """An identifier of the earlier format, which had one namespace, in the one of the case."""
    old = Identifiers().namespace
    return f"{names.namespace}{iri.removeprefix(old)}" if iri.startswith(f"{old}/") else iri


def _canonical(event: Mapping[str, object]) -> str:
    """An event as text, to compare it with one of another commit."""
    return json.dumps(
        {name: value for name, value in event.items() if name not in _DROPPED}, sort_keys=True
    )


def _entries(files: Files, path: str) -> list[dict[str, Any]]:
    if path not in files:
        return []
    try:
        return list(json.loads(files[path])["@graph"])
    except (ValueError, KeyError, TypeError) as error:
        raise AffirmationStoreError(f"{path} is not a document of a case: {error!r}") from error


__all__ = ["Act", "Commit", "EdgeHash", "is_former", "lost_affirmations", "upgraded"]
