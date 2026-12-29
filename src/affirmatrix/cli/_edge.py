"""The edge noun: inspect a selection, and affirm it (SEG-SREQ-084).

``edge show`` renders the per-hash comparison. With ``--verbose``, for an
affirmed edge it also renders what changed in each end
(:mod:`affirmatrix.cli._changes`), and for an edge that is not affirmed the
current content of both ends (:mod:`affirmatrix.cli._content`). For every edge
that has a last affirmation it also gives the role and the reason of that
affirmation, and says who recorded it, as the history of the case says
(:mod:`affirmatrix.cli._provenance`). ``edge affirm``
records an affirmation over every affirmable member of a selection. ``edge show
--needs-affirmation`` shows those members only, grouped by their source. ``edge show
--tree`` prints the selection as a tree (:mod:`affirmatrix.cli._tree`).
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import shlex
import sys
from collections.abc import Hashable, Mapping, Sequence
from pathlib import PurePosixPath

from affirmatrix import affirmation, drift, graph, taxonomy
from affirmatrix.case import AffirmationStore
from affirmatrix.cli import (
    _builds,
    _changes,
    _colour,
    _comparison,
    _content,
    _extraction,
    _judgement,
    _outcome,
    _provenance,
    _selector,
    _tree,
)
from affirmatrix.config import Config
from affirmatrix.records import (
    EdgeRecord,
    EdgeReference,
    LinkState,
    RecordSource,
    ReviewEvent,
    TitleSource,
    Withdrawal,
)
from affirmatrix.sources import SourceError

_RE_AFFIRMATION_TAGS = {
    LinkState.PENDING: "needs affirmation",
    LinkState.DIRECTLY_OUTDATED: "needs re-affirmation",
    LinkState.DOUBLY_OUTDATED: "needs re-affirmation",
}

_STATE_REASONS = {
    LinkState.ACTIVE: "it is active — nothing to affirm",
    LinkState.TRANSITIVELY_SUSPECT: "it clears by recomputation, not by a new affirmation",
    LinkState.BROKEN: "an endpoint is missing from the current records",
}

_NOTHING_WAITS = "no link needs an affirmation"

#: The indentation of the further lines of a reason, deeper than each line about a judgement.
_REASON_INDENT = " " * 8


def add_show_arguments(parser: argparse.ArgumentParser) -> None:
    """Register ``edge show``'s own arguments.

    ``--needs-affirmation`` and ``--tree`` are not fields of the selection
    grammar, so no other verb has them.
    """
    _selector.add_selector_arguments(parser)
    parser.add_argument("--current", help="the producer supplying the current stream")
    parser.add_argument(
        "--needs-affirmation",
        action="store_true",
        help="show only the selected links that edge affirm can affirm, grouped by their source; "
        "with --tree, also the links on the way to them",
    )
    parser.add_argument(
        "--tree",
        action="store_true",
        help="show the selected links as a tree, with one line for each link",
    )


def add_affirm_arguments(parser: argparse.ArgumentParser) -> None:
    """Register ``edge affirm``'s own arguments.

    :implements: SEG-SREQ-106

    ``--role``/``--reason`` are both ``required=True`` — including when the
    reason is empty, which ``required`` still accepts as a given value —
    so neither is ever silently defaulted.
    """
    _selector.add_selector_arguments(parser)
    parser.add_argument("--current", help="the producer supplying the current stream")
    parser.add_argument("--role", required=True, help="the capacity the affirmation is made in")
    parser.add_argument("--reason", required=True, help="the justification, may be empty")
    parser.add_argument(
        "--revision",
        help="the commit to record for every endpoint: a full hash, or its first digits",
    )


def add_withdraw_arguments(parser: argparse.ArgumentParser) -> None:
    """Register ``edge withdraw``'s own arguments."""
    _selector.add_selector_arguments(parser)
    parser.add_argument("--role", required=True, help="the capacity the withdrawal is made in")
    parser.add_argument("--reason", required=True, help="why the affirmation does not hold")


