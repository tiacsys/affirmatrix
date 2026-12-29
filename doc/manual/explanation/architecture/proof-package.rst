The evidence package
=====================

The proof scope's page describes a value that is never written down; the
package gate's page describes a function that judges it. This page is where
the two meet a filesystem: :func:`affirmatrix.proof.assemble` turns a judged
scope into the four documents of an evidence package, with the rules that decided, and
:func:`affirmatrix.proof.persist` writes them into a case, sealed under the
scope's own snapshot directory.

Two steps, kept apart
------------------------

.. code-block:: python

   from datetime import UTC, date, datetime

   from affirmatrix import proof
   from affirmatrix.case import AffirmationStore

   try:
       package = proof.assemble(
           built,
           {"SEG-SREQ-014"},
           snapshot_timestamp=datetime.now(UTC),
           evaluation_date=date.today(),
           current_revision=current_repository_revision,
       )
   except proof.GenerationRefused as refusal:
       for diagnostic in refusal.coverage_report.diagnostics:
           print(diagnostic.severity.value, diagnostic.condition, diagnostic.subject)
   else:
       written = proof.persist(package, AffirmationStore(root="case"))

``assemble`` collects the scope, hands it to the package gate through
:func:`~affirmatrix.proof.check_readiness`, and — only when the gate's
report is not blocked — builds the four document bodies in memory as a
:class:`~affirmatrix.proof.Package`, always complete. When the report *is*
blocked, ``assemble`` raises :class:`~affirmatrix.proof.GenerationRefused`
at that one point, before any document body is built — no
``DesignConsistencyProof`` or ``EvidenceManifest`` body is ever built for a
blocked scope, not merely built and then discarded. See "Refusal" below.

``persist`` is the one function that writes, through the affirmation store's
proof-document face. It is a straight-line write: a ``Package`` is always
complete, so there is nothing left for ``persist`` to check.

Two hashes, two purposes
----------------------------

Scope collection already calls :func:`affirmatrix.commitment.design_root`
once, with an explicit empty ``metadata``, to mint the scope's own snapshot
identifier — a timestamp joined to a content fingerprint taken before any
package exists, folded over the *whole* induced subgraph, evidence included.
``assemble`` calls the same primitive a **second**, entirely distinct time,
with real metadata, to seal the design consistency proof — folded over the
*design* subset of the same scope alone. The two calls answer different
questions over overlapping but different inputs, and neither is derivable
from the other: a scope's evidence changing — a test re-run, a waiver newly
granted — mints a new snapshot identifier without touching the package's own
root, because the root's claim is only ever about the design.

The canonical metadata the package root is folded with is RFC 8785 canonical
JSON over exactly two fields:

* ``scope`` — the requested requirement identifiers, sorted;
* ``revision`` — the current revision the caller judged the scope against.

Both are plain strings or arrays of them, which is what lets the
standard library's own JSON encoder stand in for RFC 8785 here — sorted
keys, compact separators, UTF-8 without escaping non-ASCII characters. That
substitution holds for object member ordering and for string, boolean and
array values; it does **not** hold for RFC 8785's number formatting, which
never applies today because no field in this payload is ever a number.

The snapshot identifier is deliberately not one of the two. It names the
package — the design consistency proof carries it so that a reader can
locate the package — and binds nothing. The consequence is a reproducibility
statement: two packages over the same design set, scope and revision carry
the same root, whatever instant they were generated at and whatever
evidence the scope carried.

The design consistency proof: self-contained by construction
------------------------------------------------------------------

A design consistency proof carries exactly what an auditor needs to
recompute its own root without the graph that produced it (:need:`SEG-SYS-005`):
the two metadata fields above, a node manifest of every in-scope design
node's own identifier, kind and hash, the in-scope design edges as
⟨from, to, kind⟩ triples, and the root itself. "Design" is Requirement,
TestSpecification and Implementation nodes and the Refines, Verifies and
Implements edges among them — a TestOutcome or a Waiver never appears in
the node manifest, and a Confirms, Witnesses or Excuses edge never appears
among the design edges. The proof is a claim
about what was designed and how it composes, answered independently of
whether it was ever run; execution coverage is the next document's claim,
never this one's.

The execution coverage record: fresh evidence, once told
----------------------------------------------------------

Every fresh in-scope ``TestOutcome`` — one the package gate's own judgement
did **not** report stale — appears here with its result, the revision it
ran against, and the specification it confirms. An outcome the gate reports
stale is silently absent, exactly as if it had never been recorded: the
coverage report is where staleness is named, once, and this document does
not repeat the telling. A failing outcome the coverage report reports
validly excused additionally carries its waiver's identifier and a *copy*
of the waiver's own expiry — a copy kept deliberately so a later release
check needs no graph walk. The waiver record itself remains the single
source of truth for that date; the copy can only ever agree with it or be
visibly stale itself.

