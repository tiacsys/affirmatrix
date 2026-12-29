"""The graph noun: judge consistency, and derive every strong edge's state (SEG-SREQ-076).

``graph check`` builds one record stream and reports what the builder
knows; it reads no run bundle. ``graph status`` derives every strong edge's
state from both the recorded and the current streams, and reports the test
evidence of the declared verification runs apart, with its own counts.
"""

from __future__ import annotations

import argparse
import functools
from collections import Counter

from affirmatrix import drift, graph, taxonomy
from affirmatrix.case import AffirmationStore
from affirmatrix.cli import _colour, _comparison, _judgement, _outcome
from affirmatrix.config import Config
from affirmatrix.records import EdgeRecord, EdgeReference, LinkState, NodeRecord, RecordSource
from affirmatrix.sources import SourceError

#: The states of an edge with an end that changed since the last affirmation.
_WITH_A_CHANGED_END = frozenset({LinkState.DIRECTLY_OUTDATED, LinkState.DOUBLY_OUTDATED})

_SUSPECT_OR_BROKEN = frozenset(
    {
        LinkState.DIRECTLY_OUTDATED,
        LinkState.TRANSITIVELY_SUSPECT,
        LinkState.DOUBLY_OUTDATED,
        LinkState.BROKEN,
    }
)


def add_check_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--current", help="the producer supplying the current stream")


def add_status_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--current", help="the producer supplying the current stream")
    parser.add_argument("--revision", help="the implementation repository's revision, given as is")


