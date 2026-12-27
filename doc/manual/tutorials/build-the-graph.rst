Building the graph
==================

.. admonition:: Prerequisites

   - The empty, committed case of :doc:`installation`. Your shell is in the
     directory of the workspace, ``water-heater``.

The *graph* holds one node for each requirement, each function and each test, and
one link for each statement that two of them belong together. On this page you read
it out of the project.

Read the project into the case
------------------------------

.. code-block:: console

   $ affirmatrix case sync
   synced case with case/affirmatrix.yaml and case/affirmatrix.local.yaml
     items: 10 new, 0 changed, 0 removed (10 in the case)
     links: 9 new, 0 removed, 0 with a new state (9 in the case)
     9 links need an affirmation. To list them:
       affirmatrix edge show --needs-affirmation

The project states these links itself. A requirement names the need that it
refines, and a comment in the code names the requirement that the function
implements. :cmd:`case sync` collects these statements:

- ``items`` counts the nodes: five needs and requirements, two functions, three
  tests.
- ``links`` counts the links between them.
- The last lines say that nobody has reviewed a link yet, and which command lists
  them.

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
   $ head -20 case/nodes/requirements.jsonld
   {
     "@context": "../context.jsonld",
     "@graph": [
       {
         "id": "https://example.org/water-heater/node/WH-NEED-1",
         "seg:contentHash": "3b135288e30fe76bb23e3b10ab66acbfd2f03023c53b41392aba431d407d5e16",
         "seg:contentHashSource": {
           "seg:sourceFirstLine": 4,
           "seg:sourceLocator": "need:WH-NEED-1",
           "seg:sourcePath": "doc/requirements.rst",
           "seg:sourceRepo": "water-heater"
         },
         "seg:extractedFrom": {
           "water-heater": "7da908e00bce41dbce47e65995e864d57d9281b9"
         },
         "seg:localId": "WH-NEED-1",
         "type": "seg:Requirement"
       },
       {
         "id": "https://example.org/water-heater/node/WH-NEED-2",

The records hold **hashes and references, never the content**. The need above has
the SHA-256 of its text, and the place where the text stands. The text stays in the
project. So the case can say later whether the text is still the same, and it never
has a second copy that gets old.

Check the graph
---------------

.. code-block:: console

   $ affirmatrix graph check
   checked: case at case
   nodes by kind: Implementation 2, Requirement 5, TestSpecification 3
   edges by kind: Implements 3, Refines 3, Verifies 3
   pending: 9
   $ echo $?
   0

:cmd:`graph check` answers one question: do these records form a graph at all? It
refuses a link of an unknown kind, two nodes with the same name, and requirements
that refine each other in a circle.

There are three kinds of links. A requirement *refines* a need, a function
*implements* a requirement, and a test *verifies* one. All nine are ``pending``:
nobody has reviewed them. This is not an error. It is the true state of a new case.

With ``--json``, the same report has a form for scripts:

.. code-block:: console

   $ affirmatrix graph check --json
   {
     "checked": {
       "kind": "case",
       "location": "case"
     },
     "edgesByKind": {
       "Implements": 3,
       "Refines": 3,
       "Verifies": 3
     },
     "nodesByKind": {
       "Implementation": 2,
       "Requirement": 5,
       "TestSpecification": 3
     },
     "pending": 9
   }

Commit the records
------------------

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -q -m "Read the project into the case"

What a refusal looks like
-------------------------

Now make a mistake that happens in every project: commit a change, and forget to
build the documentation again.

.. code-block:: console

   $ git -C water-heater commit -q --allow-empty -m "A later change"
   $ affirmatrix case sync
   the documentation build docs-build was built from water-heater at 7da908e00bce41dbce47e65995e864d57d9281b9, but the repository is at <commit>: build the documentation again, or use the build all the same with --accept-build docs-build
   $ echo $?
   2

The documentation build names the commit that it was made from. affirmatrix sees
that the repository has moved on. If it went on, the case would describe the old
text and name the new commit. So it refuses, names both commits, and changes
nothing. Exit status 2 means "I could not judge this". Status 1 means "I looked,
and something is not in order".

Take the change back:

.. code-block:: console

   $ git -C water-heater reset -q --hard HEAD~1
   $ affirmatrix case sync
   synced case with case/affirmatrix.yaml and case/affirmatrix.local.yaml
     items: 0 new, 0 changed, 0 removed (10 in the case)
     links: 0 new, 0 removed, 0 with a new state (9 in the case)
     9 links need an affirmation. To list them:
       affirmatrix edge show --needs-affirmation

Next: :doc:`affirm-an-edge` reviews the links. affirmatrix cannot do that for you.
