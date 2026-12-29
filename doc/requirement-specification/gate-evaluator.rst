Gate Evaluator
==============

A gate is a set of conditions that must hold before an action may proceed.
The gate evaluator judges those conditions and reports the result; it does not
enforce it. Its requirements fix which findings block and which merely inform,
what a blocked report must contain for anyone to act on it, and one condition
that would otherwise pass in silence — a scope with nothing in it to seal.

A skipped outcome is the runner's statement that the test did not run under
one configuration. It is not a verdict on the implementation. The graph
records the skip so that it mirrors the run faithfully. The rules of
affirmatrix judge the skip as absence of evidence and report it.

A requirement that starts with "Where the rules of affirmatrix apply" describes
the rules in the installed package (:doc:`satisfaction-evaluator`). The rules of
a project can block for other reasons, or not block at all. The other
requirements on this page hold for all rules.

Waivers
-------

.. sreq:: Only a valid waiver excuses a failure
   :id: SEG-SREQ-129
   :refines: SEG-SYS-006

   Where the rules of affirmatrix apply, the gate evaluator shall let a valid
   waiver, and only a valid waiver, excuse a failing outcome, that is, an
   outcome whose result is failed or error.

.. sreq:: A waiver is valid only when unexpired and its approver is authorised
   :id: SEG-SREQ-059
   :refines: SEG-SREQ-129

   Where the rules of affirmatrix apply, the gate evaluator shall treat an
   excusing waiver as valid only when it has not expired and its recorded
   approver is authorised to grant it.

.. sreq:: An unexcused or invalidly waived failure blocks
   :id: SEG-SREQ-060
   :refines: SEG-SREQ-129

   Where the rules of affirmatrix apply, if a failing outcome is not excused
   by a valid waiver, then the gate evaluator shall report that outcome as
   blocking.

.. sreq:: A validly excused failure only informs
   :id: SEG-SREQ-061
   :refines: SEG-SREQ-129, SEG-UN-023

   Where the rules of affirmatrix apply, if a failing outcome is excused by a
   valid waiver, then the gate evaluator shall report that outcome as
   informational.

Staleness
---------

The gate decides staleness from the revision it is given.

.. sreq:: Outcomes from another revision are set aside visibly
   :id: SEG-SREQ-130
   :refines: SEG-SYS-006, SEG-UN-080

   Where the rules of affirmatrix apply, the gate evaluator shall set aside,
   in a way its report shows, every outcome recorded against a revision other
   than the current one it is given.

.. sreq:: A stale outcome is not evidence
   :id: SEG-SREQ-063
   :refines: SEG-SREQ-130

   Where the rules of affirmatrix apply, the gate evaluator shall treat an
   outcome whose recorded revision differs from the current revision it is
   given as absent when it judges the specification that outcome confirms.

.. sreq:: A stale outcome is reported
   :id: SEG-SREQ-067
   :refines: SEG-SREQ-130, SEG-UN-029

   Where the rules of affirmatrix apply, the gate evaluator shall report an
   outcome whose recorded revision differs from the current revision it is
   given as an informational finding in its report.

The report and its vocabulary
-----------------------------

.. sreq:: Every finding says where it lies, what it is, and whether it blocks
   :id: SEG-SREQ-131
   :refines: SEG-SYS-006, SEG-UN-020

   The gate evaluator shall report every finding as a diagnostic that says
   where the finding lies, under which named condition, and whether it
   blocks.

.. sreq:: Severity decides what blocks
   :id: SEG-SREQ-042
   :refines: SEG-SREQ-131

   The gate evaluator shall treat a condition reported as an error or a
   warning as blocking, and a condition reported as information as not
   blocking.

.. sreq:: Every unready edge is listed
   :id: SEG-SREQ-043
   :refines: SEG-SREQ-131, SEG-UN-030, SEG-UN-097

   Where the rules of affirmatrix apply, the gate evaluator shall list in its
   report every strong edge in scope that is not active.

.. sreq:: Gaps are reported where coverage is missing
   :id: SEG-SREQ-044
   :refines: SEG-SREQ-131, SEG-UN-030, SEG-UN-083, SEG-UN-084, SEG-UN-097

   Where the rules of affirmatrix apply, the gate evaluator shall report a
   coverage gap at the requirement that lacks coverage, never at a requirement
   that it refines.

