Suspect Detector
================

The suspect detector compares what was recorded against what is current and
derives each edge's state from the difference. Its requirements enumerate the
four states that comparison yields, fix the two record sources it may derive
them from — binding the recorded one to the affirmation store — and cover the
case where an endpoint has disappeared from source entirely. Because the
states are derived on every run rather than stored, suspicion raised by a
descendant clears itself once that descendant is affirmed again — no separate
act is needed, and none is offered.

The states come from rules in a program that a person can read (ADR-0021). The
suspect detector compares the content before the rules run and gives them only
the result of the comparison, so no hash enters the rules. The rules are the
same for every project.

An edge *depends on* the strong edges that point at its source node, then on
the strong edges that point at their source nodes, and so on down the graph.
The strong edges are those of kind Refines, Verifies and Implements. An example
is a requirement A that refines B, and a test that verifies A. The edge from A
to B depends on the edge from the test to A.

So suspicion goes up and never down. If the content of a node changes, each
affirmed edge that touches the node is outdated, on both sides of the node.
Farther up, each affirmed edge that depends on one of these edges is suspect.
Farther down, no edge changes its state. An edge that is pending or broken has
the same effect on the edges that depend on it, because it is not active.

Each edge has exactly one state. If a node of the edge is absent, the edge is
broken, and nothing else is judged. If both nodes are there, the edge is
pending without an affirmed hash. With one, the comparison and the edges that
it depends on give one of the other four states.

.. sreq:: Direct outdatedness
   :id: SEG-SREQ-011
   :refines: SEG-SYS-003, SEG-UN-055, SEG-UN-056, SEG-UN-060, SEG-UN-072, SEG-UN-076

   While an affirmed edge's endpoint content differs from the content recorded
   at its last affirmation and every strong edge it depends on is active, the
   suspect detector shall report that edge as directly outdated.

.. sreq:: Transitive suspicion
   :id: SEG-SREQ-012
   :refines: SEG-SYS-003, SEG-UN-055, SEG-UN-056, SEG-UN-060

   While an affirmed edge's endpoint content matches the content recorded at
   its last affirmation and any strong edge it depends on is not active, the
   suspect detector shall report that edge as transitively suspect.

.. sreq:: Outdated on both counts
   :id: SEG-SREQ-013
   :refines: SEG-SYS-003, SEG-UN-056

   While an affirmed edge's endpoint content differs from the content recorded
   at its last affirmation and any strong edge it depends on is not active,
   the suspect detector shall report that edge as doubly outdated.

.. sreq:: Active edges
   :id: SEG-SREQ-014
   :refines: SEG-SYS-003

   While an affirmed edge's endpoint content matches the content recorded at
   its last affirmation and every strong edge it depends on is active, the
   suspect detector shall report that edge as active.

.. sreq:: State derives from a recorded and a current record source
   :id: SEG-SREQ-015
   :refines: SEG-SYS-003

   The suspect detector shall derive each edge's state from a recorded record
   source and a current record source alone.

.. sreq:: The recorded source is the affirmation store
   :id: SEG-SREQ-054
   :refines: SEG-SYS-003

   The suspect detector shall take its recorded record source from the
   affirmation store.

.. sreq:: Edges to absent nodes are broken
   :id: SEG-SREQ-017
   :refines: SEG-SYS-001, SEG-UN-033

   The suspect detector shall report every edge touching a node that is absent
   from the current records as broken.

.. sreq:: Edges without an affirmed hash are pending
   :id: SEG-SREQ-507
   :refines: SEG-SYS-003, SEG-UN-011

   While the current records hold both nodes of an edge and the affirmation
   store supplies no affirmed hash for that edge, the suspect detector shall
   report that edge as pending.

.. sreq:: Derivation leaves affirmations untouched
   :id: SEG-SREQ-034
   :refines: SEG-SYS-011

   The suspect detector shall leave recorded affirmations unchanged when it
   derives edge states.

.. sreq:: An edge that comes back keeps its last affirmation
   :id: SEG-SREQ-469
   :refines: SEG-SYS-003, SEG-SREQ-461

   Where the current stream has an edge that the case no longer holds and
   that an act of the case affirms, the suspect detector shall derive the
   state of this edge from the hash that its last act holds.

.. sreq:: Per-hash endpoint comparison against the affirming review event
   :id: SEG-SREQ-128
   :refines: SEG-SYS-003, SEG-UN-057, SEG-UN-069

   For an edge that has been affirmed, the suspect detector shall report,
   for each named content hash of either endpoint, whether that hash's
   current digest matches the digest the affirming review event recorded
   for that endpoint, together with both digests' anchors and the source
   revision the review event recorded for that endpoint.

.. sreq:: Per-hash node comparison against the case's node record
   :id: SEG-SREQ-312
   :refines: SEG-SYS-015

   The suspect detector shall report, for each named content hash that the
   node record the case holds or the node record of the current stream
   carries, whether the current digest matches the recorded digest, differs
   from it, or exists on one side only.

.. sreq:: The rules for edge states are in one file of the package
   :id: SEG-SREQ-505
   :refines: SEG-SYS-003, SEG-UN-104

   The suspect detector shall hold the rules that decide the state of an edge
   in one file of the installed package, in the form in which it evaluates
   them.
