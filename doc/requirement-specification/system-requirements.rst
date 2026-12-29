System Requirements
===================

The system requirements are blackbox claims about affirmatrix as a whole:
each says what the tool does, never how or by which part. Every software
requirement refines one of them. None of them carries an implementation or a
test of its own — a system requirement is discharged by the requirements
beneath it, wherever those live in this document.

Test evidence means the test outcomes of a run and the edges that tie each
outcome to a specification and to the implementations it witnesses. The case
keeps none of it. affirmatrix builds it again from identified run bundles each
time a verdict needs it.

.. sys:: Content-anchored evidence graph
   :id: SEG-SYS-001
   :refines: SEG-UN-008

   affirmatrix shall build the evidence graph from node and edge records,
   deriving every node hash, edge hash, and design root solely from the nodes'
   declared types and their content in each type's canonical form, and from
   the edges' declared endpoints and types, reproducibly across runs.

.. sys:: Transitive requirement satisfaction
   :id: SEG-SYS-002
   :refines: SEG-UN-019

   Where the starter rules apply, affirmatrix shall determine the
   satisfaction of every requirement in the graph by transitive closure over
   the refines relation.

.. sys:: Suspicion derived from current content
   :id: SEG-SYS-003
   :refines: SEG-UN-011

   affirmatrix shall derive whether each strong edge is active or suspect from
   its endpoints' current content measured against the content it was affirmed
   against, and from the states of the strong edges it depends on.

.. sys:: Affirmation is a recorded human judgement
   :id: SEG-SYS-004
   :refines: SEG-UN-048

   affirmatrix shall record each affirmation as a human judgement bound to the
   content of both edge endpoints at the moment the judgement was made.

.. sys:: Self-verifiable evidence packages
   :id: SEG-SYS-005
   :refines: SEG-UN-025, SEG-UN-091

   affirmatrix shall generate, for a defined scope and without altering the
   graph, an evidence package whose claims are verifiable by recomputation
   from the package's own contents.

.. sys:: Gates block on unmet conditions
   :id: SEG-SYS-006
   :refines: SEG-UN-022

   While any condition of a gate is unmet, affirmatrix shall report the action
   that gate guards as blocked.

.. sys:: The graph persists as hashes and references
   :id: SEG-SYS-007
   :refines: SEG-UN-044

   affirmatrix shall persist the evidence graph as hashes and references,
   never as the content those hashes cover.

.. sys:: Blocked scopes are refused
   :id: SEG-SYS-008
   :refines: SEG-UN-024

   If the proof gate reports a scope as blocked, then affirmatrix shall refuse
   to generate an evidence package for that scope.

.. sys:: One built-in graph vocabulary
   :id: SEG-SYS-009

   affirmatrix shall determine node kinds, edge kinds, and which edges
   propagate suspicion from a single built-in vocabulary that no configuration
   redefines.

.. sys:: Operable from the command line
   :id: SEG-SYS-010
   :refines: SEG-UN-085

   affirmatrix shall make every workflow it performs operable from its command
   line, with the outcome of each invocation distinguishable by its exit
   status.

.. sys:: Affirmation state changes only by the operator's act
   :id: SEG-SYS-011
   :refines: SEG-US-010

   affirmatrix shall change the recorded affirmation state only as the direct
   result of an act the operator performs.

.. sys:: Test evidence comes from identified run bundles at verdict time
   :id: SEG-SYS-013
   :refines: SEG-UN-026, SEG-UN-080

   affirmatrix shall take the test evidence of every verdict, at the time of
   that verdict, from identified run bundles alone.

.. sys:: An affirmation's maker and time are reported from the case history
   :id: SEG-SYS-014
   :refines: SEG-UN-037

   affirmatrix shall report, for an affirmed edge, who made its last
   affirmation and when, as the history of the case records them.

.. sys:: A node's current content is compared with its recorded hashes
   :id: SEG-SYS-015
   :refines: SEG-UN-014

   affirmatrix shall report, for a node of the graph, whether its current
   content matches each content hash the case recorded for it.

.. sys:: The rules of the case decide
   :id: SEG-SYS-016
   :refines: SEG-UN-105

   affirmatrix shall decide with the rules that a case names, and with no other
   rules, what is satisfied and what blocks a proof.

.. sys:: A changed package is found with its digest
   :id: SEG-SYS-017
   :refines: SEG-UN-110

   When it is given the expected digest of an evidence package, affirmatrix
   shall report whether every file of the package is unchanged since this
   digest was made.
