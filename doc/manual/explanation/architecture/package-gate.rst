The package gate
=================

The affirmation recorder's page ends with a proposal on the working tree; this
page is where that proposal is judged. The package gate answers one question
over a scope — is there anything here that should stop an evidence package
from being generated? — and answers it by producing a report, never by acting
on it. It judges and reports; it does not enforce (:need:`SEG-SYS-006`). Enforcement —
refusing to generate for a blocked scope — belongs to the proof generator's
own ``assemble`` (see :doc:`proof-package`'s "Refusal"), and above that, the
operator's.

One function, one report
-------------------------

.. code-block:: python

   from datetime import date

   from affirmatrix import drift, gates, graph
   from affirmatrix.case import AffirmationStore
   from affirmatrix.sources.store import StoreLoader

   built = graph.build(
       drift.derive(
           recorded=AffirmationStore(root="case"),
           current=StoreLoader(root="tests/fixtures/would_be_store"),
       )
   )
   report = gates.package_gate(
       built, evaluation_date=date.today(), current_revision=current_repository_revision
   )

   if report.blocked:
       for diagnostic in report.diagnostics:
           print(
               diagnostic.severity.value,
               diagnostic.condition,
               diagnostic.subject,
               diagnostic.detail,
           )

``evaluation_date`` is the caller's, not the gate's: ``package_gate`` never
reads the system clock itself, so a waiver's expiry is judged against
whatever "today" the caller supplies. That is what keeps the function pure —
the same caller-supplied-metadata shape the commitment layer already uses for
its snapshot metadata — and it is why the parameter is required and never
defaulted: a default of "now" would make two calls over an unchanged graph
disagree the moment a day turned over. ``current_revision`` is the same kind
of explicit input, one section below.

``package_gate`` takes the graph the caller already built and does no scope
collection of its own: it neither walks strong edges to decide what is
reachable nor filters the graph down to a requested root. Deciding what is
*in scope* before the gate sees it — :need:`SEG-SREQ-036`'s reachability walk —
belongs to the proof generator (:doc:`proof-scope`). The gate judges the graph that it
gets, and that can be the scope of one requirement or the whole graph.

The conditions are rules
------------------------

The conditions of the gate are rules in the file
``src/affirmatrix/satisfaction/verdict.lp``, together with the rules that decide what is
satisfied (:need:`SEG-SREQ-501`, :doc:`rules-engine`). A change of a condition is a
change in this one file. The Python code of the gate decides no condition. It does three
things:

1. It gives the rules the graph, the current revision and the day. The gate leaves out
   evidence links with an end that is absent from the graph.
2. It reads the findings from two entry points. ``blocks(Item, Reason)`` is a finding
   that blocks (:need:`SEG-SREQ-502`). ``note(Item, Reason)`` is a finding that only
   informs (:need:`SEG-SREQ-503`).
3. It puts each finding in its place in the report.

The item is the identifier of a node, ``link("FROM", "Type", "TO")`` or the constant
``scope``. If the report has no place for a finding, the gate raises
:class:`~affirmatrix.satisfaction.RulesError` and gives no report
(:need:`SEG-SREQ-504`). That is so for an item in another form, for an item that is absent
from the graph, and for a reason of affirmatrix that does not fit the item.

A reason of affirmatrix that states a fact must also be true (:need:`SEG-SREQ-554`). The gate
compares it with the graph, for example the revision of an outcome that a rule calls stale.
So the rules of a project decide what blocks, but they cannot say something false with the
words of affirmatrix. A false note can also not remove an outcome from the package. That the
coverage is incomplete is a judgement, and the gate does not check it.

The argument ``rules`` of ``package_gate`` replaces the rules of the file. The proof commands
give it the rules that the case names (:doc:`rules-engine`). The rules of affirmatrix use
only the texts of :class:`~affirmatrix.gates.Condition` as reasons. The rules of a project
can also use a text of their own. The report shows it unchanged, after the findings
of affirmatrix (:need:`SEG-SREQ-517`).

Eight findings, two derived views
---------------------------------

:class:`~affirmatrix.gates.CoverageReport` holds eight typed findings: the
non-active worklist, the coverage gaps, the stale outcomes, the discarded outcomes,
the failing outcomes not excused by a valid waiver, the failing outcomes that are, the
skipped outcomes, and whether the design set is empty. It also holds the severity that
the rules gave to each finding. It computes two views: ``diagnostics``, every finding
turned into a :class:`~affirmatrix.diagnostics.Diagnostic`, and ``blocked``, whether any
of them has a severity that blocks a package.

A finding with ``blocks`` is a :attr:`~affirmatrix.diagnostics.Severity.WARNING`: it
blocks generating a package, never a commit. A finding with ``note`` is an
:attr:`~affirmatrix.diagnostics.Severity.INFO`. So the rules decide the severity. With
the rules of affirmatrix, an unready edge, a coverage gap, an empty design set and a
failing outcome without a valid waiver block. A discarded outcome, a stale outcome, a
skipped outcome and a validly excused failing outcome only inform.

Two findings can name the same outcome. An incomplete outcome that is also failing and
unwaived has a discard finding and a blocking one. Each states a different fact. A
stale outcome is the exception: see "Staleness" below.

With the rules of affirmatrix, every diagnostic's ``condition`` is one member of
:class:`~affirmatrix.gates.Condition`, a closed, eight-member vocabulary
(:need:`SEG-SREQ-064`) — never a sentence assembled for the occurrence. What varies
from one occurrence of a condition to the next travels on ``detail`` instead
(:need:`SEG-SREQ-065`): an unready edge's own state, the one condition here with
anything occurrence-specific to say. Every other finding's diagnostic
carries an empty ``detail`` — the stale finding included: the two revisions
being compared are not repeated there, since one already lives on the
outcome record and the other is the caller's own input to this call. The
vocabulary lives on :class:`~affirmatrix.gates.Condition`, in this
component, not on :mod:`affirmatrix.diagnostics`: that module is shared,
occurrence-free vocabulary with no component's conditions in it.

The worklist: every non-active strong edge
--------------------------------------------

:need:`SEG-SREQ-043` asks for every strong edge in scope that is not active, and the
gate means *every*: all five non-active states appear, pending and broken included,
neither of which affirmation can resolve — a pending edge needs a first affirmation, a
broken one needs its endpoint restored. The worklist never lists an evidence edge: the
rules name the three strong types, ``Refines``, ``Verifies`` and ``Implements``, because
an unaffirmed confirms or witnesses edge is not something a reviewer signs — it is
resolved by re-running the test, not by judgement. The list is sorted by kind, then
source, then target, so two evaluations of the same graph produce the same worklist in
the same order.

A broken edge is listed with the detail ``broken`` also when it was never
affirmed: the graph builder keeps that verdict (:doc:`graph-builder`) and does
not read it as pending.

A strong edge with an end that is absent from the graph is always broken here, whatever
its record says. So it blocks, also if the scope is only a part of the graph
(:doc:`proof-scope`). An edge to a node that exists outside the scope is not in the
graph that the gate gets, and it does not block.

An evidence edge with an absent end gives no finding of its own. It also counts for
nothing: an outcome that witnesses an absent implementation is discarded
(:need:`SEG-SREQ-355`).

Gaps land at the leaf
-----------------------

:need:`SEG-SREQ-044` says a coverage gap is reported at the requirement that lacks
coverage, never at one it refines. The rules keep two names apart. ``gap(Item)`` says
that the own links of a requirement are not sufficient. ``unsatisfied(Item)`` also
follows the children. The gate reports only ``gap``.

A requirement whose only problem is an unsatisfied child has no gap and is not listed. A
requirement with an own test or implementation whose link is not active is listed,
whether or not its children are satisfied. So a failure three levels down gives exactly
one gap, at the bottom, although every level above it is unsatisfied too.

A ``Refines`` link makes a child also if it is not active. The parent then needs no test
of its own, and the link itself blocks as an unready edge. This also holds for a link
from an absent child. No requirement states this.

An empty design set cannot be sealed
--------------------------------------

:need:`SEG-SREQ-045`: if a scope holds no ``Requirement`` node at all, the gate
reports it blocked. A graph of implementations and test specifications with
zero requirements is not vacuously ready — refusing to seal emptiness is a
judgement about what a package is for, not a property the commitment layer's
flat-sealed root could refuse on its own (the root is deliberately total: it
hashes whatever canonical set it is given). ``design_set_empty`` is this
report's own field for exactly that judgement.

Staleness (SEG-SREQ-063, SEG-SREQ-067)
------------------------------------------

``package_gate`` takes the current revision of the implementation repository
as an explicit keyword, exactly like ``evaluation_date`` — never read from
the graph, never inferred from the outcomes it judges. A ``TestOutcome``
whose recorded revision differs from it is stale. The rules treat it as absent, with
all its links, in every other rule. :func:`affirmatrix.satisfaction.evaluate` gives the
rules no current revision, so nothing is stale there.

The consequence reads the same way an absent outcome always would: a
specification whose only confirming outcome is stale is an ordinary
coverage gap, exactly as if that outcome had never been recorded; a fresh
sibling outcome keeps the specification covered. And because this holds for
every other rule, not only for coverage, a stale
outcome is equally invisible to the waiver rules below — a stale, failing
outcome is never also reported as an unwaived or excused failing
outcome, and never also as a discarded or a skipped one. It is reported exactly once, as
the stale finding. This reads past :need:`SEG-SREQ-063`'s own words, which speak
only of judging the specification a stale outcome confirms — deliberate, so
one telling of "does not count" never disagrees with another.

Waivers for failing outcomes (SEG-SREQ-129, SEG-SREQ-060, SEG-SREQ-061)
-----------------------------------------------------------------------

Every ``TestOutcome`` node whose recorded result is failed or error — a failing
outcome (:need:`SEG-SREQ-129`), whatever the outcome's own evidentiary completeness —
is judged for an excusing waiver. A passed outcome has nothing to excuse. A
skipped outcome is not excusable, and the next section says what the gate does
with it. Excusal is resolved by
walking the outcome's incoming ``Excuses`` edges (Waiver to TestOutcome, per
``case/schema/edge-excuses.schema.json``) to the Waiver record each names:
presence of that record is what counts, never the edge's own state, which an
excusal edge — evidence, like ``Confirms`` and ``Witnesses`` — can never
carry as anything but pending. An excusing edge whose Waiver record is
absent from the graph excuses nothing. If an outcome has several waivers, one
valid waiver is sufficient, and the order of the links does not matter.

