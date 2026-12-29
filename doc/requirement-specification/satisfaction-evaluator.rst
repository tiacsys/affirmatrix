Satisfaction Evaluator
======================

The satisfaction evaluator answers one question about every requirement in
the graph: is it satisfied? Its requirements give the two rules that answer it
— one for a requirement nothing refines, one for a requirement something
refines — together with the properties that make the answer worth having. It
reads the whole graph rather than a scope, it repeats, and it changes
nothing.

The rules are a program that a person can read, not a part of the Python code
(ADR-0021). The entry point ``satisfied`` is the name under which the program
gives its answer for a requirement.

A skipped outcome is the runner's statement that the test did not run under
one configuration. It adds no evidence and takes none away. A specification
that every run skipped has no evidence, so its leaf is not satisfied.

.. sreq:: Leaf satisfaction rule
   :id: SEG-SREQ-006
   :refines: SEG-SYS-002, SEG-UN-084

   The satisfaction evaluator shall report a leaf requirement as satisfied
   when, and only when, it carries at least one active verifies edge, at least
   one active implements edge, and every test specification named by a
   verifies edge — whatever that edge's own state — has at least one
   confirming outcome whose result is not skipped, and every confirming
   outcome whose result is not skipped either passed or is excused by a
   waiver.

.. sreq:: Non-leaf satisfaction rule
   :id: SEG-SREQ-007
   :refines: SEG-SYS-002

   The satisfaction evaluator shall report a non-leaf requirement as satisfied
   when, and only when, every requirement refining it is satisfied and every
   verifies or implements edge it carries is active, regardless of whether the
   outcomes of the specifications those edges name have passed.

.. sreq:: Satisfaction is evaluated over the whole graph
   :id: SEG-SREQ-008
   :refines: SEG-SYS-002

   The satisfaction evaluator shall determine satisfaction from the whole
   graph, never from a subset of it.

.. sreq:: Verdicts repeat
   :id: SEG-SREQ-009
   :refines: SEG-SYS-002

   The satisfaction evaluator shall produce the same verdict for the same
   graph on every evaluation.

.. sreq:: Evaluation leaves the graph unchanged
   :id: SEG-SREQ-010
   :refines: SEG-SYS-002

   The satisfaction evaluator shall leave the graph unchanged when evaluating
   it.

.. sreq:: An outcome without a witnessed implementation is not a confirming outcome
   :id: SEG-SREQ-355
   :refines: SEG-SYS-002, SEG-UN-084

   The satisfaction evaluator shall count a test outcome as a confirming
   outcome of a test specification only when the outcome has a Confirms
   edge to that specification and a Witnesses edge to an implementation.

.. sreq:: The rules of satisfaction are in one file of the package
   :id: SEG-SREQ-498
   :refines: SEG-SYS-002, SEG-UN-102

   The satisfaction evaluator shall hold the rules that decide satisfaction in
   one file of the installed package, in the form in which it evaluates them.

.. sreq:: The entry point satisfied gives the satisfied requirements
   :id: SEG-SREQ-499
   :refines: SEG-SYS-002

   The satisfaction evaluator shall report a requirement as satisfied when,
   and only when, the rules that it evaluates derive the entry point
   ``satisfied`` for that requirement.

.. sreq:: Satisfaction of a deep refinement tree
   :id: SEG-SREQ-500
   :refines: SEG-SYS-002

   The satisfaction evaluator shall determine the satisfaction of every
   requirement in a graph with up to 5,000 levels of refinement.
