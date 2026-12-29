"""The affirmation store — persistence of the graph, both directions.

The only component that touches persisted graph artifacts: node and edge hash
records, review events, and sealed evidence packages under ``case/``
(SEG-SYS-007). It persists hashes and references only — the content those
hashes cover never reaches it (SEG-SREQ-018) — and it is the single point at
which schema validation is applied, rejecting an invalid record rather than
writing it (SEG-SREQ-019) and reproducing every record it wrote unchanged when
that record is read back (SEG-SREQ-020).

Its **read face is a record source** (ADR-0004): persisted edge records
carrying their stored edge hash and link state enter the engine through the
record-source protocol, so drift detection takes two record sources in and
gives one derived state out, and the graph builder never learns whether a hash
came from disk or from a producer. Its write face is exclusive.

Write policy (ADR-0008): writes land in place in the working ``case/`` by
default, each record appearing only once it is complete (SEG-SREQ-022), never
removing a record unless removal was requested (SEG-SREQ-023), and never outside the write root it
was given (SEG-SREQ-021). An output directory can relocate that root. The tool
performs no version-control operations of its own — the review surface is the
working tree, and a maintainer records it.

**The write face, as built.** One class over one write root. The root is always
a parameter and never a default, so relocating the whole store is passing a
different path and nothing else; the store never learns whether it is writing
the working case or a scratch copy. Records are written in batches because a
per-kind collection document is the unit of atomicity: one call rewrites one
document per kind it touches, whole, by rename. A rewrite carries through every
entry the call did not mention, so a short input stream cannot prune the case;
removal is a separate operation that names what it removes.

A case is self-describing. The store seeds a fresh root with the schemas and
the shared JSON-LD context it carries as package data, and thereafter validates
against the copy in the case rather than the copy in the package, so the tool
and an auditor reading the same directory reach the same verdict. It never
writes over a schema a case already has, except through
:meth:`AffirmationStore.refresh_schemas`, which a maintainer requests and then
commits as a store act.

**The read face, as built.** The same class presents the case back as a record
source: ``nodes()`` and ``edges()`` satisfy the protocol structurally and
supply the *recorded* stream, and ``review_events()`` — outside the protocol —
returns the recorded judgements in the order of the chain of acts, and
``latest_review_events()`` gives, for each edge, its last event with the
act that holds it. Every call
re-reads the case, validates each entry against the case's own schemas, and
reconstructs records carrying case-local identifiers again — the minting of
ADR-0007 undone at the one boundary that performed it. Reading writes nothing.
Write creates, read refuses: a root that is not a self-describing case is
refused rather than answered with an empty stream, because an empty recorded
stream is a claim that nothing was ever affirmed; within a readable case, a
collection document that does not exist yet is simply a kind with no records.
An entry that cannot be read back as written — malformed, invalid against the
case's schemas, or failing reconstruction — raises rather than being skipped,
never a short stream.

**The proof document faces.** ``write_proof_document`` and
``read_proof_document`` are the same discipline over a different shape: one
whole document rather than a stream of entries, sealed under a snapshot
directory rather than a per-kind collection. The same asymmetry holds —
writing seeds the layout a fresh case needs, reading refuses a case that is
not self-describing — and the same refusal-over-skipping holds for a
document kind the case's own schemas do not declare, whichever side asks for
it. ``read_package`` reads all four of one snapshot's documents at once,
refusing the whole package if any one is missing or invalid, because a
package short one document is not a smaller package.

The module keeps the name ``case`` for one-word symmetry with the directory it
owns; module names denote the artifact, component names the actor.

Iteration-0 backlog items B10 (write), B11 (read-back), and B17 (the proof
document faces).
"""

from __future__ import annotations

import contextlib
import json
import os
import stat
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath
from types import MappingProxyType

from affirmatrix import _hashing, taxonomy
from affirmatrix.case import (
    _acts,
    _atomic,
    _configuration,
    _documents,
    _layout,
    _uncommitted,
    _validation,
)
from affirmatrix.case import _upgrade as upgrade
from affirmatrix.case._acts import Rechained
from affirmatrix.case._configuration import RULES_ENTRY, RULES_FILE
from affirmatrix.case._errors import RECHAIN, AffirmationStoreError, ForkedChainError
from affirmatrix.case._uncommitted import BuildReference
from affirmatrix.config import LOCAL_FILE, PROJECT_FILE
from affirmatrix.identity import BASE, Identifiers
from affirmatrix.records import (
    EdgeRecord,
    EdgeReference,
    LinkState,
    NodeRecord,
    ReviewEvent,
    Withdrawal,
    hex_digest,
)

_PACKAGE_DATA = resources.files(__package__)

#: One collection document, and the entries that a write puts into it.
type _Rewrite = tuple[Path, list[_documents.Entry]]


