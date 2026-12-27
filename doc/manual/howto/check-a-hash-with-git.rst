Check a hash with git alone
===========================

You can check a hash of the case without affirmatrix. You need git, ``sed`` and
``sha256sum``. This works for the hashes of implementations and test specifications,
because each one covers complete lines of a source file.

Find the place
--------------

An act of affirmation is one file in the case, below ``acts/``. :cmd:`edge show --json` gives
its name in the key ``act``. For the two ends of each link, the file holds the revision and the place of each hash:

.. code-block:: json

   {
     "seg:affirmedAt": { "seg:fromRevision": "7da908e00b…" },
     "seg:fromContentAnchors": {
       "seg:bodyHash": "fc705a37…",
       "seg:bodyHashSource": {
         "seg:sourceRepo": "water-heater",
         "seg:sourcePath": "src/heater.c",
         "seg:sourceLocator": "symbol:heater_is_on#body",
         "seg:sourceFirstLine": 8,
         "seg:sourceLastLine": 16
       }
     }
   }

``seg:sourceRepo`` is the name of the repository in ``affirmatrix.yaml``.

:cmd:`affirmatrix node show` gives the same facts for the record of a node, in the
lines ``recorded in`` and ``extracted from``.

Calculate the hash
------------------

In the repository, take the file at that revision, cut out the lines, and calculate the
hash:

.. code-block:: console

   $ git show 7da908e00b:src/heater.c | sed -n '8,16p' | sha256sum

The result is the value of ``seg:bodyHash``. If it is not, the affirmation does not belong
to these lines.

Check the act itself
--------------------

The name of the file is the hash of the file:

.. code-block:: console

   $ cd case/acts
   $ sha256sum 741a5d17f3d5….jsonld

If the hash is not the name, the file was changed after the affirmation. Each act holds the
name of the act before it in ``seg:previousAct``. So you can go back through all acts in
the same way. :cmd:`affirmatrix case check` does this for the whole case and prints the
last act.

What has no lines
-----------------

- **A requirement** gives only the line where it starts. Its hash covers the title and the
  text in the export, not the lines of the file.
- **A test outcome** comes from a test run and not from a repository.
- **An affirmation from before the line numbers** gets none. The next affirmation of the
  link has them.

The lines are never part of a hash. If a function moves in its file, its links stay
affirmed.
