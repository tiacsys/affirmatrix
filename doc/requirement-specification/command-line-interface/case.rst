Case
====

The verbs that act on a case.

A case written before ADR-0013 can hold test outcome nodes and evidence edges.
The first :cmd:`case sync` after the change removes them. The case needs no
other migration step, and its verdicts do not depend on them.

.. sreq:: A case is brought into being, inspected, synced, refreshed, trimmed, rechained and upgraded
   :id: SEG-SREQ-069
   :refines: SEG-SYS-010

   The command-line interface shall let the operator bring a case into
   being, inspect it, mirror the current stream into it, refresh its
   schema copy, remove named records from it, put its acts in one line, and
   upgrade it from the earlier format, each as its own verb.

.. sreq:: case init creates a case
   :id: SEG-SREQ-070
   :refines: SEG-SREQ-069

   The command-line interface shall have :cmd:`case init` create a case's
   layout, schema set and project layer, succeeding without altering any
   of them when the case root it is given already carries them.

.. sreq:: case init writes the namespace it is given
   :id: SEG-SREQ-412
   :refines: SEG-SREQ-070

   When :cmd:`case init` creates a project layer, the command-line interface
   shall write the namespace that the operator gives into it or, if none
   is given, refuse and exit with status 2, a request it could not
   judge.

.. sreq:: case init writes the version of the schema
   :id: SEG-SREQ-497
   :refines: SEG-SREQ-070, SEG-SREQ-495

   When :cmd:`case init` creates a project layer, the command-line interface
   shall write the schema version that the configuration loader reads into it.

.. sreq:: case init gives a new case its own rules
   :id: SEG-SREQ-584
   :refines: SEG-SREQ-070, SEG-SYS-016, SEG-UN-105

   When :cmd:`case init` creates a project layer, the command-line interface
   shall write a copy of the starter rules into the case, unless the case
   holds the file, and name this file in the project layer as the rules of the
   case.

.. sreq:: case init offers rules to a case that names none
   :id: SEG-SREQ-585
   :refines: SEG-SREQ-070, SEG-SYS-016, SEG-UN-105

   If :cmd:`case init` is given a case whose project layer names no rules, then
   the command-line interface shall write a copy of the starter rules into the
   case, unless the case holds the file, and show the entry of the project
   layer that names this file.

.. note::

   From then on, the file belongs to the project. No command changes it.

.. sreq:: case init never changes the namespace of a case
   :id: SEG-SREQ-414
   :refines: SEG-SREQ-070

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
   :refines: SEG-SREQ-069, SEG-UN-004, SEG-UN-008

   The command-line interface shall have :cmd:`case check` report the case's
   layout, its schema set — naming any schema missing rather than
   supplying one — its record counts, the files of its configuration, and
   whether its configured inputs are readable.

.. sreq:: case check reports the chain of acts and records that it cannot read
   :id: SEG-SREQ-466
   :refines: SEG-SREQ-071

   The command-line interface shall have :cmd:`case check` report the last
   act of the chain or, if the acts or the records of the case cannot be
   read, the reason, and exit in this case with status 1, its negative
   verdict.

.. sreq:: case sync writes the derived stream
   :id: SEG-SREQ-072
   :refines: SEG-SREQ-069, SEG-UN-005

   The command-line interface shall write, in response to :cmd:`case sync`, the
   derived stream the suspect detector produces from both record sources,
   never the current stream a producer supplies unmodified.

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
   :refines: SEG-SREQ-071, SEG-UN-006, SEG-UN-010

   If the configured inputs cannot be read, then the command-line interface shall
   have :cmd:`case check` report the reason the library gave, in the
   human-readable and in the machine-readable rendering.

Several people affirm at the same time
--------------------------------------

Two people can start from the same case and each affirm links. Their acts then name
the same act before them. The person who publishes second rebases their own commits,
and git runs :cmd:`case rechain` after each commit that it replays:

.. code-block:: console

   $ git fetch
   $ git rebase '@{upstream}' --exec 'affirmatrix case rechain --case . && git add --all && git commit --amend --no-edit'

An *unpublished act* is an act that no commit of the case holds. If there is none, it is
an act that the last commit of the case added, unless a branch of another repository
holds this commit.

.. sreq:: case rechain puts unpublished acts behind the others
   :id: SEG-SREQ-463
   :refines: SEG-SREQ-069, SEG-SREQ-457, SEG-UN-099

   The command-line interface shall have :cmd:`case rechain` put the unpublished
   acts of the case behind all other acts, in the order that they had, and
   change nothing in an act but the name of the act before it.

.. sreq:: case rechain never changes a published act
   :id: SEG-SREQ-467
   :refines: SEG-SREQ-463, SEG-SYS-011

   If the acts of the case are not one chain without a change of a published
   act, then the command-line interface shall change nothing in response to
   :cmd:`case rechain` and exit with status 2, a request it could not judge.

.. sreq:: case rechain names each act that got a new name
   :id: SEG-SREQ-468
   :refines: SEG-SREQ-463

   When :cmd:`case rechain` has changed the acts of a case, the command-line
   interface shall state the old and the new name of each changed act or, if
   it changed none, that there was nothing to change.

A case of the earlier format
----------------------------

An earlier version kept every review event in one document. :cmd:`case upgrade` writes
the history of such a case again, commit by commit, in the present format. The
*upgraded history* is a file that ``git fast-import`` turns into a new branch. The
person runs git.

.. sreq:: case upgrade writes the upgraded history
   :id: SEG-SREQ-485
   :refines: SEG-SREQ-069, SEG-UN-101

   When the operator requests the upgrade of a case of the earlier format,
   the command-line interface shall write one file from which git makes a new
   branch with one upgraded commit for each commit of the case.

.. sreq:: An upgraded commit keeps its person, date and message
   :id: SEG-SREQ-488
   :refines: SEG-SREQ-485, SEG-UN-101

   The command-line interface shall give each upgraded commit the author, the
   author date and the message of the commit that it replaces, and one more
   line in the message that names the replaced commit.

.. sreq:: An upgrade that would lose an affirmation is refused
   :id: SEG-SREQ-490
   :refines: SEG-SREQ-485, SEG-SYS-011

   If the last commit of the case holds an edge whose affirmed hash is not the
   one that the last review event of this edge gives, then the command-line
   interface shall refuse the upgrade, naming the edge.

.. sreq:: A case that cannot be upgraded is refused
   :id: SEG-SREQ-491
   :refines: SEG-SREQ-485

   If the history of the case has a merge or is not complete, or if the case
   has a change that no commit holds, then the command-line interface shall
   refuse the upgrade with the reason, write no file and exit with status 2, a
   request it could not judge.

.. sreq:: A case of the present format needs no upgrade
   :id: SEG-SREQ-492
   :refines: SEG-SREQ-485

   If the case has the present format, then the command-line interface shall
   have :cmd:`case upgrade` state that there is nothing to upgrade, and write no
   file.

.. sreq:: case upgrade counts what it kept
   :id: SEG-SREQ-493
   :refines: SEG-SREQ-485, SEG-UN-101

   When :cmd:`case upgrade` has written the upgraded history, the command-line
   interface shall state the number of its commits, acts and affirmations, the
   number of affirmations of each author, and the commands that make the
   branch.

.. sreq:: case upgrade leaves the case as it is
   :id: SEG-SREQ-494
   :refines: SEG-SREQ-485

   The command-line interface shall change neither a file nor the repository
   of the case in response to :cmd:`case upgrade`.