.. sreq:: An empty design set cannot be sealed
   :id: SEG-SREQ-045
   :refines: SEG-SREQ-131

   Where the rules of affirmatrix apply, if a scope's design set is empty,
   then the gate evaluator shall report that scope as blocked.

.. sreq:: Diagnostic conditions are a closed vocabulary
   :id: SEG-SREQ-064
   :refines: SEG-SREQ-131

   The gate evaluator shall report the condition of every diagnostic as one
   member of a fixed set of named conditions.

.. sreq:: A diagnostic's condition carries no occurrence-specific detail
   :id: SEG-SREQ-065
   :refines: SEG-SREQ-131

   The gate evaluator shall keep every diagnostic's condition free of detail
   that varies by occurrence, such as which state an edge is in.

.. sreq:: A skipped outcome is reported as information
   :id: SEG-SREQ-199
   :refines: SEG-SREQ-131, SEG-UN-023

   Where the rules of affirmatrix apply, the gate evaluator shall report each
   outcome whose result is skipped as an informational finding in its report.

.. sreq:: A discarded outcome is reported as information
   :id: SEG-SREQ-356
   :refines: SEG-SREQ-131, SEG-UN-023

   Where the rules of affirmatrix apply, the gate evaluator shall report each
   outcome that the satisfaction evaluator discards as incomplete evidence as
   an informational finding in its report.

The rules
---------

The conditions of the gate are rules in a program that a person can read
(ADR-0021). The program gives its findings under two entry points: ``blocks``
for a finding that blocks a proof, and ``note`` for a finding that only
informs.

.. sreq:: The rules of the gate are in the file of the rules of satisfaction
   :id: SEG-SREQ-501
   :refines: SEG-SYS-006, SEG-UN-103

   The gate evaluator shall hold the rules that decide which findings block
   and which findings only inform in the file that holds the rules of
   satisfaction.

.. sreq:: The entry point blocks gives the blocking findings
   :id: SEG-SREQ-502
   :refines: SEG-SREQ-131, SEG-UN-022

   When the gate evaluator gives a report, the gate evaluator shall list in it
   as blocking exactly the findings that the rules derive with the entry point
   ``blocks``.

.. sreq:: The entry point note gives the informational findings
   :id: SEG-SREQ-503
   :refines: SEG-SREQ-131, SEG-UN-023

   When the gate evaluator gives a report, the gate evaluator shall list in it
   as informational exactly the findings that the rules derive with the entry
   point ``note``.

.. sreq:: A finding that the report cannot show is never dropped
   :id: SEG-SREQ-504
   :refines: SEG-SREQ-131

   If the rules derive a finding that the report cannot show, then the gate
   evaluator shall refuse to give a report.

.. sreq:: The rules of the gate cannot change the state of an edge
   :id: SEG-SREQ-506
   :refines: SEG-SYS-003, SEG-SREQ-131

   The gate evaluator shall report, for every edge that its report lists, the
   same state whatever rules it evaluates.

.. sreq:: The reason of a rule is the condition of its finding
   :id: SEG-SREQ-517
   :refines: SEG-SYS-016, SEG-SREQ-131, SEG-UN-022, SEG-UN-023

   Where a case names rules of its own, the gate evaluator shall report as the
   condition of each finding the reason that the rules give, unchanged.

Some conditions of affirmatrix state a fact about the graph, and not a judgement:

* A strong edge is not active.
* The design set is empty.
* A failing outcome is excused by a valid waiver, or it is not.
* An outcome is incomplete evidence, was skipped, or has another revision than the
  current one.

A project can use these conditions as reasons in its own rules, and it can decide
whether they block. But the reader of a report trusts the words, so the fact must be
true. That the coverage of a requirement is incomplete is a judgement, and each
project makes its own.

.. sreq:: A finding that states a false fact is refused
   :id: SEG-SREQ-554
   :refines: SEG-SYS-016, SEG-SREQ-131, SEG-UN-106

   If the rules derive a finding whose reason is a condition of affirmatrix that
   states a fact, and the fact is not true for the item of the finding, then the
   gate evaluator shall refuse to give a report, naming the item and the reason.