def handle_show(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Render the per-hash comparison and, when asked, what changed in each end.

    :implements: SEG-SREQ-085
    :implements: SEG-SREQ-103
    :implements: SEG-SREQ-293
    :implements: SEG-SREQ-303
    :implements: SEG-SREQ-388
    :implements: SEG-SREQ-389
    :implements: SEG-SREQ-392
    :implements: SEG-SREQ-482
    :implements: SEG-SREQ-560
    :implements: SEG-SREQ-580

    With ``--tree`` the links are printed as a tree, and none of what follows is read
    (:func:`_print_tree`).

    With ``--needs-affirmation`` the selection is narrowed to its affirmable
    edges before anything is read about them.

    Every row whose edge has a last affirmation also carries the role, the
    reason and the provenance of that affirmation, whatever the state of the
    edge. The review events are read once, and the history of the case is
    searched once for the whole selection. A file is read once. What the history
    holds, and what the content repositories give, never change the exit status.
    """
    if args.tree and (args.verbose or args.json):
        # A refusal of both options at one time names them both.
        other = " and ".join(
            option
            for option, given in (("--verbose", args.verbose), ("--json", args.json))
            if given
        )
        _outcome.render_refusal(
            f"--tree cannot be given together with {other}: the tree has one line for each link",
            as_json=args.json,
        )
        return _outcome.exit_for(_outcome.INDETERMINATE)
    built, current, error_status = _build(args, config, store)
    if built is None:
        return error_status
    config = current.config
    selector = _selector.selector_from_args(args)
    matched = _selector.select(built.edges, selector, built)
    if not matched:
        _outcome.render_refusal("the selector matched no edge", as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    if args.tree:
        return _print_tree(built, matched, current.stream, store, only=args.needs_affirmation)
    if args.needs_affirmation:
        matched = [edge for edge in matched if affirmation.affirmable(edge.state, edge.kind)]
        if not matched and not args.json:
            print(_NOTHING_WAITS)
            return _outcome.exit_for(_outcome.POSITIVE)
    latest = store.latest_review_events()
    withdrawn = store.withdrawn_edges()
    references = [EdgeReference(edge.kind, edge.from_id, edge.to_id) for edge in matched]
    acts = {found[one][0] for found in (latest, withdrawn) for one in references if one in found}
    paths = {act: store.act_path(act) for act in acts}
    history = _provenance.CaseHistory(store.root, paths.values())
    changes = _changes.ContentChanges(config)
    contents = _content.CurrentContent(built, current.stream)
    rows = [
        _shown(
            built, edge, history, paths, latest, withdrawn, changes, contents, verbose=args.verbose
        )
        for edge in matched
    ]
    colours = _colour.of_output(as_json=args.json)
    if args.json:
        _outcome.render_json({"edges": rows})
    elif args.needs_affirmation:
        _print_groups(rows, selector, colours)
    else:
        _print_shown(rows, set(), colours)
    return _outcome.exit_for(_outcome.POSITIVE)


def _print_tree(
    built: graph.Graph,
    edges: Sequence[EdgeRecord],
    current: RecordSource,
    store: AffirmationStore,
    *,
    only: bool,
) -> int:
    """Print the edges as a tree. ``only`` leaves out what leads to no edge to affirm.

    :implements: SEG-SREQ-389
    :implements: SEG-SREQ-570

    The history of the case and the content of the nodes are not in the tree, so they are
    not read. The review events are read only if an edge has a changed end.
    """
    latest = functools.cache(store.latest_review_events)

    def link(edge: EdgeRecord) -> _tree.Link:
        changed: set[object] = set()
        if edge.state in _comparison.OUTDATED:
            _, event = latest().get(_edge_reference(edge), (None, None))
            if event is not None:
                compared = _comparison.compare(built, edge, event)
                changed = _comparison.changed_ends(_comparison.rows(compared, verbose=False))
        return _tree.Link(
            source=edge.from_id,
            target=edge.to_id,
            kind=edge.kind,
            state=edge.state.value,
            changed=tuple(
                item for end, item in (("from", edge.from_id), ("to", edge.to_id)) if end in changed
            ),
            waits=affirmation.affirmable(edge.state, edge.kind),
        )

    links = [link(edge) for edge in edges]
    if only:
        links = _tree.with_the_way(links)
        if not links:
            print(_NOTHING_WAITS)
            return _outcome.exit_for(_outcome.POSITIVE)
    title = current.title if isinstance(current, TitleSource) else lambda _: None
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    for line in _tree.text_lines(links, title, _colour.of_output(as_json=False), encoding):
        print(line)
    return _outcome.exit_for(_outcome.POSITIVE)


def handle_affirm(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Record an affirmation over every affirmable member of a selection.

    :implements: SEG-SREQ-086
    :implements: SEG-SREQ-087
    :implements: SEG-SREQ-088
    :implements: SEG-SREQ-103
    :implements: SEG-SREQ-104
    :implements: SEG-SREQ-364
    :implements: SEG-SREQ-465

    Two kinds of "cannot" are kept apart. The role is one input for the
    whole invocation, checked once before any edge is even looked at; a
    revision that cannot be resolved for an affirmable edge's endpoint is
    the same kind of failure, one this invocation cannot proceed past —
    either refuses the whole request (exit 2), nothing written, before the
    recorder is asked to compose anything. Only the recorder's own
    signposts — :func:`~affirmatrix.affirmation.affirmable` finding a state
    or kind it cannot resolve, :class:`~affirmatrix.affirmation.AffirmationError`
    from :func:`~affirmatrix.affirmation.compose` itself — land in the
    per-edge "not affirmed" list the 0/1 verdict (SEG-SREQ-087/088) reads.

    The endpoint node records are written with their extraction revisions, by
    the rule of :mod:`affirmatrix.cli._extraction`. A revision given with
    ``--revision`` goes into the review event only, never into a node record.
    After the affirmed lines, one line names each repository that has node
    records written without a revision.

    A documentation build that was made with uncommitted changes gives no revision
    either, so without ``--revision`` it refuses the request (SEG-SREQ-435).

    Node records, edge records and the act go to the store in one write.
    So a record that the store refuses keeps all of them out.
    """
    selector = _selector.selector_from_args(args)
    if selector.is_empty():
        _outcome.render_refusal("edge affirm requires an explicit selector", as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    built, current, error_status = _build(args, config, store)
    if built is None:
        return error_status
    config = current.config
    if args.revision is None:
        try:
            _builds.refuse_uncommitted(current.builds)
        except SourceError as error:
            _outcome.render_refusal(
                f"{error}; a revision must be given explicitly (--revision)", as_json=args.json
            )
            return _outcome.exit_for(_outcome.INDETERMINATE)
    matched = _selector.select(built.edges, selector, built)
    if not matched:
        _outcome.render_refusal("the selector matched no edge", as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)
    try:
        _judgement.check_role(args.role, config)
    except _judgement.JudgementError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)

    not_affirmed: list[dict[str, str]] = [
        {"edge": _label(edge), "reason": _state_reason(edge)}
        for edge in matched
        if not affirmation.affirmable(edge.state, edge.kind)
    ]
    affirmable_edges = [edge for edge in matched if affirmation.affirmable(edge.state, edge.kind)]

    composed: list[affirmation.Affirmation] = []
    for edge in affirmable_edges:
        from_node = built.node(edge.from_id)
        to_node = built.node(edge.to_id)
        try:
            from_revision = _judgement.resolve_revision(
                from_node, config=config, given=args.revision, label=edge.from_id
            )
            to_revision = _judgement.resolve_revision(
                to_node, config=config, given=args.revision, label=edge.to_id
            )
        except _judgement.JudgementError as error:
            _outcome.render_refusal(str(error), as_json=args.json)
            return _outcome.exit_for(_outcome.INDETERMINATE)
        try:
            affirmed = affirmation.compose(
                edge,
                from_node=from_node,
                to_node=to_node,
                role=args.role,
                reason=args.reason,
                from_source_revision=from_revision,
                to_source_revision=to_revision,
            )
        except affirmation.AffirmationError as error:
            not_affirmed.append({"edge": _label(edge), "reason": str(error)})
            continue
        composed.append(affirmed)

    act: str | None = None
    missing: Mapping[str, int] = {}
    if composed:
        endpoint_nodes = {}
        for one in composed:
            endpoint_nodes[one.event.from_id] = built.node(one.event.from_id)
            endpoint_nodes[one.event.to_id] = built.node(one.event.to_id)
        held = {node.local_id: node for node in store.nodes()}
        stamped = _extraction.stamp(endpoint_nodes.values(), held, config)
        missing = stamped.missing
        act = store.write_records(
            stamped.nodes,
            [one.edge for one in composed],
            events=[one.event for one in composed],
        )

    report = {
        "act": act,
        "affirmed": [_label(one.edge) for one in composed],
        "notAffirmed": not_affirmed,
    }
    if args.json:
        _outcome.render_json(report)
    else:
        for one in composed:
            print(f"affirmed: {_label(one.edge)}")
        if act is not None:
            print(f"act: {store.act_path(act)}")
        _extraction.report(missing)
        for entry in not_affirmed:
            print(f"not affirmed: {entry['edge']} ({entry['reason']})")
    return _outcome.exit_for(_outcome.POSITIVE if composed else _outcome.NEGATIVE)


def handle_withdraw(args: argparse.Namespace, config: Config, store: AffirmationStore) -> int:
    """Take back the affirmation of every selected edge that has one.

    :implements: SEG-SREQ-104
    :implements: SEG-SREQ-479
    :implements: SEG-SREQ-480
    :implements: SEG-SREQ-481
    :implements: SEG-SREQ-483

    The verb reads the case and no source: an affirmation can be wrong when its edge has
    left the sources, and also when today's build cannot be read. The selection is over
    the edges that the case holds and the affirmed edges that it lost.
    """
    selector = _selector.selector_from_args(args)

    def refuse(reason: str) -> int:
        _outcome.render_refusal(reason, as_json=args.json)
        return _outcome.exit_for(_outcome.INDETERMINATE)

    if selector.is_empty():
        return refuse("edge withdraw requires an explicit selector")
    if not args.reason.strip():
        return refuse("a withdrawal needs a reason: say why the affirmation does not hold")
    try:
        _judgement.check_role(args.role, config)
        built = graph.build(store)
    except (_judgement.JudgementError, graph.GraphError) as error:
        return refuse(str(error))
    affirmed = {_edge_reference(edge): edge for edge in store.affirmed_edges()}
    known = {_edge_reference(edge): edge for edge in store.edges()} | affirmed
    matched = _selector.select(known.values(), selector, built)
    if not matched:
        return refuse("the selector matched no edge")
    withdrawals = [
        Withdrawal(
            from_id=edge.from_id,
            to_id=edge.to_id,
            kind=edge.kind,
            role=args.role,
            reason=args.reason,
            edge_hash=edge.edge_hash,
        )
        for edge in matched
        if edge.edge_hash is not None
    ]
    others = [_label(edge) for edge in matched if edge.edge_hash is None]
    act = store.withdraw(withdrawals) if withdrawals else None
    for one in withdrawals:
        print(f"withdrawn: {_label(one)}")
    if act is not None:
        print(f"act: {store.act_path(act)}")
    for label in others:
        print(f"not withdrawn: {label} (it has no affirmation to take back)")
    return _outcome.exit_for(_outcome.POSITIVE if withdrawals else _outcome.NEGATIVE)


def _edge_reference(edge: EdgeRecord) -> EdgeReference:
    return EdgeReference(kind=edge.kind, from_id=edge.from_id, to_id=edge.to_id)


def _build(args: argparse.Namespace, config: Config, store: AffirmationStore):
    """The built graph and the current stream, or ``(None, None, exit_status)`` on refusal."""
    try:
        current = _judgement.resolve_current(args, config)
    except _judgement.JudgementError as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return None, None, _outcome.exit_for(_outcome.INDETERMINATE)
    try:
        derivation = drift.derive(
            recorded=store, current=current.stream, earlier=store.affirmed_edges()
        )
        built = graph.build(derivation)
    except (graph.GraphError, drift.DriftError, SourceError) as error:
        _outcome.render_refusal(str(error), as_json=args.json)
        return None, None, _outcome.exit_for(_outcome.INDETERMINATE)
    return built, current, None


def _label(edge) -> str:
    return f"{edge.from_id} -> {edge.to_id} ({edge.kind})"


def _state_reason(edge) -> str:
    if edge.kind not in taxonomy.propagating_edge_kinds():
        return "an evidence edge is resolved by re-execution, not by a judgement"
    return _STATE_REASONS.get(edge.state, "not affirmable")


def _shown(
    built,
    edge,
    history: _provenance.CaseHistory,
    act_paths: Mapping[str, PurePosixPath],
    latest_events: Mapping[EdgeReference, tuple[str, ReviewEvent]],
    withdrawn: Mapping[EdgeReference, tuple[str, Withdrawal]],
    changes: _changes.ContentChanges,
    contents: _content.CurrentContent,
    *,
    verbose: bool,
) -> dict:
    row: dict[str, object] = {
        "from": edge.from_id,
        "to": edge.to_id,
        "kind": edge.kind,
        "state": edge.state.value,
    }
    if edge.kind in taxonomy.propagating_edge_kinds():
        tag = _RE_AFFIRMATION_TAGS.get(edge.state)
        if tag:
            row["tag"] = tag
    reference = EdgeReference(kind=edge.kind, from_id=edge.from_id, to_id=edge.to_id)
    act, latest = latest_events.get(reference, (None, None))
    if act is not None:
        row["act"] = act
        row["role"] = latest.role
        row["reason"] = latest.reason
        row[_provenance.KEY] = history.provenance(act_paths[act])
    if reference in withdrawn:
        taken_back, withdrawal = withdrawn[reference]
        row["withdrawal"] = {
            "act": taken_back,
            "role": withdrawal.role,
            "reason": withdrawal.reason,
            _provenance.KEY: history.provenance(act_paths[taken_back]),
        }
    # A pending edge can have an old event, which a later act has taken back.
    if verbose and (latest is None or edge.state is LinkState.PENDING):
        row[_content.KEY] = {
            "from": contents.entry(edge.from_id),
            "to": contents.entry(edge.to_id),
        }
    if edge.edge_hash is not None and edge.state is not LinkState.BROKEN:
        if latest is not None:
            comparison = _comparison.compare(built, edge, latest)
            row[_comparison.KEY] = _comparison.rows(comparison, verbose=verbose)
            if verbose:
                row[_changes.KEY] = {
                    "from": changes.entry(comparison.from_hashes, latest.from_source_revision),
                    "to": changes.entry(comparison.to_hashes, latest.to_source_revision),
                }
    return row


def _print_groups(
    rows: list[dict[str, object]], selector: _selector.Selector, colours: _colour.Colours
) -> None:
    """The rows by their source, each group under the selection that shows its edges.

    :implements: SEG-SREQ-390

    The groups come in the order of their first edge, and the edges of a group
    keep their order.
    """
    groups: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        groups.setdefault(str(row["from"]), []).append(row)
    shown: set[Hashable] = set()
    for number, (source, members) in enumerate(groups.items()):
        if number:
            print()
        links = "link needs" if len(members) == 1 else "links need"
        selection = _selection(dataclasses.replace(selector, from_id=source))
        print(f"{source}: {len(members)} {links} an affirmation ({selection})")
        _print_shown(members, shown, colours)


def _selection(selector: _selector.Selector) -> str:
    """The selector as the options of the command line, quoted for a shell."""
    fields = (
        ("--kind", selector.kind),
        ("--below", selector.below),
        ("--from", selector.from_id),
        ("--to", selector.to_id),
    )
    return " ".join(
        f"{option} {shlex.quote(value)}" for option, value in fields if value is not None
    )


def _print_shown(
    rows: list[dict[str, object]], shown: set[Hashable], colours: _colour.Colours
) -> None:
    """The rows as text. ``shown`` holds the differences and contents already printed."""
    for row in rows:
        tag = f" [{row['tag']}]" if row.get("tag") else ""
        print(f"{_comparison.head(row, colours)} ({row['state']}){tag}")
        if "act" in row:
            for line in _judgement_lines("affirmed", row):
                print(line)
            for line in _provenance.text_lines(row[_provenance.KEY]):
                print(line)
        if withdrawal := row.get("withdrawal"):
            for line in _judgement_lines("withdrawn", withdrawal):
                print(line)
            for line in _provenance.text_lines(withdrawal[_provenance.KEY]):
                print(f"  {line}")
        for line in _comparison.text_lines(row, colours):
            print(line)
        for end, entry in (row.get(_changes.KEY) or {}).items():
            for line in _changes.text_lines(end, entry, shown, colours):
                print(line)
        for end, items in (row.get(_content.KEY) or {}).items():
            for line in _content.text_lines(end, str(row[end]), items, shown):
                print(line)


def _judgement_lines(verb: str, judgement: Mapping[str, object]) -> list[str]:
    """The role and the full reason of an affirmation or of a withdrawal.

    :implements: SEG-SREQ-482
    :implements: SEG-SREQ-560
    :implements: SEG-SREQ-561
    :implements: SEG-SREQ-562

    A person wrote both texts. The escaped signs and the deep indentation keep a line end
    in them from starting a line that looks like one of affirmatrix. A terminal can still
    wrap a long line at any place.
    """
    start = f"  {verb}, as {_outcome.escaped(str(judgement['role']))}"
    reason = str(judgement["reason"])
    if not reason.strip():
        return [f"{start}, without a reason"]
    first, *further = map(_outcome.escaped, reason.split("\n"))
    return [f"{start}: {first}", *(_REASON_INDENT + line if line else "" for line in further)]


__all__ = [
    "add_affirm_arguments",
    "add_show_arguments",
    "add_withdraw_arguments",
    "handle_affirm",
    "handle_show",
    "handle_withdraw",
]