Satisfaction reads waivers in another way: it accepts an expired waiver also. The
requirement then counts as satisfied, but the failing outcome still blocks the package.

A failing outcome with no valid excusing waiver is
:attr:`~affirmatrix.diagnostics.Severity.WARNING` (:need:`SEG-SREQ-060`); one validly
excused is :attr:`~affirmatrix.diagnostics.Severity.INFO` (:need:`SEG-SREQ-061`).
"Valid" is where this pass stops short of the full requirement: :need:`SEG-SREQ-059`
asks for a waiver that has **not expired and whose approver is authorised**. This gate
checks only the first half — an explicit, caller-supplied ``evaluation_date`` against
the waiver's own recorded ``expiry`` (:need:`SEG-SREQ-057`), including the last day —
because the second half needs a roster of authorised approvers that no ratified
requirement yet names. Realizing the expiry half now, rather than deferring the whole of
:need:`SEG-SREQ-059`, was the deliberate choice: it catches the common failure (a stale
waiver excusing forever) and leaves the residual risk stated here rather than hidden —
**an unexpired waiver from an approver nobody has authorised reads as validly excused
today.** :need:`SEG-SREQ-059` itself carries no ``:implements:`` marker anywhere in this
codebase for exactly that reason: marking it would claim a check this gate does not
perform. When an authorisation roster exists, the approver half joins this predicate and
the marker follows.

