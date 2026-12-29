"""The comparison of an affirmed edge with its last affirmation, hash by hash.

``edge show`` and ``graph status`` report it. The rows are the JSON form, and the text
comes from the rows, so both commands print the same lines in the same colours.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from affirmatrix import drift
from affirmatrix.cli import _colour, _outcome
from affirmatrix.graph import Graph
from affirmatrix.records import EdgeRecord, EdgeReference, LinkState, ReviewEvent

KEY = "comparison"

#: The states of an edge with an end that changed since the last affirmation. An edge in
#: another state has no changed end, so nobody has to compare it to know that.
OUTDATED = frozenset({LinkState.DIRECTLY_OUTDATED, LinkState.DOUBLY_OUTDATED})


def compare(built: Graph, edge: EdgeRecord, event: ReviewEvent) -> drift.Comparison:
    """The present ends of an affirmed edge against its last affirmation."""
    return drift.compare(
        EdgeReference(kind=edge.kind, from_id=edge.from_id, to_id=edge.to_id),
        current_from=built.node(edge.from_id),
        current_to=built.node(edge.to_id),
        event=event,
    )


def rows(comparison: drift.Comparison, *, verbose: bool) -> list[dict[str, object]]:
    """One row for each hash of the two ends, with the digests in the short or the full form."""
    return [
        {
            "endpoint": end,
            "name": item.name,
            "status": item.status.value,
            "recorded": _outcome.anchor_display(item.recorded, verbose=verbose),
            "current": _outcome.anchor_display(item.current, verbose=verbose),
        }
        for end, hashes in (("from", comparison.from_hashes), ("to", comparison.to_hashes))
        for item in hashes
    ]


def head(row: Mapping[str, object], colours: _colour.Colours) -> str:
    """An edge as text, with each changed end in its colour."""
    changed = changed_ends(_items(row))
    source, target = (
        colours.paint(_colour.CHANGED, str(row[end])) if end in changed else str(row[end])
        for end in ("from", "to")
    )
    return f"{source} --[{row['kind']}]--> {target}"


def changed_ends(items: Iterable[Mapping[str, object]]) -> set[object]:
    """Which ends of an edge changed, ``from`` or ``to``, as the rows of its comparison say.

    An end is changed when one of its hashes is. An edge without a comparison has no
    changed end: it is broken, or it has no affirmation.
    """
    return {item["endpoint"] for item in items if _meaning(item) == _colour.CHANGED}


def text_lines(row: Mapping[str, object], colours: _colour.Colours) -> list[str]:
    """The comparison lines of an edge, indented under the line of the edge."""
    lines = []
    for item in _items(row):
        recorded = item["recorded"] if item["recorded"] is not None else "—"
        current = item["current"] if item["current"] is not None else "—"
        text = f"{item['endpoint']} {item['name']}: {recorded} → {current} ({item['status']})"
        lines.append("  " + colours.paint(_meaning(item), text))
    return lines


def _meaning(item: Mapping[str, object]) -> str:
    """A hash is changed if it differs, or if only the affirmation or only the end holds it."""
    matches = item["status"] == drift.HashStatus.MATCHING.value
    return _colour.MATCHING if matches else _colour.CHANGED


def _items(row: Mapping[str, object]) -> Iterable[Mapping[str, object]]:
    items = row.get(KEY) or ()
    assert isinstance(items, Iterable)
    return items


__all__ = ["KEY", "OUTDATED", "changed_ends", "compare", "head", "rows", "text_lines"]
