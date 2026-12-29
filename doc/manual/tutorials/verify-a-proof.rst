Verifying a proof
=================

.. admonition:: Prerequisites

   - The committed proof of :doc:`seal-and-prove`.

Change seats. You are an assessor now. A company sent you a directory with six files, and
your job is not to take their word for it. The safety manager also told you the digest of
the package, on another way.

Take the package
----------------

.. code-block:: console

   $ mkdir ../assessor
   $ cp -r case/proofs/<snapshot> ../assessor/

Check the package alone
-----------------------

.. code-block:: console

   $ affirmatrix proof verify ../assessor/<snapshot>
   snapshot: <snapshot>
     sibling-digests   passed      the 5 other files are the ones the manifest lists
     expected-digest   not made    no digest was given, so nothing shows whether the package is the one that was sent
     root              passed      the recorded root is aaf79d82479c7981a73daa5c6701442f9235fdb460cc2fb32ad970aa7f70bb51
     identity          passed      the documents and the directory name the snapshot <snapshot>
     agreement         passed      the documents agree on the members and the evidence
     unblocked         passed      the report records the scope as not blocked
     affirmations      not made    the check needs a case, and none is given
     build-digests     not made    the check needs documentation builds, and none is given
     bundle-digests    not made    the check needs run bundles, and none is given
     design-guard      not made    the check needs run bundles, and none is given
     rebuilt-evidence  not made    the check needs run bundles, and none is given
     snapshot-id       not made    the check needs run bundles, and none is given
     core.lp           equals the rules of affirmatrix
     verdict.lp        equals the starter rules of affirmatrix and the rules of the case
   $ echo $?
   0

affirmatrix compares each file with the list in the manifest. It calculates the design root
again from the nodes and the links in the package. It also makes sure that the four documents
agree with each other. For the other checks it needs
more than the package, and it says so. A check that was ``not made`` never counts as
passed.

The last two lines are no checks. They say whose rules decided: the rules in this package
are those of affirmatrix. If a line says
anything else, :doc:`../howto/bring-your-own-rules` says what to ask.

Is it the package that was sent?
--------------------------------

The line ``expected-digest`` says what is still open: until now, you compared the package only
with itself. Somebody who changed a file could also change the list. So give the digest that
the safety manager told you:

.. code-block:: console

   $ affirmatrix proof verify ../assessor/<snapshot> --expect <digest>
   snapshot: <snapshot>
     sibling-digests   passed      the 5 other files are the ones the manifest lists
     expected-digest   passed      the package has the expected digest
   …
   $ echo $?
   0

Now you know that no file changed since somebody calculated this digest. Do not take the
digest from the package, or from the message that brought it. It would only show that the
package agrees with itself.

If the check fails for a package that you took from a clone of the case, git possibly converted
its line ends. Ask for the directory as an archive, or clone again with
``core.autocrlf=false``.

The digest does not say who made the package, or whether its content is true. You know who
made it only because you know who gave you the digest.

Ask for the case and the test run
---------------------------------

The package does not hold the affirmations, because the history of the case proves them.
With the case, the documentation build and the test run, almost every check can be made:

.. code-block:: console

   $ affirmatrix proof verify <snapshot> --affirmations \
       --input docs-build=generated --input test-run=runs/3-code-follows
   snapshot: <snapshot>
     sibling-digests   passed      the 5 other files are the ones the manifest lists
     expected-digest   not made    no digest was given, so nothing shows whether the package is the one that was sent
     root              passed      the recorded root is aaf79d82479c7981a73daa5c6701442f9235fdb460cc2fb32ad970aa7f70bb51
     identity          passed      the documents and the directory name the snapshot <snapshot>
     agreement         passed      the documents agree on the members and the evidence
     unblocked         passed      the report records the scope as not blocked
     affirmations      passed      6 of 6 design edges are bound by a review event of the case
     build-digests     passed      all 1 listed documentation builds are given
     bundle-digests    passed      all 1 listed run bundles are given
     design-guard      passed      the readers supply the design of the package
     rebuilt-evidence  passed      the outcomes and findings rebuilt from the run bundles equal the recorded ones
     snapshot-id       passed      the rebuilt scope mints the snapshot <snapshot>
     core.lp           equals the rules of affirmatrix
     verdict.lp        equals the starter rules of affirmatrix and the rules of the case

- ``affirmations``: an act in the case binds every link of the proof.
- ``build-digests`` and ``bundle-digests``: these are the documentation build and the test
  run that the proof names.
- ``design-guard``: the project still gives the design in the package.
- ``rebuilt-evidence``: the results in the package are those of the test run.

:cmd:`edge show` says who affirmed each link:

.. code-block:: console

   $ affirmatrix edge show --kind Implements --to WH-REQ-1
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (active)
     affirmed, as software maintainer: The function has the new limit, and still warms cold water.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the changed code"
       signature: none
     from apiHash: 87f3…f1eb → 87f3…f1eb (matching)
     from bodyHash: a071…a54b → a071…a54b (matching)
     to contentHash: 7672…8c0d → 7672…8c0d (matching)

You can check the hashes without affirmatrix. See :doc:`../howto/check-a-hash-with-git`.

Tamper with it
--------------

A check is only worth something if it can fail. Change one digit of one hash in the
package:

