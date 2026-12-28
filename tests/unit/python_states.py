"""The rules of ``core.lp`` in Python, for a comparison.

The rules in ``core.lp`` decide the state of each edge (ADR-0021). This module decides it a
second time without them. Its code is the code that decided before the rules were a
program, and the developer tests compare the two answers. No difference is on purpose. The
module never asks the rules engine, so an error in one of the two shows as a difference.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field

from affirmatrix import commitment, drift, graph, taxonomy
from affirmatrix.records import EdgeRecord, EdgeReference, LinkState, NodeRecord, RecordSource


def truth_table_state(*, content_matches: bool, dependencies_active: bool) -> LinkState:
    """The derived state of an affirmed edge, from its two axes.

    ``content_matches`` is the recomputed edge hash against the stored one;
    ``dependencies_active`` is the universal over the strong edges below the
    edge's source endpoint, true when that set is empty — which is how the
    recursion grounds out at endpoints nothing strong points into.
    """
    if content_matches:
        return LinkState.ACTIVE if dependencies_active else LinkState.TRANSITIVELY_SUSPECT
    return LinkState.DIRECTLY_OUTDATED if dependencies_active else LinkState.DOUBLY_OUTDATED


def derive(
    *, recorded: RecordSource, current: RecordSource, earlier: Iterable[EdgeRecord] = ()
) -> drift.Derivation:
    """The derivation of the suspect detector, with every state from the code in this module."""
    nodes = tuple(current.nodes())
    built = graph.build(_Records(nodes, tuple(current.edges())))
    held = _by_reference(recorded.edges())
    resolution = _Resolution(
        built=built,
        affirmations=_by_reference(iter(earlier)) | held,
        node_hashes={
            local_id: commitment.node_hash(
                built.node(local_id).kind, built.node(local_id).content_hashes
            )
            for local_id in built.node_ids()
        },
        node_ids=built.node_ids(),
    )
    derived = tuple(_derived_edge(edge, resolution) for edge in built.edges)
    present = {_reference(edge) for edge in built.edges}
    vanished = tuple(record for reference, record in held.items() if reference not in present)
    return drift.Derivation(_nodes=nodes, _edges=derived, vanished=vanished)


@dataclass(frozen=True)
class _Records:
    taken_nodes: tuple[NodeRecord, ...]
    taken_edges: tuple[EdgeRecord, ...]

    def nodes(self) -> Iterator[NodeRecord]:
        return iter(self.taken_nodes)

    def edges(self) -> Iterator[EdgeRecord]:
        return iter(self.taken_edges)


@dataclass(slots=True)
class _Resolution:
    """One derivation's working state: the inputs indexed, the memos filling."""

    built: graph.Graph
    affirmations: Mapping[EdgeReference, EdgeRecord]
    node_hashes: Mapping[str, bytes]
    node_ids: frozenset[str]
    #: Edge reference to derived state, filled as edges are settled.
    states: dict[EdgeReference, LinkState] = field(default_factory=dict)
    #: Node to "every strong edge below it is active", filled in post-order.
    settled: dict[str, bool] = field(default_factory=dict)


def _reference(edge: EdgeRecord) -> EdgeReference:
    return EdgeReference(kind=edge.kind, from_id=edge.from_id, to_id=edge.to_id)


def _by_reference(edges: Iterator[EdgeRecord]) -> dict[EdgeReference, EdgeRecord]:
    """The recorded edges keyed by identity, refusing a double affirmation."""
    collected: dict[EdgeReference, EdgeRecord] = {}
    for record in edges:
        reference = _reference(record)
        if reference in collected:
            raise drift.DriftError(
                f"the recorded stream names edge {record.from_id!r} -> {record.to_id!r} "
                f"({record.kind}) more than once; two records cannot both be the affirmation"
            )
        collected[reference] = record
    return collected


