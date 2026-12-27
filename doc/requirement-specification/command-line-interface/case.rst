Case
====

The verbs that act on a case.

A case written before ADR-0013 can hold test outcome nodes and evidence edges.
The first :cmd:`case sync` after the change removes them. The case needs no
other migration step, and its verdicts do not depend on them.

.. sreq:: A case is brought into being, inspected, synced, refreshed, and trimmed
   :id: SEG-SREQ-069
   :refines: SEG-SYS-010

   The command-line interface shall let the operator bring a case into
   being, inspect it, mirror the current stream into it, refresh its
   schema copy, and remove named records from it, each as its own verb.

.. sreq:: case init creates a case
   :id: SEG-SREQ-070
   :refines: SEG-SREQ-069

   The command-line interface shall have :cmd:`case init` create a case's
   layout, schema set and project layer, succeeding without altering any
   of them when the case root it is given already carries them.

.. sreq:: case init writes the namespace it is given
   :id: SEG-SREQ-412
   :refines: SEG-SREQ-070, SEG-UN-010

   When :cmd:`case init` creates a project layer, the command-line interface
   shall write the namespace that the operator gives into it or, if none
   is given, refuse and exit with status 2, a request it could not
   judge.

.. sreq:: case init writes the version of the schema
   :id: SEG-SREQ-497
   :refines: SEG-SREQ-070, SEG-SREQ-495

   When :cmd:`case init` creates a project layer, the command-line interface
   shall write the schema version that the configuration loader reads into it.

.. sreq:: case init never changes the namespace of a case
   :id: SEG-SREQ-414
   :refines: SEG-SREQ-070, SEG-UN-010

   If :cmd:`case init` is given a namespace other than the one that the project
   layer states, then the command-line interface shall change nothing
   and exit with status 2, a request it could not judge.

.. sreq:: A new case does not record the local layer
   :id: SEG-SREQ-415
   :refines: SEG-SREQ-070, SEG-UN-088

   The command-line interface shall have :cmd:`case init` and
   :cmd:`config locate` make git ignore the local layer in the repository of the
   case, and keep every other rule of the ignore file.

.. sreq:: case check reports a case's five judgements
   :id: SEG-SREQ-071
   :refines: SEG-SREQ-069, SEG-UN-008

   The command-line interface shall have :cmd:`case check` report the case's
   layout, its schema set — naming any schema missing rather than
   supplying one — its record counts, the files of its configuration, and
   whether its configured inputs are readable.

.. sreq:: case sync writes the derived stream
   :id: SEG-SREQ-072
   :refines: SEG-SREQ-069, SEG-UN-005

   The command-line interface shall write, in response to :cmd:`case sync`, the
   derived stream the suspect detector produces from both record sources,
   never the current stream a producer supplies unmodified.

.. sreq:: Syncing never requests a demotion
   :id: SEG-SREQ-073
   :refines: SEG-SREQ-072

   The command-line interface shall never request the demotion of an edge
   when writing :cmd:`case sync`'s derived stream to the case.

.. sreq:: An unbuildable current stream stops case sync without a write
   :id: SEG-SREQ-136
   :refines: SEG-SREQ-072, SEG-UN-006

   If :cmd:`case sync` cannot build the current stream it is given, or cannot
   build a graph from it, then the command-line interface shall write
   nothing to the case and exit with status 2, a request it could not
   judge.

.. sreq:: case sync removes the edges that have vanished
   :id: SEG-SREQ-074
   :refines: SEG-SREQ-072, SEG-UN-007

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall remove from the case every recorded strong edge that is
   absent from the current stream, naming each and stating whether it had been
   affirmed.

.. sreq:: case sync writes all or nothing
   :id: SEG-SREQ-212
   :refines: SEG-SREQ-072, SEG-UN-006

   If a record of the derived stream does not validate against the case's schema
   copy, then the command-line interface shall write nothing to the case in
   response to :cmd:`case sync` and exit with status 2, a request it could not
   judge.

.. sreq:: case sync clears the test evidence a case holds
   :id: SEG-SREQ-228
   :refines: SEG-SREQ-072

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall remove from the case every test outcome node and every edge
   of kind Confirms, Witnesses or Excuses that the case holds, naming each.

.. sreq:: case sync removes the nodes that have vanished
   :id: SEG-SREQ-382
   :refines: SEG-SREQ-072

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall remove from the case every recorded node that is absent from
   the current stream, other than a test outcome node or a waiver node, naming
   each.

.. sreq:: case sync leaves every review event unchanged
   :id: SEG-SREQ-383
   :refines: SEG-SREQ-072

   The command-line interface shall leave every review event of the case
   unchanged in response to :cmd:`case sync`.

.. sreq:: case sync states what it did to the nodes
   :id: SEG-SREQ-395
   :refines: SEG-SREQ-072, SEG-UN-005

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall state how many nodes the sync added to the case, how many
   nodes it wrote with a changed content hash, how many nodes it removed, and
   how many nodes the case holds.

.. sreq:: case sync states what it did to the edges
   :id: SEG-SREQ-396
   :refines: SEG-SREQ-072, SEG-UN-005

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall state how many edges the sync added to the case, how many
   edges it removed, how many edges it wrote with a changed state, and how many
   edges the case holds.

An edge is affirmable when :need:`SEG-SREQ-027` and :need:`SEG-SREQ-056` let
an affirmation be accepted for it.

.. sreq:: case sync states what needs an affirmation
   :id: SEG-SREQ-397
   :refines: SEG-SREQ-072, SEG-UN-098

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall state how many affirmable edges the case holds and, if there
   is at least one, the command that lists them, with the options that select
   the same case and the same inputs.

.. sreq:: case sync prints its counts after the removals
   :id: SEG-SREQ-398
   :refines: SEG-SREQ-395, SEG-SREQ-396, SEG-SREQ-397

   The command-line interface shall print the counts of :cmd:`case sync` after
   every record that it names as removed.

.. sreq:: case sync names the configuration it used
   :id: SEG-SREQ-399
   :refines: SEG-SREQ-072, SEG-UN-005

   When :cmd:`case sync` has written the derived stream, the command-line
   interface shall name the project layer it used and, where it exists,
   the local layer.

.. sreq:: case remove takes only what its selector names
   :id: SEG-SREQ-075
   :refines: SEG-SREQ-069, SEG-UN-032

   The command-line interface shall remove, in response to :cmd:`case remove`,
   only the edge records its selector names.

.. sreq:: The schema copy is refreshed on request
   :id: SEG-SREQ-141
   :refines: SEG-SREQ-069, SEG-UN-043

   The command-line interface shall let the operator request the refresh of
   a case's schema copy, rendering the differences the affirmation store
   reports.

.. sreq:: case check says why the inputs cannot be read
   :id: SEG-SREQ-290
   :refines: SEG-SREQ-069, SEG-UN-006, SEG-UN-010

   If the configured inputs cannot be read, then the command-line interface shall
   have :cmd:`case check` report the reason the library gave, in the
   human-readable and in the machine-readable rendering.