The coverage report: the gate's own report, and nothing more
--------------------------------------------------------------

The coverage report document is :class:`~affirmatrix.gates.CoverageReport`
serialized whole: the eight typed findings, the diagnostics each one
becomes — with ``condition``, ``subject`` and ``detail`` kept apart exactly
as the gate keeps them — and whether the scope is blocked. Single-authored:
``assemble`` adds nothing beyond what the gate itself already found, and a
reader comparing this document against a fresh call to
:func:`affirmatrix.gates.package_gate` over the same inputs sees the same
answer restated, never a second opinion.

The evidence manifest: scope, totality, and the siblings it binds
------------------------------------------------------------------

The evidence manifest is the package's own binder: the requested scope and
the member scope the expansion actually collected, whether that scope is
total (:need:`SEG-SREQ-039`), the current revision, and a relative filename
reference to each of the other three documents. Scope (:need:`SEG-SREQ-037`) and
totality live here, on the package as a whole, rather than on the coverage
report — the coverage report's eight typed findings are exactly, and only, the
gate's own findings, and growing them to carry scope too would blur that.

The manifest also records the run bundles the package used, in the property
``runBundles``: a sorted list, without repeats, of the digests (``sha256:`` and
64 hex digits) of every run bundle that supplied a test outcome in the member
scope (:need:`SEG-SREQ-226`). A bundle counts when one of its outcomes is in
scope, an outcome that the gate set aside as stale included, because the
package says which evidence it looked at. A bundle with no outcome in scope is
not listed. With the digests, a reader can fetch the same bundles, build the
same evidence again and compute the verdict again.

The digests stand beside the design root and are not part of it. The root
binds the design alone, so a package over the same design, scope and revision
has the same root with one run or with two. The digest of the package covers them
(`The digest of the package`_), but nobody signs which bundles were used. The property is optional in the manifest
schema, so a package written before run bundles were recorded still reads; the
generator always writes it.

In the same way, the property ``documentationBuilds`` lists the digest of every
documentation build that the records were read from (:need:`SEG-SREQ-437`). The
digest covers the whole folder of the build, with the two files that name its
commit. This property is optional in the schema too.

The property ``lastAct`` names the last act of affirmation in the chain of the case
(:need:`SEG-SREQ-472`). Each act names the one before it, so this one hash stands for every
affirmation up to the moment of the proof, and for their order. It stands beside the design
root too: an affirmation of a link outside the scope does not change the root. The act has
to be committed, because an act without a commit can still get another name
(:need:`SEG-SREQ-473`). Publish the case before you make the proof. If you make the proof
first and :cmd:`case rechain` then puts the act behind the act of another person, the proof
names an act that the case does not hold any more.

A package is checkable only while its bundles can be fetched. Whoever keeps the
bundles has to keep each one as long as a package cites it. That is a rule of
operation, not of the tool.
The single ``revision`` is the one source revision a single-repository
layout has (ADR-0002), where a multi-repository layout would anchor one
per repository.

The rules in the package
------------------------

A package holds the rules that decided, as the files ``core.lp`` and ``verdict.lp`` with
their exact bytes. The field ``rules`` of the evidence manifest names each file and claims
its source: ``affirmatrix`` for ``core.lp``, and ``case`` for ``verdict.lp``. A person can read what was decided, and by which
rules, without the case and without this version of affirmatrix.

The field ``designEdgeStates`` of the manifest records the state of each design edge. The
starter rules block each edge that is not active. The rules of a project can accept
one, and the verifier needs its state to judge again.

The design root does not cover the rules. It says what the design is, not how it was
judged. The snapshot identifier covers the rules (:doc:`proof-scope`).

The digest of the package
-------------------------

The field ``files`` of the manifest lists every other file of the package with the SHA-256 of
its bytes, sorted by name (:need:`SEG-SREQ-534`). The digest of the package is the SHA-256 of
the manifest itself, written ``sha256:`` and 64 small hexadecimal digits. So this one value
covers every byte of the package. ``sha256sum evidence_manifest.jsonld`` gives the same digits
without affirmatrix.

The manifest cannot hold its own digest. :cmd:`proof generate` prints it, and
:class:`~affirmatrix.proof.Package` gives it as ``digest``. It protects the package only if it
reaches the assessor on another way than the package. :doc:`proof-verifier` says what it shows
and what it does not show.