@dataclass(frozen=True, slots=True)
class AffirmationStore:
    """The affirmation store — both faces of persistence under one case root.

    Nothing is read or created when the store is constructed, deliberately
    unlike the would-be store's loader. A mistyped path there yields a silently
    empty record stream and so must be caught at once; here the ordinary case
    is a root that does not exist yet, and creating it is the job. Every write
    is self-sufficient: it brings the layout into being, seeds whatever
    self-describing files are missing, and only then looks at records.

    The read face is a record source, supplying the *recorded* stream
    (``records.SourceRole.RECORDED``): edge records re-enter carrying the
    hash of their last affirmation, which an act holds, and every identifier is case-local
    again. Reading is the one direction that refuses a missing case instead of
    creating it — an absent root read as empty would tell drift detection that
    nothing was ever affirmed, and a mistyped path deserves a message about a
    path, not an empty graph.
    """

    root: Path
    namespace: str = BASE

    @property
    def names(self) -> Identifiers:
        """The identifiers of this case, minted from its namespace."""
        return Identifiers(self.namespace)

    def initialize(self, starter_rules: bytes | None = None) -> None:
        """Bring an empty case into being without writing a record to it.

        :implements: SEG-SREQ-412
        :implements: SEG-SREQ-415

        The case also gets its project layer with the namespace, unless it holds
        one, and its ``.gitignore`` gets the name of the local layer. A new project
        layer names the file of rules that the case gets from ``starter_rules``.
        """
        self.refuse_former_format()
        project = self.root / PROJECT_FILE
        if starter_rules is not None and not project.exists():
            self.root.mkdir(parents=True, exist_ok=True)
            self.add_rules(starter_rules)
            _atomic.replace_file(project, _configuration.project_layer(self.namespace, rules=True))
        self._ensure_layout()
        self.ignore_local_layer()

    def add_rules(self, starter_rules: bytes) -> bool:
        """Give the case its own file of rules, and say whether it was missing.

        :implements: SEG-SREQ-584

        A file that is there stays as it is: from now on the rules belong to the project.
        """
        path = _layout.resolved_under(self.root, *RULES_FILE.split("/"))
        if path.exists():
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        _atomic.replace_file(path, starter_rules)
        return True

    def ignore_local_layer(self) -> None:
        """Make the case ignore the local layer, whatever else its ``.gitignore`` holds."""
        path = self.root / _configuration.IGNORE_FILE
        held = path.read_text(encoding="utf-8") if path.exists() else ""
        if LOCAL_FILE not in (line.strip().lstrip("/") for line in held.splitlines()):
            if held and not held.endswith("\n"):
                held += "\n"
            _atomic.replace_file(path, (held + _configuration.IGNORED).encode("utf-8"))

    def open_local_layer(self, names: Iterable[str]) -> tuple[str, ...]:
        """Add an open entry to the local layer for each name it does not hold yet.

        :implements: SEG-SREQ-416
        :implements: SEG-SREQ-417

        Returns the names it added. What the file holds already stays as it is,
        byte for byte, so a location or a comment of the operator is never lost.
        """
        path = self.root / LOCAL_FILE
        held = path.read_text(encoding="utf-8") if path.exists() else ""
        present = _configuration.names_in(held, path)
        added = tuple(name for name in names if name not in present)
        self.ignore_local_layer()
        if added or not path.exists():
            _atomic.replace_file(path, _configuration.with_open_entries(held, added))
        return added

    def uncommitted_builds(self) -> tuple[str, ...]:
        """The documentation builds with uncommitted changes that the records came from.

        :implements: SEG-SREQ-432
        """
        return _uncommitted.read(self.root)

    def record_uncommitted_builds(self, builds: Iterable[BuildReference]) -> None:
        """Keep the names of these builds, or keep none when there is none.

        :implements: SEG-SREQ-432
        :implements: SEG-SREQ-433
        """
        _uncommitted.write(self.root, builds)

    def nodes(self) -> Iterator[NodeRecord]:
        """The node records the case holds, kind by kind, as they were written.

        :implements: SEG-SREQ-020
        """
        return self._node_records(self._readable())

    def edges(self) -> Iterator[EdgeRecord]:
        """The edge records the case holds, each with the hash of its last affirmation.

        :implements: SEG-SREQ-020
        :implements: SEG-SREQ-461

        This is the recorded stream drift detection compares against a current
        one: what an edge was last affirmed with is a fact about the past, read
        from the last act that affirms it and never recomputed. An edge that no act
        affirms is pending.
        """
        return self._edge_records(self._readable())

    def review_events(self) -> Iterator[ReviewEvent]:
        """The recorded judgements, in the order of the chain of acts.

        :implements: SEG-SREQ-020

        Deliberately outside the record-source protocol, which carries nodes
        and edges only. The last event for an edge counts, so order is the one
        thing this stream must preserve.
        """
        return self._review_event_records(self._readable())

    def latest_review_event(self, edge: EdgeReference) -> ReviewEvent | None:
        """The last review event in the chain that names this edge, if any.

        A read-face query over :meth:`review_events`, not a new stream: which
        event is "the affirming one" for an edge is a question about this
        store's own order, so it is answered here rather than by a
        caller re-deriving it. ``None`` when the edge has never been
        affirmed — the same absence :meth:`edges` reports as a pending edge
        carrying no stored hash.
        """
        latest: ReviewEvent | None = None
        for event in self.review_events():
            if (event.kind, event.from_id, event.to_id) == (edge.kind, edge.from_id, edge.to_id):
                latest = event
        return latest

    def latest_review_events(self) -> Mapping[EdgeReference, tuple[str, ReviewEvent]]:
        """The last review event of every edge that has one, with the hash of its act.

        The last event of an edge is the one that :meth:`latest_review_event`
        chooses, by the order of the chain. An edge that was never affirmed has no
        entry. One read of the acts serves every edge.
        """
        latest: dict[EdgeReference, tuple[str, ReviewEvent]] = {}
        for act, event in self._events_by_act(self._readable()):
            latest[_reference(event)] = (act, event)
        return MappingProxyType(latest)

    def standing_review_events(self) -> Iterator[ReviewEvent]:
        """The review events that no later act has taken back, in the order of the chain.

        :implements: SEG-SREQ-477

        A withdrawal takes back every earlier affirmation of its edge against the same
        hash. An affirmation of other content stands, and so does a later one.
        """
        taken: set[tuple[EdgeReference, bytes]] = set()
        standing: list[ReviewEvent] = []
        for _, one in reversed(list(self._judgements_by_act(self._readable()))):
            if isinstance(one, Withdrawal):
                taken.add((_reference(one), one.edge_hash))
            elif (_reference(one), one.edge_hash) not in taken:
                standing.append(one)
        yield from reversed(standing)

    def withdrawn_edges(self) -> Mapping[EdgeReference, tuple[str, Withdrawal]]:
        """For each edge whose last affirmation is taken back: the act that did, and the withdrawal.

        An edge that was affirmed again after the withdrawal has no entry.
        """
        affirmed: dict[EdgeReference, bytes] = {}
        withdrawn: dict[EdgeReference, tuple[str, Withdrawal]] = {}
        for act, one in self._judgements_by_act(self._readable()):
            reference = _reference(one)
            if isinstance(one, ReviewEvent):
                affirmed[reference] = one.edge_hash
                withdrawn.pop(reference, None)
            elif affirmed.get(reference) == one.edge_hash:
                withdrawn.setdefault(reference, (act, one))
        return MappingProxyType(withdrawn)

    def affirmed_edges(self) -> tuple[EdgeRecord, ...]:
        """Every edge that an act affirms, with its last hash, also one that the case lost.

        :implements: SEG-SREQ-469

        An edge record can go and come back. Its acts stay, so a producer that
        brings the edge back finds what it was affirmed against.
        """
        return tuple(
            EdgeRecord(
                from_id=reference.from_id,
                to_id=reference.to_id,
                kind=reference.kind,
                state=LinkState.ACTIVE,
                edge_hash=edge_hash,
            )
            for reference, edge_hash in self._affirmed(self._readable()).items()
        )

    def acts(self) -> tuple[str, ...]:
        """The hashes of the acts of the case, from the first to the last one.

        :implements: SEG-SREQ-459
        """
        return _acts.chain(_acts.load(self.root, self._readable()))

    def act_path(self, digest: str) -> PurePosixPath:
        """The path of an act under the case root, as a repository names it.

        Report-only: it reads nothing. A reader of the history of the case needs
        this name and does not assemble it.
        """
        return _layout.act_document_name(digest)

    def unordered_acts(self) -> frozenset[str]:
        """The hashes of the acts of the case, also when they are not one chain."""
        return frozenset(_acts.load(self.root, self._readable()))

    def rechained(self, own: Collection[str]) -> tuple[Rechained, ...]:
        """What :meth:`rechain` has to change to put the acts of ``own`` behind all others."""
        return _acts.rechained(_acts.load(self.root, self._readable()), own)

    def rechain(self, changes: Iterable[Rechained]) -> None:
        """Replace acts by the same acts behind another one.

        :implements: SEG-SREQ-463

        The new files are written before the old ones go. A crash in between
        leaves more acts than before, and never fewer.
        """
        changes = tuple(changes)
        for change in changes:
            _atomic.replace_file(_layout.act_document(self.root, change.new), change.payload)
        for change in changes:
            _layout.act_document(self.root, change.old).unlink()

    def snapshot_ids(self) -> tuple[str, ...]:
        """The identifier of every evidence package the case holds, in name order.

        Report-only: it lists the directories under ``proofs/`` and reads no
        document. A case with no ``proofs/`` directory holds none.
        """
        directory = _layout.resolved_under(self.root, _layout.PROOFS_DIRECTORY)
        if not directory.is_dir():
            return ()
        return tuple(sorted(entry.name for entry in directory.iterdir() if entry.is_dir()))

    def proof_directory(self, snapshot_id: str) -> Path:
        """The directory of one evidence package, confined under the case like every path."""
        return _layout.resolved_under(self.root, _layout.PROOFS_DIRECTORY, snapshot_id)

    def layout(self) -> frozenset[str]:
        """The directories this case's root already has, of the five it should.

        Report-only: unlike :meth:`initialize` and every write face, this
        never creates what is missing — a case's layout is exactly what
        ``case check`` needs to see, seeded or not.
        """
        return frozenset(
            name for name in _layout.DIRECTORIES if _layout.resolved_under(self.root, name).is_dir()
        )

    def missing_schemas(self) -> frozenset[str]:
        """Every schema this case's own ``schema/`` directory is missing.

        Named against the full declared set — every node, edge, act
        and proof-document schema the package itself carries — never seeded
        by asking; seeding is a write face's job, this one only looks.
        """
        declared = (
            frozenset(_layout.NODE_SCHEMAS.values())
            | frozenset(_layout.EDGE_SCHEMAS.values())
            | {_layout.ACT_SCHEMA}
            | frozenset(_layout.PROOF_DOCUMENT_SCHEMAS.values())
        )
        directory = _layout.schema_directory(self.root)
        present = (
            frozenset(path.name for path in directory.glob("*.json"))
            if directory.is_dir()
            else frozenset()
        )
        return declared - present

    def _node_records(self, schemas: _validation.SchemaSet) -> Iterator[NodeRecord]:
        for kind in sorted(_layout.NODE_DOCUMENTS):
            document = _layout.node_document(self.root, kind)
            for entry in _documents.read_entries(document):
                _validation.validate_entry(
                    schemas,
                    entry,
                    _layout.node_schema(kind),
                    f"{document} holds {entry['id']}, which",
                )
                yield _documents.node_record(entry, kind, document, self.names)

    def _edge_records(self, schemas: _validation.SchemaSet) -> Iterator[EdgeRecord]:
        affirmed = self._affirmed(schemas)
        for kind in sorted(_layout.EDGE_DOCUMENTS):
            document = _layout.edge_document(self.root, kind)
            for entry in _documents.read_entries(document):
                _validation.validate_entry(
                    schemas,
                    entry,
                    _layout.edge_schema(kind),
                    f"{document} holds {entry['id']}, which",
                )
                edge = _documents.edge_record(entry, kind, document, self.names)
                edge_hash = affirmed.get(_reference(edge))
                if edge_hash is not None:
                    edge = replace(edge, state=LinkState.ACTIVE, edge_hash=edge_hash)
                yield edge

    def _review_event_records(self, schemas: _validation.SchemaSet) -> Iterator[ReviewEvent]:
        for _, event in self._events_by_act(schemas):
            yield event

    def _events_by_act(self, schemas: _validation.SchemaSet) -> Iterator[tuple[str, ReviewEvent]]:
        """Each review event with the hash of its act, in the order of the chain."""
        for digest, one in self._judgements_by_act(schemas):
            if isinstance(one, ReviewEvent):
                yield digest, one

    def _judgements_by_act(
        self, schemas: _validation.SchemaSet
    ) -> Iterator[tuple[str, ReviewEvent | Withdrawal]]:
        """Each review event and each withdrawal, with the hash of its act, in that order."""
        acts = _acts.load(self.root, schemas)
        for digest in _acts.chain(acts):
            path = _layout.act_document(self.root, digest)
            for event in _documents.act_events(acts[digest], path, self.names):
                yield digest, event
            for withdrawal in _documents.act_withdrawals(acts[digest], path, self.names):
                yield digest, withdrawal

    def _affirmed(self, schemas: _validation.SchemaSet) -> dict[EdgeReference, bytes]:
        """The hash that each edge was last affirmed against, unless it was taken back.

        :implements: SEG-SREQ-477
        """
        affirmed: dict[EdgeReference, bytes] = {}
        for _, one in self._judgements_by_act(schemas):
            reference = _reference(one)
            if isinstance(one, ReviewEvent):
                affirmed[reference] = one.edge_hash
            elif affirmed.get(reference) == one.edge_hash:
                del affirmed[reference]
        return affirmed

    def write_nodes(self, records: Iterable[NodeRecord]) -> None:
        """Persist node records, one document rewritten per kind touched.

        :implements: SEG-SREQ-227
        """
        self.write_records(records, ())

    def write_edges(self, records: Iterable[EdgeRecord]) -> None:
        """Persist edge records, one document rewritten per kind touched.

        :implements: SEG-SREQ-227
        :implements: SEG-SREQ-462
        """
        self.write_records((), records)

    def write_records(
        self,
        nodes: Iterable[NodeRecord],
        edges: Iterable[EdgeRecord],
        *,
        events: Iterable[ReviewEvent] = (),
        uncommitted_builds: Iterable[BuildReference] = (),
    ) -> str | None:
        """Persist node records, edge records and one act together, or persist nothing.

        :implements: SEG-SREQ-227
        :implements: SEG-SREQ-378
        :implements: SEG-SREQ-432
        :implements: SEG-SREQ-456
        :implements: SEG-SREQ-457
        :implements: SEG-SREQ-462

        Every batch is validated before the first document is replaced. A refusal
        anywhere therefore leaves every document as it was. Separate calls of
        :meth:`write_nodes` and :meth:`write_edges` cannot promise that, because
        the first records are already written when a later call is refused.

        The events are one act. It is written first, so a write that a crash
        interrupts can leave an act without its edge record. An edge record holds
        neither its state nor its hash. A record that claims a hash which no act
        holds is refused, because the claim would be lost without a word.

        ``uncommitted_builds`` are the builds with uncommitted changes that the records
        come from. The case gets their mark after every check and before the first
        record, so a refused write leaves no mark and an interrupted one leaves no
        such record without the mark.

        Returns the hash of the act, or ``None`` when there are no events.
        """
        schemas = self._prepared()
        node_batch = self._node_batch(schemas, nodes)
        edges = tuple(edges)
        edge_batch = self._edge_batch(schemas, edges)
        events = tuple(events)
        if any(edge.edge_hash is not None for edge in edges):
            affirmed = self._affirmed(schemas)
            affirmed.update((_reference(event), event.edge_hash) for event in events)
            for edge in edges:
                if edge.edge_hash not in (None, affirmed.get(_reference(edge))):
                    raise AffirmationStoreError(
                        f"edge {_edge_label(_reference(edge))} has an affirmed hash that is not "
                        "the one of its last act"
                    )
        act = (
            self._act(schemas, _documents.act_document(events, self._last_act(schemas), self.names))
            if events
            else None
        )
        payloads = self._payloads(
            [*self._node_rewrites(node_batch), *self._edge_rewrites(edge_batch)]
        )
        if builds := tuple(uncommitted_builds):
            _uncommitted.write(self.root, builds)
        if act is not None:
            _atomic.replace_file(_layout.act_document(self.root, act[0]), act[1])
        for document, payload in payloads:
            _atomic.replace_file(document, payload)
        return None if act is None else act[0]

    def withdraw(self, withdrawals: Iterable[Withdrawal]) -> str:
        """Add one act that takes affirmations back, behind the last one. Returns its hash.

        :implements: SEG-SREQ-476
        :implements: SEG-SREQ-478

        No other document changes. The affirmations stay in their acts. A withdrawal is
        refused when its hash is not the one that the edge is affirmed against, because
        it would take nothing back.
        """
        withdrawals = tuple(withdrawals)
        schemas = self._prepared()
        affirmed = self._affirmed(schemas)
        for one in withdrawals:
            if affirmed.get(_reference(one)) != one.edge_hash:
                raise AffirmationStoreError(
                    f"edge {_edge_label(_reference(one))} is not affirmed against the hash that "
                    "the withdrawal names"
                )
        last = self._last_act(schemas)
        digest, payload = self._act(
            schemas, _documents.withdrawal_document(withdrawals, last, self.names)
        )
        _atomic.replace_file(_layout.act_document(self.root, digest), payload)
        return digest

    def _last_act(self, schemas: _validation.SchemaSet) -> str | None:
        line = _acts.chain(_acts.load(self.root, schemas))
        return line[-1] if line else None

    def _act(self, schemas: _validation.SchemaSet, document: _documents.Entry) -> tuple[str, bytes]:
        """An act, validated: its hash and its bytes."""
        _validation.validate_entry(schemas, document, _layout.ACT_SCHEMA, "the act")
        return _acts.serialized(document)

    def _node_batch(
        self, schemas: _validation.SchemaSet, records: Iterable[NodeRecord]
    ) -> dict[str, list[_documents.Entry]]:
        """The entries to write, by node kind, each validated; a test outcome is refused."""
        batch: dict[str, list[_documents.Entry]] = {}
        for record in records:
            if record.kind in taxonomy.evidence_node_kinds():
                raise AffirmationStoreError(
                    f"node {record.local_id!r} is a {record.kind}: the case stores no test "
                    "evidence, which is built from run bundles when a verdict is made"
                )
            entry = _documents.node_entry(record, self.names)
            _validation.validate_entry(
                schemas, entry, _layout.node_schema(record.kind), f"node {record.local_id!r}"
            )
            batch.setdefault(record.kind, []).append(entry)
        return batch

    def _edge_batch(
        self, schemas: _validation.SchemaSet, records: Iterable[EdgeRecord]
    ) -> dict[str, list[_documents.Entry]]:
        """The entries to write, by edge kind, each validated; an evidence edge is refused."""
        batch: dict[str, list[_documents.Entry]] = {}
        for record in records:
            if record.kind in taxonomy.evidence_edge_kinds():
                raise AffirmationStoreError(
                    f"edge {record.from_id!r} -> {record.to_id!r} is of kind {record.kind}: "
                    "the case stores no test evidence, which is built from run bundles "
                    "when a verdict is made"
                )
            entry = _documents.edge_entry(record, self.names)
            _validation.validate_entry(
                schemas,
                entry,
                _layout.edge_schema(record.kind),
                f"edge {record.from_id!r} -> {record.to_id!r}",
            )
            batch.setdefault(record.kind, []).append(entry)
        return batch

    def _node_rewrites(self, batch: Mapping[str, list[_documents.Entry]]) -> list[_Rewrite]:
        return [(_layout.node_document(self.root, kind), batch[kind]) for kind in batch]

    def _edge_rewrites(self, batch: Mapping[str, list[_documents.Entry]]) -> list[_Rewrite]:
        return [(_layout.edge_document(self.root, kind), batch[kind]) for kind in batch]

    def append_review_events(self, events: Iterable[ReviewEvent]) -> str | None:
        """Add one act with these review events to the case, behind the last one.

        :implements: SEG-SREQ-033

        An act that is there is never rewritten, so a recorded affirmation changes
        only when someone asks for the change. Only :meth:`rechain` replaces an
        act, and it changes nothing in it but the name of the act before it.
        """
        return self.write_records((), (), events=events)

    def remove_nodes(self, kind: str, local_ids: Iterable[str]) -> None:
        """Remove the named node records, and only those.

        :implements: SEG-SREQ-023
        """
        self._ensure_layout()
        document = _layout.node_document(self.root, kind)
        self._remove(document, {self.names.node(local_id): local_id for local_id in local_ids})

    def remove_edges(self, kind: str, endpoints: Iterable[tuple[str, str]]) -> None:
        """Remove the edge records between the named endpoint pairs, and only those.

        :implements: SEG-SREQ-023

        Endpoints, never an identifier: an identifier is an opaque key, so an
        interface that took one would be inviting the caller to build it by
        splitting another one apart (ADR-0007).
        """
        self._ensure_layout()
        document = _layout.edge_document(self.root, kind)
        self._remove(
            document,
            {
                self.names.edge(kind, from_id, to_id): f"{from_id} -> {to_id}"
                for from_id, to_id in endpoints
            },
        )

    def write_proof_document(
        self, snapshot_id: str, document_name: str, document: Mapping[str, object]
    ) -> Path:
        """Write one document of the evidence package sealed under a snapshot.

        :implements: SEG-SREQ-019
        :implements: SEG-SREQ-021
        :implements: SEG-SREQ-022

        The mechanism only: it validates, confines the path, and writes
        atomically, exactly as every other write here does — but it does not
        decide what a document contains. It refuses every document kind with
        no schema registered for it, because a document with no schema cannot
        be shown to be valid and writing it anyway would put an unvalidated
        file in a case that claims all of them are.

        Returns the path written, which is the one thing a caller cannot derive
        for itself: the package directory is the store's to name.
        """
        schemas = self._prepared()
        path = _layout.proof_document(self.root, snapshot_id, document_name)
        try:
            schema_name = _layout.PROOF_DOCUMENT_SCHEMAS[document_name]
        except KeyError:
            raise AffirmationStoreError(
                f"no schema is registered for the proof document kind {document_name!r}"
            ) from None
        _validation.validate_entry(
            schemas, document, schema_name, f"proof document {document_name!r}"
        )
        _atomic.replace_file(path, _documents.serialized(document, _layout.PROOF_CONTEXT))
        return path

    def write_package(
        self,
        snapshot_id: str,
        documents: Mapping[str, Mapping[str, object]],
        files: Mapping[str, bytes],
    ) -> Mapping[str, Path]:
        """Write the documents and the files of rules of one evidence package.

        :implements: SEG-SREQ-019
        :implements: SEG-SREQ-520
        :implements: SEG-SREQ-535

        All documents are validated before anything of the package is written. ``files``
        maps a file name to its bytes, which are written as they are. Returns the path of
        each document and of each file, by name.

        The manifest is written last (SEG-SREQ-535), so a directory without it is a package
        whose generation broke off. An earlier package with the same identifier loses its
        manifest if one of its other files changes, but only after all new content is on the
        disk. A directory that holds any other file is refused, because no manifest would list
        this file. So is one with a link or a directory in the place of a file. An error of
        the system is an :class:`AffirmationStoreError` too.

        A case holds its own copy of the schemas. If the copy is older than the document, the
        refusal names the command that refreshes it.
        """
        schemas = self._prepared()
        payloads = {}
        for name, document in documents.items():
            schema_name = _layout.PROOF_DOCUMENT_SCHEMAS[name]
            label = f"proof document {name!r}"
            try:
                _validation.validate_entry(schemas, document, schema_name, label)
            except AffirmationStoreError as error:
                packaged = json.loads(_packaged_schema(schema_name).read_text(encoding="utf-8"))
                if schemas.schemas[schema_name] == packaged:
                    raise
                raise AffirmationStoreError(
                    f"{error}. The case at {self.root} holds another version of this schema than "
                    "affirmatrix; 'affirmatrix case refresh' replaces it"
                ) from error
            path = _layout.proof_document(self.root, snapshot_id, name)
            payloads[name] = path, package_document(document)
        for name, content in files.items():
            payloads[name] = _layout.proof_file(self.root, snapshot_id, name), content
        # The sort keeps the order of the others, and the manifest comes last.
        ordered = sorted(payloads.items(), key=lambda one: one[0] == _layout.MANIFEST_DOCUMENT)
        directory = _layout.resolved_under(self.root, _layout.PROOFS_DIRECTORY, snapshot_id)
        try:
            outdated = _outdated_manifest(directory, [one for _, one in ordered])
            _atomic.replace_files([one for _, one in ordered], without=outdated)
        except OSError as error:
            with contextlib.suppress(OSError):
                directory.rmdir()  # Only an empty directory goes away.
            raise AffirmationStoreError(
                f"the package in {directory} cannot be written: {error}"
            ) from error
        return MappingProxyType({name: path for name, (path, _) in payloads.items()})

    def read_proof_document(self, snapshot_id: str, document_name: str) -> Mapping[str, object]:
        """Read one document of an evidence package back, as it was written.

        :implements: SEG-SREQ-020

        Validated against the case's own schemas, like every other read here
        (SEG-SREQ-053's discipline): a document that cannot be read as
        written, or a kind the case's own ``schema/`` directory declares no
        schema for, is refused rather than skipped. The second case is what a
        case initialized before its schema directory carried these four kinds
        hits if asked to read one before its next write has seeded them.
        """
        schemas = self._readable()
        path = _layout.proof_document(self.root, snapshot_id, document_name)
        try:
            schema_name = _layout.PROOF_DOCUMENT_SCHEMAS[document_name]
        except KeyError:
            raise AffirmationStoreError(
                f"no schema is registered for the proof document kind {document_name!r}"
            ) from None
        document = _documents.read_document(path)
        _validation.validate_entry(
            schemas, document, schema_name, f"proof document {document_name!r}"
        )
        return MappingProxyType(document)

    def read_package(self, snapshot_id: str) -> Mapping[str, Mapping[str, object]]:
        """Every document of one evidence package, keyed by document name.

        :implements: SEG-SREQ-020

        Reads all four of :data:`~affirmatrix.case._layout.PROOF_DOCUMENT_SCHEMAS`'
        kinds; missing or invalid in any one of them refuses the whole
        package rather than handing back the three that were fine — a
        package short one document is not a smaller package, it is not one.
        """
        return MappingProxyType(
            {
                document_name: self.read_proof_document(snapshot_id, document_name)
                for document_name in sorted(_layout.PROOF_DOCUMENT_SCHEMAS)
            }
        )

    def refresh_schemas(self) -> tuple[str, ...]:
        """Rewrite the case's schema copy from the packaged schemas, naming what differed.

        :implements: SEG-SREQ-139
        :implements: SEG-SREQ-140

        Every schema the package carries whose copy in the case differs in
        bytes, or is missing, is rewritten and its name returned, in file-name
        order; nothing else in the case is written — not a record, not the
        context, not a schema file the package does not carry. Bytes are what
        is compared, never parsed content: the copy an auditor reads is bytes,
        so a copy differing only in formatting counts as differing. A root
        that is not a directory is refused before anything is created, so a
        mistyped path cannot mint a case. A case of the earlier format is refused
        too, because new schemas alone do not make its records readable.
        """
        if not self.root.is_dir():
            raise AffirmationStoreError(
                f"{self.root} is not a case: there is no directory to refresh a schema copy in"
            )
        self.refuse_former_format()
        directory = _layout.schema_directory(self.root)
        refreshed = []
        for source in _packaged_schemas():
            payload = source.read_bytes()
            target = directory / source.name
            if not target.exists() or target.read_bytes() != payload:
                _atomic.replace_file(target, payload)
                refreshed.append(source.name)
        return tuple(refreshed)

    def _ensure_layout(self) -> None:
        """Create the case's directories and seed the files it is missing.

        Idempotent, and the first thing every operation does. A file that is
        already there is left exactly as it is — not compared, not refreshed —
        so writing to a case never touches anything the write was not about,
        and a maintainer reviewing the change sees only records.
        """
        for name in _layout.DIRECTORIES:
            _layout.resolved_under(self.root, name).mkdir(parents=True, exist_ok=True)
        _seed(_layout.context_file(self.root), _PACKAGE_DATA / _layout.CONTEXT_FILE)
        project = self.root / PROJECT_FILE
        if not project.exists():
            _atomic.replace_file(project, _configuration.project_layer(self.namespace))
        schema_directory = _layout.schema_directory(self.root)
        for source in _packaged_schemas():
            _seed(schema_directory / source.name, source)

    def _readable(self) -> _validation.SchemaSet:
        """The case as it stands and the schemas it is read by — or a refusal.

        The read counterpart of :meth:`_prepared`, with the asymmetry stated
        rather than smoothed: write creates, read refuses. Bringing a missing
        case into being is the write face's job; reading one as empty would
        give a mistyped path the same recorded stream as a case holding no
        affirmations, and nothing downstream could tell the two apart. Reading
        touches nothing — no directory is created, no file is seeded — because
        a read that changed the case would be a store act nobody asked for.

        The discriminator is the self-describing minimum every write creates:
        a case carries its context and its schemas, or it is not a case.
        """
        if not self.root.is_dir():
            raise AffirmationStoreError(
                f"{self.root} is not a readable case: there is no directory to read"
            )
        self.refuse_former_format()
        missing = [
            name
            for name, present in (
                (_layout.CONTEXT_FILE, _layout.context_file(self.root).is_file()),
                (_layout.SCHEMA_DIRECTORY, _layout.schema_directory(self.root).is_dir()),
            )
            if not present
        ]
        if missing:
            raise AffirmationStoreError(
                f"{self.root} is not a readable case: it is missing its self-describing "
                f"{' and '.join(missing)}; initialize() or any write creates them"
            )
        return _validation.load(_layout.schema_directory(self.root))

    def _prepared(self) -> _validation.SchemaSet:
        """The case, ready to be written to, and the schemas it is judged by.

        Removal does not go through here: it takes nothing that needs
        validating, and a case whose schemas have been damaged should still be
        one a maintainer can take a record out of.
        """
        self.refuse_former_format()
        self._ensure_layout()
        return _validation.load(_layout.schema_directory(self.root))

    def refuse_former_format(self) -> None:
        """Refuse a case of the earlier format, instead of reading no act.

        :implements: SEG-SREQ-464
        """
        former = _layout.resolved_under(self.root, *_layout.FORMER_EVENTS_DOCUMENT)
        schema = _layout.schema_directory(self.root) / _layout.FORMER_EVENT_SCHEMA
        for found in (former, schema):
            if found.exists():
                raise AffirmationStoreError(
                    f"{self.root} has the format of an earlier version: it has the file {found}. "
                    "affirmatrix case upgrade writes its history in the present format"
                )

    def _payloads(self, rewrites: Iterable[_Rewrite]) -> list[tuple[Path, bytes]]:
        """Each collection document with its bytes after the write.

        :implements: SEG-SREQ-378

        The new content of every document is complete before the first one is
        replaced. So a document that cannot be read refuses the whole write.
        """
        return [
            (
                document,
                _documents.collection(
                    _documents.merged(_documents.read_entries(document), entries),
                    _layout.COLLECTION_CONTEXT,
                ),
            )
            for document, entries in rewrites
        ]

    def _remove(self, document: Path, targets: Mapping[str, str]) -> None:
        """Drop the named entries from one collection document.

        A target that is not there raises. Answering "removed" for a record the
        case never held would make the two ways of being absent — retired, and
        never written — indistinguishable at exactly the moment somebody is
        relying on the difference.
        """
        existing = _documents.read_entries(document)
        present = {entry["id"] for entry in existing}
        missing = sorted(label for iri, label in targets.items() if iri not in present)
        if missing:
            raise AffirmationStoreError(
                f"{document} holds no record for {', '.join(repr(name) for name in missing)}, "
                "so there is nothing there to remove"
            )
        remaining = [entry for entry in existing if entry["id"] not in targets]
        _atomic.replace_file(document, _documents.collection(remaining, _layout.COLLECTION_CONTEXT))


