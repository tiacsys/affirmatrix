Building the graph
==================

.. admonition:: Prerequisites

   - The repository installed and the case mounted (:doc:`installation`).

The graph does not exist until records do. In this repository, right now,
those records come from a stand-in: the **would-be store**, under
``tests/fixtures/``, a verbatim transcription of this repository taken at
one commit — its 139 requirements as the specification exported them, its
79 definitions carrying an ``:implements:`` field, and the ten-function
verification suite. It holds no test results: test evidence does not come
from the store. It comes from run bundles, which the verbs that judge evidence
read at the moment they judge (see :doc:`seal-and-prove`).

The option ``--current`` names the store. It is a help for these tutorials and
for the tests of the tool. The case of a real project names a documentation
build in its configuration, and the commands need no option (see
:doc:`../reference/configuration`).

Sync the records
----------------

There is no separate extraction command; :cmd:`case sync` writes the derived
stream straight into the case (:need:`SEG-SREQ-072`):

.. code-block:: console

   $ affirmatrix case sync --current tests/fixtures/would_be_store
   no extraction revision: content: 228 node records
   synced case with case/affirmatrix.yaml
     items: 228 new, 0 changed, 0 removed (228 in the case)
     links: 279 new, 0 removed, 0 with a new state (279 in the case)
     279 links need an affirmation. To list them:
       affirmatrix edge show --needs-affirmation --current tests/fixtures/would_be_store
   $ echo $?
   0

The first line counts the node records that got no extraction revision: the
revision of the repository their content was read from. The would-be store
names its own ``content/`` directory as the repository of every node. The
configuration declares no such input, so the tool cannot find a revision.

The other lines say what the sync did:

- ``synced`` names the case and its configuration files
  (:need:`SEG-SREQ-399`).
- ``items`` counts the node records: the new ones, those with a changed content
  hash, those removed, and those that the case now holds
  (:need:`SEG-SREQ-395`).
- ``links`` counts the edge records: the new ones, those removed, those with a
  new state, and those that the case now holds (:need:`SEG-SREQ-396`).
- The last two lines say how many links you can affirm, and give the command
  that lists them (:need:`SEG-SREQ-397`).

.. code-block:: console

   $ ls case/nodes case/edges
   case/edges:
   implements.jsonld
   refines.jsonld
   verifies.jsonld

   case/nodes:
   implementations.jsonld
   requirements.jsonld
   test_specifications.jsonld

Three things worth noticing before the next command:

- The records carry **hashes and references, never content**. A
  Requirement node holds the SHA-256 of its statement's bytes, not the
  statement; the statement stays where it lives — today, the would-be
  store's own content files. The graph measures content, it does not
  store it.
- Every count is **derived, not declared**. There is no manifest listing
  what the graph should contain; the would-be store carries 139
  requirements because that is how many the specification's export held
  at the commit it was transcribed from.
- The files under ``case/`` are **drafts**. :cmd:`case sync` wrote them, but
  the graph's real state is its committed state: the layout was committed
  on the previous page, and the records are drafts until the commit below.

Check the graph
---------------

.. code-block:: console

   $ affirmatrix graph check
   checked: case at case
   nodes by kind: Implementation 79, Requirement 139, TestSpecification 10
   edges by kind: Implements 141, Refines 128, Verifies 10
   pending: 279
   $ echo $?
   0

:cmd:`graph check` answers one question: *can this record set be a graph at
all?* It reports node and edge counts by kind and the count of pending
strong edges (refines, verifies, implements) — never a count of dangling
endpoints (:need:`SEG-SREQ-077`). The case holds no test evidence, so there
is no other kind of edge to count. A kind
the vocabulary does not declare, a duplicate identifier, a cycle in the
refines relation — each of these is refused loudly, because the
alternative is a graph that looks complete and is wrong. What
:cmd:`graph check` does **not** judge is readiness: 279 pending edges is a
perfectly consistent state. Pending is not a defect; it is the truthful
description of a graph nobody has affirmed.

The same report, structured rather than rendered for a person to read:

.. code-block:: console

   $ affirmatrix graph check --json
   {
     "checked": {
       "kind": "case",
       "location": "case"
     },
     "edgesByKind": {
       "Implements": 141,
       "Refines": 128,
       "Verifies": 10
     },
     "nodesByKind": {
       "Implementation": 79,
       "Requirement": 139,
       "TestSpecification": 10
     },
     "pending": 279
   }

The exit code is the contract either way; ``--json`` only changes how the
same verdict is rendered.

Commit the records
------------------

Same shape as before — a store act, yours alone
(:doc:`../explanation/decisions/0009-store-as-repository`):

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -m "<your message>"

It sits after the check: commit a graph you have checked, so the store act
records a record set that builds.

What a refusal looks like
-------------------------

Take a copy of the would-be store and add one more ``Refines`` pair to the
copy's ``edges/refines.toml``: ``["SEG-SYS-001", "SEG-SREQ-001"]``, closing
a cycle against the ``["SEG-SREQ-001", "SEG-SYS-001"]`` pair already
there. Point :cmd:`graph check` at the copy directly:

.. code-block:: console

   $ affirmatrix graph check --current ./would-be-store-with-a-cycle
   the refines relation contains a cycle: SEG-SREQ-001 -> SEG-SYS-001 -> SEG-SREQ-001
   $ echo $?
   1

The check refuses rather than building around the offending records — a
graph silently missing edges would still look valid downstream, and
nothing there could tell (:need:`SEG-SREQ-078`). Notice what is absent
from this output: no node count, no edge count, no pending count. A
refused check prints no count of anything (:need:`SEG-SREQ-079`) — the one
place its report is *narrower* than a success's rather than merely
present. The error names the cycle because a cycle is fixed by editing one
of its edges, so the report has to say which.

Next: :doc:`affirm-an-edge` turns pending into active — which the tool
cannot do for you.