Skipped outcomes (SEG-SREQ-199)
-------------------------------

A skipped outcome is the runner's statement that a test did not run. It is not
a verdict on the implementation, so the gate treats it as absence of evidence.
The gate lists every skipped outcome in ``skipped_outcomes`` and reports each
one as an :attr:`~affirmatrix.diagnostics.Severity.INFO` finding
(:need:`SEG-SREQ-199`). The finding names the outcome and carries no detail. A skipped
outcome never blocks the package by itself.

A skipped outcome from another revision is therefore reported once,
as stale, and never as skipped. The rules leave a skipped outcome out of coverage
(:need:`SEG-SREQ-006`). A
leaf with a passed outcome and a skipped one is satisfied. A leaf whose only
outcome was skipped is a coverage gap, and that gap blocks.

A waiver changes none of this, because a waiver excuses a failing outcome and
no other (:need:`SEG-SREQ-129`). It adds no finding, and it does not make the skip
count as coverage. A skipped outcome that has no ``Witnesses`` edge is also
discarded, and the report then holds both INFO findings.

The coverage report as a persisted document
------------------------------------------------

An evidence package's coverage report document (see :doc:`proof-package`) is
this ``CoverageReport`` serialized whole — the same eight typed findings and
the same two derived views, restated in the shape a schema can validate.
The generator that assembles a package adds nothing to it: a reader
comparing the persisted document against a fresh call to ``package_gate``
over the same inputs sees the same answer twice, never a second opinion.
