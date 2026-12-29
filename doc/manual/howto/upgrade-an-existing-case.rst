Upgrade an existing case
========================

There are three kinds of upgrade:

* *The case has the format of an earlier version.* Every command refuses it and names
  :cmd:`case upgrade`. Follow `A case of the earlier format`_.
* *The case has the present format, and a schema is out of date.* A new release can add a
  field to the documents it writes. Then :cmd:`case sync` or :cmd:`proof generate`
  refuses. Follow `A new schema`_.
* *The case names no rules.* Then :cmd:`proof check` and :cmd:`proof generate` refuse.
  Follow `A case without rules`_.

Run every command from the directory that holds the case. The examples name the
case ``case/``.

A case of the earlier format
----------------------------

An earlier version kept all review events in one document, and the configuration lay
outside the case. :cmd:`case upgrade` writes the whole history of the case again in the
present format. Every affirmation keeps its person and its date, and no link needs a new
review. The old history stays on its own branch
(:doc:`../explanation/decisions/0020-upgrade-of-a-case` gives the reasons).

Before you start
~~~~~~~~~~~~~~~~

- Commit every change in the case. The upgrade refuses a case with an open change.
- Tell everybody who works on the case. Work on the old branch cannot be merged into the
  upgraded one.
- Choose the namespace of the case, an address that belongs to your project. Every
  identifier in the case starts with it.

1. Write the upgraded history
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: console

   $ affirmatrix case upgrade --output upgraded.stream --namespace https://example.org/water-heater
   upgraded: 5 commits, 9 affirmations in 4 acts
     recorded in the case history as Requirements Engineer: 3
     recorded in the case history as Software Maintainer: 3
     recorded in the case history as Test Engineer: 3
   written: upgraded.stream
   the case is not changed. To make the upgraded history a branch, and to configure it:
     git -C case fast-import < upgraded.stream
     git -C case switch case-upgraded
     affirmatrix case init --case case --namespace https://example.org/water-heater

Compare the number of affirmations and the names with what you expect. The names are the
authors of the old commits. ``--branch`` gives the new branch another name.

2. Make the branch
~~~~~~~~~~~~~~~~~~

Run the two git commands of the report. Then compare the two histories. Each new commit
names the old one in the line ``Upgraded-from``:

.. code-block:: console

   $ git -C case fast-import < upgraded.stream
   $ git -C case switch case-upgraded
   $ git -C case log --format='%h %an, %aI: %s%n  %(trailers:key=Upgraded-from)'

3. Give the case its configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: console

   $ affirmatrix case init --namespace https://example.org/water-heater

The command writes ``case/affirmatrix.yaml``, and ``case/rules/verdict.lp`` with the rules
that judge the case (:doc:`bring-your-own-rules`). Write the roles, the inputs and the records
of your old configuration into it, with the keys of :doc:`../reference/configuration`.
Then commit it. The location of each input goes into ``affirmatrix.local.yaml``, which is
never committed.

4. Sync, and make sure that nothing waits
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Bring in the documentation build that the case was last synced from, or a newer one:

.. code-block:: console

   $ affirmatrix case sync
   synced case with case/affirmatrix.yaml and case/affirmatrix.local.yaml
     items: 0 new, 0 changed, 0 removed (10 in the case)
     links: 0 new, 0 removed, 0 with a new state (9 in the case)
     no link needs an affirmation

If a link waits here that did not wait before, its content changed since the last sync of
the old case. The upgrade did not change it. Commit the sync.

5. Publish the new branch, and keep the old one
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Publish ``case-upgraded`` and use it from now on. Do not delete the old branch. It holds
the commits that the new ones name, and the signatures, which an upgrade cannot keep. A
tag protects it, for example ``git -C case tag before-upgrade case``.

When the upgrade is refused
~~~~~~~~~~~~~~~~~~~~~~~~~~~

*The history has a merge.* The old format gives no order for two lines of review events.
Make one line in a clone of the case first, with ``git rebase``, and upgrade the clone.

*A commit removed a review event and kept a later one.* The message names the commit. The
upgrade cannot give the later event its own person and date.

*The affirmed hash of a link is not the one of its last review event.* Somebody changed a
record by hand. The message names the link. Affirm it again with the earlier version, and
commit.

A case without rules
--------------------

In earlier versions, the rules that judge a case were a part of affirmatrix. Now each case
holds its own. :cmd:`case init` writes the file and changes nothing else:

.. code-block:: sh

   affirmatrix case init

It prints the line that names the file. Add this line to ``case/affirmatrix.yaml``, at the
start of a line:

