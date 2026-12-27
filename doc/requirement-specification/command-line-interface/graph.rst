Graph
=====

The verbs that judge the graph.

.. sreq:: The operator judges the graph's consistency and every edge's state
   :id: SEG-SREQ-076
   :refines: SEG-SYS-010, SEG-UN-011

   The command-line interface shall let the operator judge whether a
   record stream forms a graph and derive the state of every edge in it,
   each as its own verb.

.. sreq:: graph check reports what the builder knows
   :id: SEG-SREQ-077
   :refines: SEG-SREQ-076, SEG-UN-008

   The command-line interface shall have :cmd:`graph check` report node and edge
   counts by kind and the count of pending strong edges, never a count of
   dangling endpoints.

.. sreq:: An unbuildable current stream is graph check's verdict
   :id: SEG-SREQ-078
   :refines: SEG-SREQ-077, SEG-UN-010

   If :cmd:`graph check` cannot build a graph from the records it is given, then
   the command-line interface shall exit with status 1, its negative
   verdict.

.. sreq:: A refused graph check prints no counts
   :id: SEG-SREQ-079
   :refines: SEG-SREQ-077, SEG-UN-010

   If :cmd:`graph check` refuses, then the command-line interface shall render
   that refusal's report with no count of anything.

.. sreq:: graph status derives every strong edge's state from both streams
   :id: SEG-SREQ-080
   :refines: SEG-SREQ-076, SEG-UN-055, SEG-UN-060, SEG-UN-072, SEG-UN-076

   The command-line interface shall have :cmd:`graph status` report, for every
   strong edge, the state the suspect detector derives for it from the
   recorded and the current record sources.

.. sreq:: An unbuildable current stream is graph status's precondition
   :id: SEG-SREQ-081
   :refines: SEG-SREQ-080, SEG-UN-010

   If :cmd:`graph status` cannot build a graph from the current stream it is
   given, then the command-line interface shall exit with status 2, a
   request it could not judge.

.. sreq:: Pending edges do not affect graph status's verdict
   :id: SEG-SREQ-082
   :refines: SEG-SREQ-080, SEG-UN-012

   While the only edges :cmd:`graph status` reports as not active are pending,
   and no recorded strong edge that has been affirmed is absent from the current
   stream, the command-line interface shall exit with status 0, its positive
   verdict.

.. sreq:: Graph status's negative verdict names the suspect states and broken
   :id: SEG-SREQ-083
   :refines: SEG-SREQ-080, SEG-UN-012

   While :cmd:`graph status` reports any edge as directly outdated, transitively
   suspect, doubly outdated, or broken, or counts an edge of kind Confirms,
   Witnesses or Excuses that touches an absent node, the command-line
   interface shall exit with status 1, its negative verdict.

.. sreq:: graph status lists an edge that has vanished
   :id: SEG-SREQ-137
   :refines: SEG-SREQ-080, SEG-UN-033

   The command-line interface shall have :cmd:`graph status` list, without a
   state, every recorded edge that is absent from the current stream.

.. sreq:: An affirmed edge that has vanished turns graph status's verdict
   :id: SEG-SREQ-138
   :refines: SEG-SREQ-080, SEG-UN-012

   If a recorded strong edge that has been affirmed is absent from the current
   stream, then the command-line interface shall have :cmd:`graph status` exit
   with status 1, its negative verdict.

.. sreq:: A vanished edge that was never affirmed does not affect graph status's verdict
   :id: SEG-SREQ-380
   :refines: SEG-SREQ-080, SEG-UN-012

   The command-line interface shall leave a recorded edge that has never been
   affirmed and is absent from the current stream out of :cmd:`graph status`'s
   verdict.

.. sreq:: graph status says whether a vanished edge was affirmed
   :id: SEG-SREQ-381
   :refines: SEG-SREQ-137, SEG-UN-033

   Where :cmd:`graph status` lists a recorded edge that is absent from the
   current stream, the command-line interface shall state whether that edge has
   been affirmed.

.. sreq:: graph status reports the test evidence apart
   :id: SEG-SREQ-210
   :refines: SEG-SREQ-080, SEG-UN-013

   The command-line interface shall have :cmd:`graph status` report the test
   evidence apart from the strong edges, with the count of test outcomes
   recorded at the current revision, the count of test outcomes recorded at
   another revision, and the count of edges of kind Confirms, Witnesses or
   Excuses that touch an absent node.

.. sreq:: graph check says which stream it checked
   :id: SEG-SREQ-291
   :refines: SEG-SREQ-076, SEG-UN-009

   The command-line interface shall have :cmd:`graph check` report whether it
   checked the case or the current stream the operator gave, and name what
   it checked by its location: the root of the case, or the location of
   the current stream the operator gave.
