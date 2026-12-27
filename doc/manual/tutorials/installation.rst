Installation
============

The tutorials that follow tell one running story: affirmatrix proving
itself. You act as the maintainer of this very repository, building its
safety evidence graph out of its own requirements, code, and tests —
affirming the edges, drifting the content, watching the suspicion, and
sealing a proof that is meant, eventually, to be checkable by an outsider.
Self-hosting is the project's long-term goal, so the tool's own case is
the honest first example.

Install the package
-------------------

.. code-block:: console

   $ git clone https://github.com/tiacsys/affirmatrix.git && cd affirmatrix
   $ python -m venv .venv
   $ .venv/bin/pip install -e .
   $ .venv/bin/affirmatrix --version
   affirmatrix 0.0.1.dev0

Nothing here needs a registry, a service, or a daemon. affirmatrix is a
command-line tool over files in git repositories — the heavyweight
machinery it relies on is machinery you already run.

Mount the case
--------------

The evidence graph — the *case* — is not part of the code branch. Its
persisted state is an independent commit lineage
(see :doc:`../explanation/architecture/case-store`), so a fresh clone has
code but no evidence. The published repository carries the code branch
only, so you start the lineage yourself and mount it:

.. code-block:: console

   $ git switch --orphan case
   $ git commit --allow-empty -m "case: initialise the affirmation lineage"
   $ git switch main
   $ git worktree add case case

``case/`` is where the store lives: node and edge records, acts of
affirmation, proofs. Everything the tool writes lands here as plain files; everything
that makes those files *count* is a git commit you make yourself. That
division is the deepest rule in the design — the tool computes, a human
affirms — and you will feel it in every tutorial that follows.

The case records the full hash of the commits that hold your content. Do not
squash or rebase a branch after the case has recorded one of its commits. See
the how-to :doc:`../howto/merge-without-losing-recorded-commits`.

Starting from nothing
---------------------

The same four commands start a case for your own project. The bootstrap
is deliberately git-native rather than hidden behind the tool.

The tool never runs git (ADR-0008, ADR-0009): there is no ``affirmatrix
init`` that would do this invisibly. What the tool does once a worktree
exists to write into is the subject of the next sections.

Start the case
--------------

Every command reads the configuration of the case. It is the file
``affirmatrix.yaml`` in the folder of the case, and :cmd:`case init` writes it.
A new case needs one thing that only you can decide: its **namespace**, the
address that every identifier in the case starts with
(:need:`SEG-SREQ-401`):

.. code-block:: console

   $ affirmatrix case init --namespace https://affirmatrix.dev/case
   case initialized at case

For the case of your own project, use an address of your own, for example
``https://example.org/water-heater/``.

The command also lays the store's layout and schema set into the mounted
worktree, and writes a ``.gitignore`` file (:need:`SEG-SREQ-070`). It is
idempotent: run it again, and it changes nothing and prints the same line.

What the case reads
-------------------

The new configuration holds the version of its schema and the namespace, and nothing else:

.. code-block:: yaml

   schema-version: 1
   namespace: https://affirmatrix.dev/case

The case of a project also names its **inputs** in this file: a repository, a
documentation build, a test run. Where these inputs lie on your machine stands
in a second file, ``case/affirmatrix.local.yaml``, which git ignores. The page
:doc:`../reference/configuration` has all the keys of both files and a full
example.

The tutorials need no inputs. They read stand-in records that this repository
holds, and each command names them with ``--current``. The next page says what
they are.

Nothing in the configuration ever enters a hash. A change of the file changes
what the tool reads, never what it proves (see
:doc:`../explanation/architecture/command-line-interface`).

The commands look for the case in ``./case``, so every command of these
tutorials runs from the root of the repository. From any other directory, give
the case with ``--case``.

Check the case
--------------

.. code-block:: console

   $ affirmatrix case check --current tests/fixtures/would_be_store
   layout: acts, edges, nodes, proofs, schema
   missing schemas: (none)
   record counts: nodes 0, edges 0, review events 0
   last act: (none)
   configuration: case/affirmatrix.yaml
   producer readable: True
   $ echo $?
   0

:cmd:`case check` reports six judgements about the case, not one verdict
about its content: the layout it finds, its schema set — naming any
schema missing rather than supplying one — its record counts, the last act of
affirmation, the
configuration files it read, and whether the source of the records is
readable (:need:`SEG-SREQ-071`). It exits 0 only while every declared schema
is present, the records are readable and the acts form one chain; every other
outcome is 1.

Commit the layout
-----------------

What :cmd:`case init` laid down is a draft: the graph's real state is its
committed state, and nothing in ``case/`` has been committed yet. The first
store act commits it, made by you in the case's own lineage
(:doc:`../explanation/decisions/0009-store-as-repository`):

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -m "<your message>"

The message is yours; the tool neither drafts nor runs it.

Next: :doc:`build-the-graph` syncs this repository's own records into the
case and runs the first consistency check.