.. code-block:: text

   verdict-rules: rules/verdict.lp

Read the file, because it decides what blocks a proof. Then commit both files:

.. code-block:: sh

   git -C case add rules affirmatrix.yaml
   git -C case commit -m "Name the rules that judge this case"

The packages that the case already holds stay valid.

A new schema
------------

The case keeps its own copy of the schemas, and that copy refuses every field it
does not know. So a case that an older release wrote needs a schema refresh
before its first sync with the new release.

The same is true for a proof. The evidence manifest of a package now names the rules that
decided, the digest of each file and the versions of the programs. :cmd:`proof generate`
refuses a case whose copy of ``evidence_manifest.schema.json`` does not know these fields. It writes nothing, and the
message names :cmd:`case refresh`. Do the steps 1 to 3 below. The packages that the case
already holds stay valid.

But these packages do not list their files. So :cmd:`proof verify` reports ``sibling-digests``
as not made for them. With ``--expect``, it reports ``expected-digest`` as not judged and ends
with status 2, because the digest covers only the manifest. If an assessor needs a digest for
the whole package, make a new proof.

These steps use one such field as their example: ``seg:extractedFrom``, the
extraction revision on each node record
(:doc:`../explanation/decisions/0016-node-extraction-revision`). The steps
are the same for every schema change.

Before the refresh
~~~~~~~~~~~~~~~~~~

- Commit every change in the case. The steps below give one commit each,
  and an earlier change mixed into them is hard to review.
- Declare each content repository under ``inputs``, and give its location in
  ``affirmatrix.local.yaml``. The tool records a revision only for a repository
  that has a location.
- Commit the content in each content repository. A node whose anchored path
  has a change that is not committed, or that no commit holds, gets no
  revision.

The sync is refused until the refresh
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A case with an old schema copy refuses the sync. The sync exits 2 and
writes nothing:

.. code-block:: console

   $ affirmatrix case sync
   node '<id>' does not validate against requirement.schema.json: Additional properties are not allowed ('seg:extractedFrom' was unexpected)
   $ echo $?
   2

``<id>`` is the first node record the sync tried to write. The case does not
change, so you can run the steps below at any time.

1. Refresh the schema copy
~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: console

   $ affirmatrix case refresh
   refreshed: implementation.schema.json
   refreshed: requirement.schema.json
   refreshed: test_outcome.schema.json
   refreshed: test_specification.schema.json
   refreshed: waiver.schema.json

The command names each schema that differed. A case that is older still can
show more lines. If the copy is already current, it prints ``schema copy up to
date``. Both outcomes exit 0.

2. Review the schema diff
~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: console

   $ git -C case diff --stat
   $ git -C case diff

For this release, each node schema gains one optional property,
``seg:extractedFrom``. Look for any other change you did not expect before
you go on. A refresh can also rewrite records of an older case
(:doc:`../explanation/decisions/0012-evidence-edge-states` gives one
example), and the diff shows those too.

3. Commit the refresh
~~~~~~~~~~~~~~~~~~~~~

The commit is a store act. You make it; the tool runs no git.

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -m "<your message>"

4. Sync
~~~~~~~

.. code-block:: console

   $ affirmatrix case sync
   synced case with case/affirmatrix.yaml, case/affirmatrix.local.yaml
     items: 0 new, 0 changed, 0 removed (228 in the case)
     links: 0 new, 0 removed, 0 with a new state (279 in the case)
     265 links need an affirmation. To list them:
       affirmatrix edge show --needs-affirmation
   $ echo $?
   0

The numbers are those of your case. If no content changed since the last sync,
``items`` and ``links`` show no new, changed or removed record. The sync counts
a node as changed only when a content hash differs, so the new field does not
count.

If the sync cannot record a revision for some node records, it prints one
line for each repository before the ``synced`` line, with the number of node
records:

.. code-block:: console

   no extraction revision: <repository>: <count> node records

The usual causes are in "Before you start": a repository that has no
location, or an anchored path with a change that is not committed. Fix the
cause and sync again.

5. Review and commit the sync
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The first sync gives one large diff. It adds ``seg:extractedFrom`` to every
node record whose anchored paths were clean. If no content changed since the
last sync, that field is the only change. No hash changes, because the field
never enters a hash:

.. code-block:: console

   $ git -C case diff --stat
   $ git -C case diff

Each node record gains a block of this form:

.. code-block:: text

   "seg:extractedFrom": {
     "<repository>": "<revision>"
   },

Commit it, again as a store act:

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -m "<your message>"

A second sync with no content change writes nothing new. A recorded
revision changes only when the node's hashes change.
