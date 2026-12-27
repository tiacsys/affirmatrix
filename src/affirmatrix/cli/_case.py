"""The case noun: create, inspect, sync, refresh the schema copy of, and trim a case (SEG-SREQ-069).

Five verbs, one write root: ``init`` creates the layout and schema set
without altering an existing one; ``check`` reports five judgements about
what is there; ``sync`` writes the derived stream a producer and the case
together imply; ``refresh`` rewrites the case's schema copy from the packaged
schemas and names what differed; ``remove`` trims exactly what its selector
names.
"""

from __future__ import annotations

import argparse

from affirmatrix import drift, graph, taxonomy
from affirmatrix.case import AffirmationStore, AffirmationStoreError
from affirmatrix.cli import (
    _builds,
    _extraction,
    _judgement,
    _outcome,
    _selector,
    _sync_summary,
)
from affirmatrix.config import Config, ConfigError, checked_namespace
from affirmatrix.records import EdgeRecord, NodeRecord
from affirmatrix.sources import SourceError

#: No source supplies a waiver node, so its absence from a stream says nothing.
_WAIVER = "Waiver"


def add_check_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--current", help="the producer supplying the current stream")


def add_sync_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--current", help="the producer supplying the current stream")


def add_remove_arguments(parser: argparse.ArgumentParser) -> None:
    _selector.add_selector_arguments(parser)


def add_init_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--namespace",
        metavar="IRI",
        help="the address that the identifiers of the case start with; required for a new case",
    )


def handle_init(args: argparse.Namespace, config: Config | None, store: AffirmationStore) -> int:
    """Create a case's layout, schema set and project layer, unaltered if already there.

    :implements: SEG-SREQ-070
    :implements: SEG-SREQ-412
    :implements: SEG-SREQ-414

    A case that has a configuration keeps it. Another namespace than the one it
    states is refused, because the records of the case carry the old one.
    """
    if config is None:
        if args.namespace is None:
            raise _judgement.JudgementError(
                f"{store.root} has no configuration yet, and a new case needs a namespace: "
                "give --namespace IRI, such as https://example.org/water-heater/"
            )
        try:
            store = AffirmationStore(root=store.root, namespace=checked_namespace(args.namespace))
        except ConfigError as error:
            raise _judgement.JudgementError(str(error)) from error
    elif args.namespace not in (None, config.namespace):
        raise _judgement.JudgementError(
            f"the case at {store.root} has the namespace {config.namespace}, and its records "
            f"carry it; it cannot become {args.namespace}"
        )
    store.initialize()
    print(f"case initialized at {store.root}")
    return _outcome.exit_for(_outcome.POSITIVE)


def handle_check(args: argparse.Namespace, config: Config | None, store: AffirmationStore) -> int:
    """Report the case's five judgements.

    :implements: SEG-SREQ-071
    :implements: SEG-SREQ-290

    Layout and schema set are read whether or not the case is otherwise
    readable; record counts default to zero for a case that is not yet
    self-describing rather than propagating that refusal, since a fresh
    root reporting zero of everything is itself the honest report. A producer
    that cannot be read is reported with the reason the library gave, as
    ``producerReason`` in the structured rendering (``null`` when the
    producer is readable) and as a line of its own in the text.
    """
    layout = sorted(store.layout())
    missing_schemas = sorted(store.missing_schemas())
    counts = _record_counts(store)
    producer_reason = _producer_unreadable_reason(args, config, store)
    producer_readable = producer_reason is None
    report = {
        "layout": layout,
        "missingSchemas": missing_schemas,
        "recordCounts": counts,
        "configuration": _sync_summary.configuration(store.root) or None,
        "producerReadable": producer_readable,
        "producerReason": producer_reason,
    }
    if args.json:
        _outcome.render_json(report)
    else:
        print(f"layout: {', '.join(layout) or '(none)'}")
        print(f"missing schemas: {', '.join(missing_schemas) or '(none)'}")
        shown = {
            "nodes": counts["nodes"],
            "edges": counts["edges"],
            "review events": counts["reviewEvents"],
        }
        print(f"record counts: {_outcome.counts_display(shown)}")
        print(f"configuration: {report['configuration'] or '(none)'}")
        print(f"producer readable: {producer_readable}")
        if producer_reason is not None:
            print(f"producer reason: {producer_reason}")
    healthy = not missing_schemas and producer_readable
    return _outcome.exit_for(_outcome.POSITIVE if healthy else _outcome.NEGATIVE)