.. code-block:: console

   $ perl -pi -e 's/"hash": "6/"hash": "0/' ../assessor/<snapshot>/design_consistency_proof.jsonld
   $ affirmatrix proof verify ../assessor/<snapshot>
   snapshot: <snapshot>
     sibling-digests   failed      files with another digest than the manifest lists: design_consistency_proof.jsonld
     expected-digest   not made    no digest was given, so nothing shows whether the package is the one that was sent
     root              failed      the design recomputes to 6a3d…e77f, and the package records aaf79d82479c7981a73daa5c6701442f9235fdb460cc2fb32ad970aa7f70bb51
     identity          passed      the documents and the directory name the snapshot <snapshot>
     agreement         passed      the documents agree on the members and the evidence
     unblocked         passed      the report records the scope as not blocked
     affirmations      not made    the check needs a case, and none is given
     build-digests     not made    the check needs documentation builds, and none is given
     bundle-digests    not made    the check needs run bundles, and none is given
     design-guard      not made    the check needs run bundles, and none is given
     rebuilt-evidence  not made    the check needs run bundles, and none is given
     snapshot-id       not made    the check needs run bundles, and none is given
     core.lp           equals the rules of affirmatrix
     verdict.lp        equals the starter rules of affirmatrix and the rules of the case
   $ echo $?
   1

Two checks fail. The file is not the one in the list, and the calculated root is not the
recorded one any more. The checks do not say which side is wrong. They say that you cannot
rely on this package.

Now a better forgery. Take a new copy, and let the package name another test run than the
one that it was made with:

.. code-block:: console

   $ rm -r ../assessor/<snapshot>
   $ cp -r case/proofs/<snapshot> ../assessor/
   $ perl -pi -e 's/sha256:bbacc8e1/sha256:0bacc8e1/' ../assessor/<snapshot>/evidence_manifest.jsonld
   $ affirmatrix proof verify ../assessor/<snapshot>
   snapshot: <snapshot>
     sibling-digests   passed      the 5 other files are the ones the manifest lists
     expected-digest   not made    no digest was given, so nothing shows whether the package is the one that was sent
     root              passed      the recorded root is aaf79d82479c7981a73daa5c6701442f9235fdb460cc2fb32ad970aa7f70bb51
     identity          passed      the documents and the directory name the snapshot <snapshot>
     agreement         passed      the documents agree on the members and the evidence
     unblocked         passed      the report records the scope as not blocked
     affirmations      not made    the check needs a case, and none is given
     build-digests     not made    the check needs documentation builds, and none is given
     bundle-digests    not made    the check needs run bundles, and none is given
     design-guard      not made    the check needs run bundles, and none is given
     rebuilt-evidence  not made    the check needs run bundles, and none is given
     snapshot-id       not made    the check needs run bundles, and none is given
     core.lp           equals the rules of affirmatrix
     verdict.lp        equals the starter rules of affirmatrix and the rules of the case
   $ echo $?
   0
   $ affirmatrix proof verify ../assessor/<snapshot> --input test-run=runs/3-code-follows
   snapshot: <snapshot>
     sibling-digests   passed      the 5 other files are the ones the manifest lists
     expected-digest   not made    no digest was given, so nothing shows whether the package is the one that was sent
     root              passed      the recorded root is aaf79d82479c7981a73daa5c6701442f9235fdb460cc2fb32ad970aa7f70bb51
     identity          passed      the documents and the directory name the snapshot <snapshot>
     agreement         passed      the documents agree on the members and the evidence
     unblocked         passed      the report records the scope as not blocked
     affirmations      not made    the check needs a case, and none is given
     build-digests     not made    the check needs documentation builds, and none is given
     bundle-digests    failed      the package does not list: sha256:bbacc8e17eac66c73463a3c3128c673ef9b8e84b2a384ad5ffc5be5f84b47309 (runs/3-code-follows)
     design-guard      passed      the readers supply the design of the package
     rebuilt-evidence  not judged  not rebuilt: the run bundles are not the listed ones
     snapshot-id       not judged  not rebuilt: the run bundles are not the listed ones
     core.lp           equals the rules of affirmatrix
     verdict.lp        equals the starter rules of affirmatrix and the rules of the case
   $ echo $?
   1

The package alone does not show it. The manifest lists all other files, but nothing in the
package has a digest of the manifest. With the test run, the check ``bundle-digests`` fails.
The digest of the safety manager also finds this forgery, and it needs no test run:

.. code-block:: console

   $ affirmatrix proof verify ../assessor/<snapshot> --expect <digest>
   snapshot: <snapshot>
     sibling-digests   passed      the 5 other files are the ones the manifest lists
     expected-digest   failed      the package has the digest sha256:…, and <digest> was expected
   …
   $ echo $?
   1

The two ways answer different questions. The digest shows that the package is the one that
the safety manager sent. The test run and the case show that the package tells the truth
about them. So ask for all three.

What you know now
-----------------

You started with a project and a few comments that name requirements. Now you can say which
code and which test stand behind a need, who looked at them, and when. And a person who does
not trust you can check it.

To go on:

- :doc:`../reference/configuration` describes the configuration for a project of your own.
- :doc:`../howto/index` has recipes for single tasks.
- :doc:`../explanation/architecture/guarantee-boundary` says what a proof guarantees, and
  what it does not.
