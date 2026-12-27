"""The chain of the acts of a case: read, checked and put in one line (ADR-0009).

Each act is one file. Its name is the SHA-256 of its bytes, so ``sha256sum`` checks it.
An act names the act before it, and that name is part of its bytes. A changed or a
removed act is then visible in every later one.

This module reads files and calculates. It runs no git, so it does not know which act
is published. The command line tells it which acts can be put behind the others.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path

from affirmatrix._hashing import content_hash
from affirmatrix.case import _documents, _layout, _validation
from affirmatrix.case._errors import AffirmationStoreError, ForkedChainError
from affirmatrix.records import hex_digest

_DIGEST = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class Rechained:
    """One act that gets another act before it: its old hash, its new hash, its new bytes."""

    old: str
    new: str
    payload: bytes


def serialized(document: Mapping[str, object]) -> tuple[str, bytes]:
    """The hash of an act, which identifies it, and the bytes that have this hash.

    :implements: SEG-SREQ-456
    """
    payload = _documents.serialized(document, _layout.COLLECTION_CONTEXT)
    return hex_digest(content_hash(payload)), payload


def load(root: Path, schemas: _validation.SchemaSet) -> dict[str, _documents.Entry]:
    """Every act of the case by its hash, each one checked, in no order.

    :implements: SEG-SREQ-458
    """
    directory = _layout.resolved_under(root, _layout.ACTS_DIRECTORY)
    acts: dict[str, _documents.Entry] = {}
    for path in sorted(directory.iterdir()) if directory.is_dir() else ():
        digest = path.name.removesuffix(_layout.DOCUMENT_SUFFIX)
        if path.suffix != _layout.DOCUMENT_SUFFIX or not _DIGEST.fullmatch(digest):
            raise AffirmationStoreError(
                f"{path} is not an act: its name is not a hash with {_layout.DOCUMENT_SUFFIX}"
            )
        found = hex_digest(content_hash(path.read_bytes()))
        if found != digest:
            raise AffirmationStoreError(
                f"the act {path} was changed: its bytes have the hash {found}, which is not "
                "its name"
            )
        document = _documents.read_document(path)
        _validation.validate_entry(schemas, document, _layout.ACT_SCHEMA, str(path))
        acts[digest] = document
    return acts


def chain(acts: Mapping[str, _documents.Entry]) -> tuple[str, ...]:
    """The hashes of the acts from the first to the last one, or a refusal.

    :implements: SEG-SREQ-459
    :implements: SEG-SREQ-460

    An act that names an act which is not there, and two acts that name the same one,
    are refused. Without these two there is exactly one line, because an act can name
    only an act that existed before it.
    """
    after: dict[str | None, str] = {}
    for digest in sorted(acts):
        previous = _previous(acts[digest])
        if previous is not None and previous not in acts:
            raise AffirmationStoreError(
                f"the act {digest} names {previous} as the act before it, and the case does "
                "not hold that act"
            )
        if previous in after:
            raise ForkedChainError(after[previous], digest, previous)
        after[previous] = digest
    line: list[str] = []
    following = after.get(None)
    while following is not None:
        line.append(following)
        following = after.get(following)
    return tuple(line)


def rechained(acts: Mapping[str, _documents.Entry], own: Collection[str]) -> tuple[Rechained, ...]:
    """The acts of ``own`` that have to change so that they stand behind all others.

    :implements: SEG-SREQ-463

    The other acts must be one chain. The acts of ``own`` keep their order. An act that
    already stands in the right place does not change, and neither do its bytes.
    """
    line = chain({digest: act for digest, act in acts.items() if digest not in own})
    last = line[-1] if line else None
    changed: list[Rechained] = []
    for digest in _in_order(acts, own):
        if _previous(acts[digest]) == last:
            last = digest
            continue
        document = {k: v for k, v in acts[digest].items() if k != _documents.PREVIOUS_ACT}
        if last is not None:
            document[_documents.PREVIOUS_ACT] = last
        last, payload = serialized(document)
        changed.append(Rechained(digest, last, payload))
    return tuple(changed)


def _in_order(acts: Mapping[str, _documents.Entry], own: Collection[str]) -> list[str]:
    """The acts of ``own``, each one behind the act of ``own`` that it names."""
    ordered: list[str] = []
    waiting = sorted(own)
    while waiting:
        ready = [digest for digest in waiting if _previous(acts[digest]) not in waiting]
        ordered += ready
        waiting = [digest for digest in waiting if digest not in ready]
    return ordered


def _previous(act: Mapping[str, object]) -> str | None:
    named = act.get(_documents.PREVIOUS_ACT)
    return None if named is None else str(named)


__all__ = ["Rechained", "chain", "load", "rechained", "serialized"]