The field ``versions`` records the versions of affirmatrix and of clingo, which evaluated the
rules (:need:`SEG-SREQ-536`). The version of affirmatrix is what ``affirmatrix --version``
prints. An installation from a working tree can give a development version, and this version
does not name a commit.

The snapshot identifier and the design root cover neither field. The same case, judged with
another version, is the same proof. But its digest is another one.

A link to an absent item
------------------------

With the starter rules, a strong link with an absent end blocks. The rules of a project
can accept it. ``assemble`` still makes no package: after the judgement, it raises
:class:`~affirmatrix.proof.ScopeError` and names the link (:need:`SEG-SREQ-533`). There is
no content to record for the absent item, so nobody could check the package.

Persisting a package
------------------------

``persist`` writes the four documents and the two files of rules through
:meth:`affirmatrix.case.AffirmationStore.write_package`, under
``proofs/{snapshot_id}/``. It validates all documents against the case's own schemas
before it writes the first file. So a case with an old schema copy refuses the whole
package, and the message names :cmd:`case refresh`.

It writes the manifest last (:need:`SEG-SREQ-535`). A directory without a manifest is no
package, so nobody can read a package whose generation broke off.

The directory can already hold a package with other content. ``persist`` first writes all new
content to temporary files. Only then it deletes the old manifest and renames the files, the
manifest last. So a full disk leaves the old package as it was.

``persist`` refuses a directory with a file that does not belong to a package, for example the
temporary file of a killed command. The manifest would not list this file. It also refuses a
link or a directory in the place of a file. Both refusals come before the first change.

The four schemas are seeded into a
fresh case alongside the record schemas already there. Generation changes nothing about the
graph it read or the store's node, edge and review-event streams — every
document lands under its own snapshot directory and nowhere else.

The read face
-----------------

:meth:`~affirmatrix.case.AffirmationStore.read_proof_document` reads one
document back, validated against the case's own schemas and refusing
rather than skipping — the same :need:`SEG-SREQ-053` discipline every other read
here keeps. :meth:`~affirmatrix.case.AffirmationStore.read_package` reads
all four of one snapshot at once, refusing the whole package if any one is
missing or invalid: a package short one document is not a smaller package,
it is not one. A case whose own ``schema/`` directory predates these four
kinds refuses to read them through the same "no schema declared for this
kind" path the write face already used while the four schemas did not
exist yet — writing to such a case seeds them on the next call; reading
never seeds anything.

:func:`~affirmatrix.proof.read_package` reads the four documents of a package
from any directory, with no case. It checks each one against the schemas that the
tool carries and refuses a package that is short a document or holds one that is
not valid. :func:`~affirmatrix.proof.summarize` states what such a package
records, and :func:`~affirmatrix.proof.verify` checks it. :doc:`proof-verifier`
describes the checks.

Refusal
-----------

:class:`~affirmatrix.proof.GenerationRefused` is raised at exactly one
place — inside ``assemble``, the moment :func:`~affirmatrix.proof.check_readiness`
comes back with a blocked report — and nowhere else. It carries the
judgement as two typed attributes rather than only in its message: ``scope``
(the collected :class:`~affirmatrix.proof.Scope` — its snapshot id and the
requested and member identifiers it was collected for) and
``coverage_report`` (the gate's own report, unchanged), so a caller can
render every diagnostic instead of parsing a string. Named without the
``Error`` suffix every other refusal in this codebase carries: this is the
gate's own verdict acted on (:need:`SEG-SYS-008`), not an input the generator
failed to make sense of.

Both halves of :need:`SEG-SREQ-046` hold by construction. Nothing is built in
memory: the raise happens before any document body exists, so a blocked
scope never has a ``DesignConsistencyProof`` or an ``EvidenceManifest`` to
discard. Nothing is written to disk: ``persist`` is the only function that
touches the store, and it is never reached for a blocked scope — a
``Package`` cannot represent one — so ``write_proof_document`` never runs
and never creates even the snapshot directory a first write would
otherwise seed.

:need:`SEG-SREQ-048`'s boundary — only a blocked scope is ever refused — is a
statement about *kind*, not only about when: an absent or non-Requirement
requested identifier raises :class:`~affirmatrix.proof.ScopeError` from
scope collection, and an outcome confirming more than one in-scope
specification raises a plain ``ValueError`` from a document builder.
Neither is a :class:`~affirmatrix.proof.GenerationRefused`, and
``GenerationRefused`` is never one of them — a refusal is the gate's
verdict acted on; an error is an input this generator cannot even judge,
and the two never share a base beyond ``Exception``.