def _outdated_manifest(directory: Path, payloads: Iterable[tuple[Path, bytes]]) -> Path | None:
    """The manifest of an earlier package in this directory, if its other files will change.

    Changes nothing. Refuses a directory with anything that the new package cannot replace.
    """
    if not directory.is_dir():
        return None
    manifest = directory / f"{_layout.MANIFEST_DOCUMENT}{_layout.DOCUMENT_SUFFIX}"
    contents = {path.name: payload for path, payload in payloads}
    for entry in sorted(directory.iterdir()):
        if entry.is_symlink() or not entry.is_file():
            problem = "which is no regular file"
        elif entry.name not in contents and entry != manifest:
            problem = "which is no file of the package"
        else:
            continue
        raise AffirmationStoreError(
            f"the directory {directory} holds {entry.name!r}, {problem}; remove it and generate "
            "the package again"
        )
    unchanged = all(
        (directory / name).is_file() and (directory / name).read_bytes() == payload
        for name, payload in contents.items()
        if name != manifest.name
    )
    return None if unchanged else manifest


def package_document(document: Mapping[str, object]) -> bytes:
    """The bytes of one document of an evidence package, as the store writes them."""
    return _documents.serialized(document, _layout.PROOF_CONTEXT)


def file_digest(content: bytes) -> str:
    """The digest of a file, as a package and its assessor write it: ``sha256:`` and 64 digits."""
    return f"sha256:{hex_digest(_hashing.content_hash(content))}"