def _derived_edge(edge: EdgeRecord, resolution: _Resolution) -> EdgeRecord:
    """One current edge with its derived state and its recorded hash, if any."""
    if _shallow_state(edge, resolution) is None:
        _settle_dependencies(edge.from_id, resolution)
    record = resolution.affirmations.get(_reference(edge))
    return EdgeRecord(
        from_id=edge.from_id,
        to_id=edge.to_id,
        kind=edge.kind,
        state=_settled_state(edge, resolution),
        edge_hash=None if record is None else record.edge_hash,
    )


def _shallow_state(edge: EdgeRecord, resolution: _Resolution) -> LinkState | None:
    """The state decidable without looking at dependencies, if there is one.

    Broken and pending both short-circuit the truth table: an absent endpoint
    leaves no content to compare (SEG-SREQ-017), and a missing stored hash is
    a state, not a mismatch. Broken is checked first — an edge that is both
    dangling and unaffirmed needs its endpoint back before an affirmation
    could even be made.
    """
    if edge.from_id not in resolution.node_ids or edge.to_id not in resolution.node_ids:
        return LinkState.BROKEN
    record = resolution.affirmations.get(_reference(edge))
    if record is None or record.edge_hash is None:
        return LinkState.PENDING
    return None


def _settled_state(edge: EdgeRecord, resolution: _Resolution) -> LinkState:
    """This edge's derived state, memoised; its dependencies must be settled."""
    reference = _reference(edge)
    state = resolution.states.get(reference)
    if state is None:
        state = _shallow_state(edge, resolution)
        if state is None:
            stored = resolution.affirmations[reference].edge_hash
            recomputed = commitment.edge_hash(
                edge.from_id,
                edge.to_id,
                edge.kind,
                resolution.node_hashes[edge.from_id],
                resolution.node_hashes[edge.to_id],
            )
            state = truth_table_state(
                content_matches=recomputed == stored,
                dependencies_active=resolution.settled[edge.from_id],
            )
        resolution.states[reference] = state
    return state


def _settle_dependencies(start: str, resolution: _Resolution) -> None:
    """Fill the dependency memo for this node and everything below it.

    Iterative post-order with an explicit stack, because the depth here is
    the caller's decomposition, not ours, and a ``RecursionError`` would be a
    crash where the contract promises a derivation. Memoised across calls: a
    shared subtree is settled once. A strong in-edge that is broken or
    pending settles without descent — its state needs no dependencies — so
    the walk descends only where a comparison is actually owed.

    A source endpoint reappearing on the active path is a strong cycle. Only
    ill-kinded records can produce one — on the declared kinds every strong
    cycle is a refines cycle, which the graph builder has already refused —
    and the answer is a refusal, never a fixed point over a malformed graph.
    """
    if start in resolution.settled:
        return
    on_path: set[str] = set()
    stack: list[tuple[str, bool]] = [(start, False)]
    while stack:
        node_id, expanded = stack.pop()
        if expanded:
            on_path.discard(node_id)
            resolution.settled[node_id] = all(
                _settled_state(dependency, resolution) is LinkState.ACTIVE
                for dependency in _strong_in(resolution.built, node_id)
            )
            continue
        if node_id in resolution.settled:
            continue
        on_path.add(node_id)
        stack.append((node_id, True))
        for dependency in _strong_in(resolution.built, node_id):
            if _shallow_state(dependency, resolution) is not None:
                continue
            source = dependency.from_id
            if source in resolution.settled:
                continue
            if source in on_path:
                raise drift.DriftError(
                    f"the strong edges cycle through {source!r}; a dependency chain "
                    "that loops has no derivable states"
                )
            stack.append((source, False))


def _strong_in(built: graph.Graph, local_id: str) -> tuple[EdgeRecord, ...]:
    """The strong edges pointing at this node — its direct dependencies."""
    propagating = taxonomy.propagating_edge_kinds()
    return tuple(edge for edge in built.incoming(local_id) if edge.kind in propagating)
