The affirmation store's read face
=================================

The write face's page describes how records land in a case; this one describes
how they come back. The same component serves both directions — the affirmation
store is the only writer under a case root and the only reader of what it wrote
— and the read face is where the guarantee that a record reads back as written
(:need:`SEG-SREQ-020`) lives.

A case presented as a record source
-----------------------------------

The store's read face is a record source: it satisfies the same protocol as
every producer, structurally, by having the two methods. It is not a
:class:`~affirmatrix.records.ContentSource`: the case holds hashes and never the
content behind them.

.. code-block:: python

   from pathlib import Path
   from affirmatrix.case import AffirmationStore

   store = AffirmationStore(root=Path("case"))
   nodes = list(store.nodes())
   edges = list(store.edges())
   events = list(store.review_events())

The stream it supplies is the *recorded* one: for each edge record the store reads the
last act that affirms the edge, and gives the edge with the hash of that act. An edge
that no act affirms is pending, and so is one whose last affirmation was taken back. The store never recomputes a hash, because what an edge
was affirmed with is a fact about the past. Comparing that stream against a *current*
one, which a producer derives from today's content, is the whole of drift detection.

``review_events()`` is not part of the protocol, which carries nodes and edges only. It
gives the review events of all acts in the order of the chain. The order is important:
the last event of an edge decides what the edge is compared with.

Other queries read the acts too:

* ``latest_review_events()`` gives the last event of every edge that has one, and the
  act that holds it. :cmd:`edge show` needs the act to find the commit that added it.
  ``latest_review_event(edge)`` gives the last event of one edge.
* ``affirmed_edges()`` gives the affirmed edges for which the case holds no edge record,
  because the link has left the sources. If it comes back, it is compared with its last
  affirmation.
* ``withdrawn_edges()`` gives the edges whose last affirmation a later act has taken back,
  with this act. ``standing_review_events()`` gives the review events that no later act has
  taken back. ``review_events()`` gives all of them.
* ``acts()`` gives the acts in the order of the chain, and ``act_path(act)`` the name of
  the file of an act under the case root, in the form that a repository uses.

Each query reads the files of the acts at the call. A command reads them a fixed number
of times, whatever the number of edges.

Before it gives anything, the store checks the chain
(:doc:`affirmation-store-write-face`). It refuses a case in which the name of an act is
not the hash of its file, or an act before another act is missing, or two acts name the
same act before them. It also refuses a case of the earlier format, which has the file
``events/review_events.jsonld`` or the schema of a review event (:need:`SEG-SREQ-464`).
The message names :cmd:`case upgrade` (:doc:`../../howto/upgrade-an-existing-case`).

Every call re-reads the case and keeps nothing, so the stream reflects the case
as it stands now, and a case edited between two reads is seen as edited. Kinds
are read in sorted order and entries in their stored order, so two reads of an
unchanged case yield identical sequences.

Reading undoes minting
----------------------

Persisted entries carry absolute IRIs; records carry case-local identifiers —
the strings that enter hash preimages. Read-back is where minting is undone.

A node's local identifier is read from its own field, then verified by
re-minting: an entry whose ``id`` and ``seg:localId`` disagree carries two
identities and is refused, because reading back either one silently would let
the record move on its next rewrite.

An edge's endpoints are read from ``seg:from`` and ``seg:to`` — the record's
own fields, never parsed out of the edge's ``id``. Those values are node IRIs,
and a node IRI carries exactly one fully percent-encoded segment, so it has a
well-defined inverse. That inverse lives in the identity module, beside the
minting, because that module is the only place that knows the base: nothing
else could even strip the prefix. It is defined for the node IRI space and
nothing else — every other identifier stays an opaque key. The recovered
endpoints are then verified by re-minting the edge's identifier: a parse the
reader cannot reproduce is a parse it refuses to trust.

Validated on read-back
----------------------

The store is the single point at which schema validation is applied, in both
directions. Each entry is validated against the case's own schema copy — the
same files an auditor reads — before it is reconstructed, and the schemas are
read at the moment of the read, not cached. Reconstruction then re-establishes
the record types' own invariants: digests must be lowercase hex and are refused
rather than folded, a pending edge must not carry a hash, an active one must.

Write creates, read refuses
---------------------------

The two faces answer a missing case differently, and the asymmetry is the
point. For a write, a root that does not exist yet is the ordinary starting
state, and bringing it into being is the job. For a read it is not: an absent
root answered with an empty stream would tell drift detection that nothing was
ever affirmed, and a mistyped path would be indistinguishable from a case
holding no affirmations. So a read refuses a root that is not a
self-describing case — no directory, or missing its context and schemas — and
the refusal is a message about a path, delivered when the read is asked for.

Within a readable case, absence means what it should: a collection document
that does not exist yet is a kind nothing has produced, and contributes zero
records. An initialized, record-free case reads as empty streams — which is
what the first drift comparison of a fresh project sees, after the one
``initialize()`` call that makes the root a case.

Reading writes nothing. The read path creates no directory and seeds no file;
a case is byte-identical before and after any read, because a read that
changed the case would be a store act nobody asked for.

An unreadable case raises, never a short stream
-----------------------------------------------

Every failure to read a case as written is a refusal: a malformed document, a
document without its ``@graph`` of entries, an entry that fails validation, an
entry that fails reconstruction, a schema the case carries but that cannot be
read. Nothing is skipped and nothing is repaired, because a recorded record
that quietly went missing reads downstream as an affirmation that never
happened — the one outcome the recorded stream exists to rule out. A refusal
names the document and the entry, since the document is the reader's next
stop.