@dataclass(frozen=True, slots=True)
class PackageDirectory:
    """What the directory of an evidence package holds.

    ``documents`` maps the name of each document to its fields. ``contents`` maps the name of
    every file to its bytes, and the documents were parsed from these bytes.
    """

    documents: Mapping[str, Mapping[str, object]]
    contents: Mapping[str, bytes]


def read_package_directory(directory: Path) -> PackageDirectory:
    """The files of an evidence package in any directory, and its four documents.

    :implements: SEG-SREQ-254
    :implements: SEG-SREQ-270
    :implements: SEG-SREQ-540

    Reads each file one time. So a digest of the bytes and the fields of a document always
    belong together, also if somebody changes the file at the same time. A directory with
    anything other than regular files is refused.

    The reader of a package that lies outside any case, or inside one that is
    not at hand. It needs no case and no store: each document is validated
    against the schema the tool carries, and a package short one document, or
    holding one that is not valid, is refused whole, as :meth:`AffirmationStore.read_package`
    refuses it. Reading writes nothing.
    """
    if not directory.is_dir():
        raise AffirmationStoreError(f"{directory} is not a directory, so it holds no package")
    with resources.as_file(_PACKAGE_DATA / _layout.SCHEMA_DIRECTORY) as schema_directory:
        schemas = _validation.load(Path(schema_directory))
    contents = _regular_files(directory)
    documents: dict[str, Mapping[str, object]] = {}
    for name, schema_name in sorted(_layout.PROOF_DOCUMENT_SCHEMAS.items()):
        path = directory / f"{name}{_layout.DOCUMENT_SUFFIX}"
        if path.name not in contents:
            raise AffirmationStoreError(f"{path} does not hold a proof document")
        document = _documents.parsed_document(contents[path.name], path)
        _validation.validate_entry(schemas, document, schema_name, f"proof document {path}")
        documents[name] = document
    return PackageDirectory(MappingProxyType(documents), MappingProxyType(contents))