def handle_check(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Report node and edge counts by kind, and the count of pending strong edges.

    :implements: SEG-SREQ-077
    :implements: SEG-SREQ-078
    :implements: SEG-SREQ-079
    :implements: SEG-SREQ-291

    Over the one stream given: ``--current`` when given, the case itself
    otherwise. The report names what it checked by its location: the root of
    the case, or the path given to ``--current``. The first line of the text
    does so, and the structured rendering carries it as ``checked``, with the
    stream's ``kind`` and its ``location``. An unbuildable stream is the
    negative verdict, and its refusal renders the builder's own message with
    no count of anything.
    """
    source = _current_or_case(args, config, store)
    try:
        built = graph.build(source)
    except (graph.GraphError, SourceError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.NEGATIVE)
    node_counts = Counter(built.node(local_id).kind for local_id in built.node_ids())
    edge_counts = Counter(edge.kind for edge in built.edges)
    strong = taxonomy.propagating_edge_kinds()
    pending = sum(
        1 for edge in built.edges if edge.state is LinkState.PENDING and edge.kind in strong
    )
    checked = (
        {"kind": "case", "location": str(store.root)}
        if args.current is None
        else {"kind": "current stream", "location": args.current}
    )
    report = {
        "checked": checked,
        "nodesByKind": dict(sorted(node_counts.items())),
        "edgesByKind": dict(sorted(edge_counts.items())),
        "pending": pending,
    }
    if args.json:
        _outcome.render_json(report)
    else:
        print(f"checked: {checked['kind']} at {checked['location']}")
        print(f"nodes by kind: {_outcome.counts_display(report['nodesByKind'])}")
        print(f"edges by kind: {_outcome.counts_display(report['edgesByKind'])}")
        print(f"pending: {pending}")
    return _outcome.exit_for(_outcome.POSITIVE)


def handle_status(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Derive every strong edge's state from both streams, and report the evidence apart.

    :implements: SEG-SREQ-080
    :implements: SEG-SREQ-081
    :implements: SEG-SREQ-082
    :implements: SEG-SREQ-083
    :implements: SEG-SREQ-112
    :implements: SEG-SREQ-137
    :implements: SEG-SREQ-138
    :implements: SEG-SREQ-208
    :implements: SEG-SREQ-210
    :implements: SEG-SREQ-231
    :implements: SEG-SREQ-380
    :implements: SEG-SREQ-422

    The rows are the strong edges. Every recorded strong edge the current
    stream no longer has is listed after them, with no state, and says whether
    it had been affirmed. The evidence section counts the test outcomes recorded at the
    current revision, those recorded at another revision, and the evidence
    edges that touch an absent node. The current revision is asked for only
    when the current stream holds a test outcome. The verdict is negative for
    a strong edge that is suspect or broken, for a vanished strong edge that
    had been affirmed, and for a dangling evidence edge. A vanished edge that
    was never affirmed, and an outcome at any revision, never turn it.

    The verbose form compares the ends of each affirmed edge with the last affirmation.
    The short form needs only the changed ends, for the colours. So it compares the edges
    whose state says that an end has changed, and only while colour is on.
    """
    try:
        runs, missing = _judgement.split_runs(args.current, config)
        current = _judgement.resolve_current(args, config, runs=runs).stream
    except _judgement.JudgementError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    try:
        derivation = drift.derive(recorded=store, current=current, earlier=store.affirmed_edges())
        built = graph.build(derivation)
    except (graph.GraphError, drift.DriftError, SourceError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    outcomes = _outcome_nodes(built)
    revision = None
    if outcomes:
        try:
            revision = _judgement.resolve_gate_revision(config, given=args.revision)
        except _judgement.JudgementError as error:
            _outcome.render_refusal(str(error), as_json=args.json)
            return _outcome.exit_for(_outcome.INDETERMINATE)
    strong = taxonomy.propagating_edge_kinds()
    strong_edges = [edge for edge in built.edges if edge.kind in strong]
    colours = _colour.of_output(as_json=args.json)
    # Read at the first affirmed edge that is compared, and then kept.
    latest_events = functools.cache(store.latest_review_events)
    rows = [
        _status_row(
            built,
            edge,
            latest_events,
            compared=args.verbose or (colours.on and edge.state in _WITH_A_CHANGED_END),
            verbose=args.verbose,
        )
        for edge in strong_edges
    ]
    vanished_rows = [
        _vanished_row(edge)
        for edge in sorted(derivation.vanished, key=lambda e: (e.from_id, e.to_id, e.kind))
        if edge.kind in strong
    ]
    rows += vanished_rows
    evidence = _evidence_counts(built, outcomes, revision)
    if args.json:
        _outcome.render_json(
            {"edges": rows, "evidence": evidence, "runsWithoutLocation": list(missing)}
        )
    else:
        _print_status(rows, colours, verbose=args.verbose)
        print(
            f"evidence: {evidence['current']} at the current revision, "
            f"{evidence['stale']} at another revision, {evidence['dangling']} dangling"
        )
        for run in missing:
            print(f"no location for the verification run {run}: its results are left out")
    not_active = {edge.state for edge in strong_edges if edge.state is not LinkState.ACTIVE}
    affirmed_gone = any(row["affirmed"] for row in vanished_rows)
    if not_active & _SUSPECT_OR_BROKEN or affirmed_gone or evidence["dangling"]:
        return _outcome.exit_for(_outcome.NEGATIVE)
    return _outcome.exit_for(_outcome.POSITIVE)


def _outcome_nodes(built: graph.Graph) -> list[NodeRecord]:
    """Every test outcome node of the built graph."""
    return [node for kind in taxonomy.evidence_node_kinds() for node in built.nodes_of_kind(kind)]


def _evidence_counts(
    built: graph.Graph, outcomes: list[NodeRecord], revision: str | None
) -> dict[str, int]:
    """Outcomes at ``revision``, outcomes at another one, and evidence edges to an absent node.

    ``revision`` is ``None`` only when ``outcomes`` is empty, so both outcome
    counts are then zero.
    """
    present = built.node_ids()
    current = sum(1 for node in outcomes if node.revision == revision)
    dangling = sum(
        1
        for edge in built.edges
        if edge.kind in taxonomy.evidence_edge_kinds()
        and (edge.from_id not in present or edge.to_id not in present)
    )
    return {"current": current, "stale": len(outcomes) - current, "dangling": dangling}


def _current_or_case(
    args: argparse.Namespace, config: Config, store: AffirmationStore
) -> RecordSource:
    if args.current is not None:
        return _judgement.resolve_current(args, config).stream
    return store


def _vanished_row(edge: EdgeRecord) -> dict[str, object]:
    """The row of a recorded edge the current stream no longer has.

    :implements: SEG-SREQ-381

    An edge was affirmed when its record carries an edge hash, whatever state
    the record names.
    """
    return {
        "from": edge.from_id,
        "to": edge.to_id,
        "kind": edge.kind,
        "affirmed": edge.edge_hash is not None,
    }


def _status_row(built, edge, latest_events, *, compared: bool, verbose: bool) -> dict[str, object]:
    row: dict[str, object] = {
        "from": edge.from_id,
        "to": edge.to_id,
        "kind": edge.kind,
        "state": edge.state.value,
    }
    affirmed = edge.edge_hash is not None and edge.state is not LinkState.BROKEN
    if compared and affirmed:
        reference = EdgeReference(kind=edge.kind, from_id=edge.from_id, to_id=edge.to_id)
        _, latest = latest_events().get(reference, (None, None))
        if latest is not None:
            comparison = drift.compare(
                reference,
                current_from=built.node(edge.from_id),
                current_to=built.node(edge.to_id),
                event=latest,
            )
            row[_comparison.KEY] = _comparison.rows(comparison, verbose=verbose)
    return row


def _print_status(
    rows: list[dict[str, object]], colours: _colour.Colours, *, verbose: bool
) -> None:
    for row in rows:
        head = _comparison.head(row, colours)
        if "state" not in row:
            affirmed = "was affirmed" if row["affirmed"] else "never affirmed"
            print(f"{head}  vanished from the current stream, {affirmed}")
            continue
        line = f"{head} ({row['state']})"
        if row["state"] == LinkState.TRANSITIVELY_SUSPECT.value:
            line = colours.paint(_colour.MATCHING, line)
        print(line)
        if verbose:
            for line in _comparison.text_lines(row, colours):
                print(line)


__all__ = [
    "add_check_arguments",
    "add_status_arguments",
    "handle_check",
    "handle_status",
]