def handle_sync(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Write the derived stream of case sync, then remove what the case must not keep.

    :implements: SEG-SREQ-072
    :implements: SEG-SREQ-073
    :implements: SEG-SREQ-074
    :implements: SEG-SREQ-136
    :implements: SEG-SREQ-212
    :implements: SEG-SREQ-228
    :implements: SEG-SREQ-382
    :implements: SEG-SREQ-383
    :implements: SEG-SREQ-398
    :implements: SEG-SREQ-432
    :implements: SEG-SREQ-433

    A current stream that cannot be built, and a record of it that the case
    refuses, stop the sync before any write, exit 2. The case stores no test
    evidence, so the stream's test outcomes and evidence edges are left out of
    what is written. After the write, the sync removes every test outcome node
    and evidence edge the case still holds, every vanished strong edge and
    every node that is absent from the current stream, waiver nodes excepted.
    It names each removal, and for a strong edge whether it had been affirmed.
    A vanished edge of another kind is reported and kept. Review events are
    not touched.

    Each node record is written with its extraction revisions, by the rule of
    :mod:`affirmatrix.cli._extraction`, compared with the node records the
    case holds before this write. One line names each repository that has node
    records written without a revision.

    When a documentation build was made with uncommitted changes, the sync warns and
    the case keeps the name of the build. The name is written before the records and
    taken away after a sync without such a build, so a stopped sync never leaves
    records of such a build without the name.

    The output ends with the summary of :mod:`affirmatrix.cli._sync_summary`,
    after every record it names as removed. A refused sync prints none of it.
    """
    try:
        current = _judgement.resolve_current(args, config)
    except _judgement.JudgementError as error:
        return _outcome.exit_for(_report_refusal(str(error), _outcome.INDETERMINATE))
    try:
        derivation = drift.derive(recorded=store, current=current.stream)
    except (graph.GraphError, drift.DriftError, SourceError) as error:
        return _outcome.exit_for(_report_refusal(str(error), _outcome.INDETERMINATE))
    evidence_nodes = taxonomy.evidence_node_kinds()
    evidence_edges = taxonomy.evidence_edge_kinds()
    recorded_nodes = list(store.nodes())
    recorded_edges = list(store.edges())
    held = {node.local_id: node for node in recorded_nodes}
    current_ids = {node.local_id for node in derivation.nodes()}
    strong = taxonomy.propagating_edge_kinds()
    vanished = sorted(derivation.vanished, key=lambda e: (e.from_id, e.to_id, e.kind))
    doomed_nodes = [
        node
        for node in held.values()
        if node.kind in evidence_nodes
        or (node.local_id not in current_ids and node.kind != _WAIVER)
    ]
    doomed_edges = [edge for edge in recorded_edges if edge.kind in evidence_edges]
    doomed_edges += [edge for edge in vanished if edge.kind in strong]
    stamped = _extraction.stamp(
        (node for node in derivation.nodes() if node.kind not in evidence_nodes),
        held,
        current.config,
    )
    written_edges = [edge for edge in derivation.edges() if edge.kind not in evidence_edges]
    summary = _sync_summary.summarize(
        recorded_nodes=recorded_nodes,
        recorded_edges=recorded_edges,
        written_nodes=stamped.nodes,
        written_edges=written_edges,
        removed_nodes=doomed_nodes,
        removed_edges=doomed_edges,
    )
    uncommitted = [build for build in current.builds if not build.clean]
    if uncommitted:
        store.record_uncommitted_builds(uncommitted)
    store.write_records(stamped.nodes, written_edges, demote=())
    _extraction.report(stamped.missing)
    for edge in vanished:
        if edge.kind not in strong | evidence_edges:
            print(f"vanished: {edge.from_id} -> {edge.to_id} ({edge.kind})")
    _remove_records(store, doomed_nodes, doomed_edges)
    if not uncommitted:
        store.record_uncommitted_builds(())
    for build in uncommitted:
        print(
            f"warning: {_builds.uncommitted(build)}; proof generate refuses this case until a "
            "sync from a build without uncommitted changes"
        )
    for line in _sync_summary.text_lines(summary, args, store.root):
        print(line)
    return _outcome.exit_for(_outcome.POSITIVE)


def _remove_records(
    store: AffirmationStore, nodes: list[NodeRecord], edges: list[EdgeRecord]
) -> None:
    """Remove records the case held before the sync, edges first, and name each.

    What is removed was read, and so checked against the case's schemas,
    before the sync wrote anything. A kind with no such record is not touched,
    so a case with nothing to remove is left byte for byte as it is.
    """
    for kind in sorted({edge.kind for edge in edges}):
        store.remove_edges(
            kind, [(edge.from_id, edge.to_id) for edge in edges if edge.kind == kind]
        )
    for kind in sorted({node.kind for node in nodes}):
        store.remove_nodes(kind, [node.local_id for node in nodes if node.kind == kind])
    strong = taxonomy.propagating_edge_kinds()
    for edge in edges:
        line = f"removed: {edge.from_id} -> {edge.to_id} ({edge.kind})"
        if edge.kind in strong:
            line += ", was affirmed" if edge.edge_hash is not None else ", never affirmed"
        print(line)
    for node in nodes:
        print(f"removed: {node.local_id} ({node.kind})")


def handle_refresh(args: argparse.Namespace, config: Config | None, store: AffirmationStore) -> int:
    """Rewrite the case's schema copy from the packaged schemas, and say what differed.

    :implements: SEG-SREQ-141

    A refresh that changed something is a store act done, not a negative
    verdict, so both outcomes exit 0; the working tree shows the operator what
    to commit. A root that is not a case is a request it could not judge.
    """
    try:
        refreshed = store.refresh_schemas()
    except AffirmationStoreError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    if args.json:
        _outcome.render_json({"refreshed": list(refreshed)})
    else:
        for name in refreshed:
            print(f"refreshed: {name}")
        if not refreshed:
            print("schema copy up to date")
    return _outcome.exit_for(_outcome.POSITIVE)


def handle_remove(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Remove only the edge records the selector names.

    :implements: SEG-SREQ-075
    :implements: SEG-SREQ-103

    The selector's grammar is edge-shaped (SEG-SREQ-099): this pass removes
    matched edges only. Addressing a node record by the same grammar is
    unspecified by the requirements — SEG-SREQ-075 names both node and edge
    records, but no selector field addresses a node on its own — so it is
    left out rather than inventing a form the requirements do not describe.
    """
    selector = _selector.selector_from_args(args)
    try:
        built = graph.build(store)
    except graph.GraphError as error:
        return _outcome.exit_for(_report_refusal(str(error), _outcome.INDETERMINATE))
    matched = _selector.select(store.edges(), selector, built)
    if not matched:
        return _outcome.exit_for(
            _report_refusal("the selector matched no edge", _outcome.INDETERMINATE)
        )
    for kind in {edge.kind for edge in matched}:
        store.remove_edges(
            kind, [(edge.from_id, edge.to_id) for edge in matched if edge.kind == kind]
        )
    for edge in matched:
        print(f"removed: {edge.from_id} -> {edge.to_id} ({edge.kind})")
    return _outcome.exit_for(_outcome.POSITIVE)


def _record_counts(store: AffirmationStore) -> dict[str, int]:
    try:
        return {
            "nodes": sum(1 for _ in store.nodes()),
            "edges": sum(1 for _ in store.edges()),
            "reviewEvents": sum(1 for _ in store.review_events()),
        }
    except AffirmationStoreError:
        return {"nodes": 0, "edges": 0, "reviewEvents": 0}


def _producer_unreadable_reason(
    args: argparse.Namespace, config: Config | None, store: AffirmationStore
) -> str | None:
    """The reason the producer cannot be read, in the library's own words, or ``None``."""
    if config is None:
        return f"{store.root} has no configuration ('affirmatrix case init --namespace IRI')"
    try:
        list(_judgement.resolve_current(args, config).stream.nodes())
    except (_judgement.JudgementError, SourceError) as error:
        return str(error)
    return None


def _report_refusal(message: str, status: int) -> int:
    _outcome.render_refusal(message, as_json=False)
    return status


__all__ = [
    "add_check_arguments",
    "add_init_arguments",
    "add_remove_arguments",
    "add_sync_arguments",
    "handle_check",
    "handle_init",
    "handle_refresh",
    "handle_remove",
    "handle_sync",
]