def _regular_files(directory: Path) -> dict[str, bytes]:
    """The bytes of every file in a directory, by name, or a refusal for anything else.

    The file is opened without a wait, and the question what it is goes to the open file. So a
    named pipe cannot make this function wait, also if it takes the place of a file.
    """
    # Windows has only the last option, and there it is necessary for the bytes as they are.
    options = ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY")
    flags = os.O_RDONLY | sum(getattr(os, option, 0) for option in options)
    contents = {}
    try:
        for path in sorted(directory.iterdir()):
            if path.is_symlink() or not path.is_file():
                raise _irregular(path)
            with open(os.open(path, flags), "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise _irregular(path)
                contents[path.name] = stream.read()
    except (OSError, MemoryError) as error:
        raise AffirmationStoreError(
            f"the package in {directory} cannot be read: {error or 'too little memory'}"
        ) from error
    return contents


def _irregular(path: Path) -> AffirmationStoreError:
    return AffirmationStoreError(
        f"the package in {path.parent} holds {path.name!r}, which is no regular file. A package "
        "holds no link, no directory and no other special file"
    )


def _packaged_schemas() -> list[Traversable]:
    """The schema files the package carries, in file-name order."""
    directory = _PACKAGE_DATA / _layout.SCHEMA_DIRECTORY
    return sorted(directory.iterdir(), key=lambda source: source.name)


def _packaged_schema(schema_name: str) -> Traversable:
    return _PACKAGE_DATA / _layout.SCHEMA_DIRECTORY / schema_name


def _seed(target: Path, source: Traversable) -> None:
    """Give a case a self-describing file it does not have yet."""
    if not target.exists():
        _atomic.replace_file(target, source.read_bytes())


def _reference(record: EdgeRecord | ReviewEvent | Withdrawal) -> EdgeReference:
    """The edge that a record is about."""
    return EdgeReference(kind=record.kind, from_id=record.from_id, to_id=record.to_id)


def _edge_label(reference: EdgeReference) -> str:
    """One edge, named for a refusal message."""
    return f"{reference.from_id!r} -> {reference.to_id!r} ({reference.kind})"


__all__ = [
    "AffirmationStore",
    "AffirmationStoreError",
    "RECHAIN",
    "RULES_ENTRY",
    "RULES_FILE",
    "ForkedChainError",
    "PackageDirectory",
    "Rechained",
    "file_digest",
    "package_document",
    "read_package_directory",
    "upgrade",
]
