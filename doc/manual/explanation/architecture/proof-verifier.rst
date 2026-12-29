The proof verifier
===================

The design root seals the design, and the evidence manifest lists the digest of every other
file. But somebody who changes a package can calculate both again. A package that goes to an
assessor comes without its case, its run bundles and the readers that made it. So the proof verifier makes a fixed list of named
checks, and each check says what it found. It names every check it did not make.
A pass then never says more than the package supports (:need:`SEG-SREQ-236`).

:func:`affirmatrix.proof.verify` reads one package directory and returns a
:class:`~affirmatrix.proof.Verification` with twelve
:class:`~affirmatrix.proof.Check` values, always in the same order. The command
line page shows how :cmd:`proof verify` prints them
(:doc:`command-line-interface`).

Four statuses
--------------

``passed`` and ``failed``
   The verifier reached a verdict.

``not judged``
   The operator asked for the check, and the verifier could not reach a verdict.
   A run bundle that the package does not list the partner of, or a design that
   the readers do not supply, gives this status.

``not made``
   The operator did not ask for the check, so nothing was tried.

A check that fails or is not judged has a ``detail`` that names the subject: a
digest, a node, or both ends of an edge. The verifier raises no error for a
package that reads but fails a check.

The twelve checks
-----------------

======================  ==========================  ===============================================
Check                   Needs                       What it asks
======================  ==========================  ===============================================
``sibling-digests``     the package                 Are the other files exactly the ones that the
                                                    manifest lists? (:need:`SEG-SREQ-537`)
``expected-digest``     an expected digest          Is the package the one with this digest?
                                                    (:need:`SEG-SREQ-541`)
``root``                the package                 Does the design recompute to the recorded root?
                                                    (:need:`SEG-SREQ-237`)
``identity``            the package                 Do the documents and the directory name one
                                                    package? (:need:`SEG-SREQ-238`,
                                                    :need:`SEG-SREQ-264`)
``agreement``           the package                 Do the documents agree on members, set-aside,
                                                    skipped and excused outcomes, and revision?
                                                    (:need:`SEG-SREQ-239`, :need:`SEG-SREQ-265`,
                                                    :need:`SEG-SREQ-266`, :need:`SEG-SREQ-267`)
``unblocked``           the package                 Does the report record an unblocked scope?
                                                    (:need:`SEG-SREQ-240`, :need:`SEG-SREQ-268`,
                                                    :need:`SEG-SREQ-269`)
``affirmations``        a case                      Does a review event bind each design edge?
                                                    Does the chain hold the act that the
                                                    package names? (:need:`SEG-SREQ-241`,
                                                    :need:`SEG-SREQ-474`, :need:`SEG-SREQ-484`)
``build-digests``       documentation builds        Are the given builds the listed ones?
                                                    (:need:`SEG-SREQ-438`)
``bundle-digests``      run bundles                 Are the given bundles the listed ones?
                                                    (:need:`SEG-SREQ-242`, :need:`SEG-SREQ-243`)
``design-guard``        run bundles, configuration  Do the readers supply the design of the package?
                                                    (:need:`SEG-SREQ-244`)
``rebuilt-evidence``    run bundles, configuration  Do the outcomes and findings rebuilt from the
                                                    bundles equal the recorded ones?
                                                    (:need:`SEG-SREQ-245`)
``snapshot-id``         run bundles, configuration  Does the rebuilt scope mint the recorded
                                                    identifier? (:need:`SEG-SREQ-246`)
======================  ==========================  ===============================================

The checks ``sibling-digests``, ``root``, ``identity``, ``agreement`` and ``unblocked`` need
nothing but the package. They are always made, with no
configuration, no case and no run bundle (:need:`SEG-SREQ-270`). Without an
expected digest, ``expected-digest`` is not made. Without a case,
``affirmations`` is not made. Without documentation builds, ``build-digests`` is not
made. Without run bundles, the four bundle checks are not made.

The digest of the package
-------------------------

The digest of a package is the SHA-256 of its manifest (:doc:`proof-package`). An operator
who got this digest on another way than the package gives it to the verifier.

What a pass of ``expected-digest`` shows:
   No byte of any file changed since somebody calculated this digest.

What it does not show:
   It does not show who made the package, because anybody can calculate a digest. It does not
   show that the content is true: a wrong package has a digest too. The other checks and the
   person who gave the digest have to answer these questions.

The check passes only if ``sibling-digests`` passes too, because the digest covers the other
files only through the list. Without an expected digest it is not made, and its detail says
that nothing shows whether the package is the one that was sent (:need:`SEG-SREQ-549`).

A digest that is wrong stops no other check (:need:`SEG-SREQ-543`). So a person can see what
the change did.

A package of an earlier version lists no files. ``sibling-digests`` is then not made
(:need:`SEG-SREQ-538`). ``expected-digest`` is not judged for the right digest, because it
covers only the manifest (:need:`SEG-SREQ-542`). Somebody can take the list out of a newer
package to make it look old, and only the expected digest finds this. The verifier refuses a
manifest that holds some of the newer fields and not all of them (:need:`SEG-SREQ-539`).

What the verifier refuses to read
---------------------------------

The verifier reads each file one time. It calculates the digest from the same bytes that it
parses, so nobody can exchange a file between the two. It refuses these packages with a
message that names the file:

- a directory with a symbolic link, a directory or a named pipe in it
  (:need:`SEG-SREQ-540`)
- a document that gives one field of an object two times (:need:`SEG-SREQ-550`). A person can
  read the first value, and a program takes the last one.
- a manifest that lists a path, itself, a file two times, or a file that is absent

A file that the manifest does not list is no reason to refuse. It fails ``sibling-digests``,
also if the operating system made it, such as ``.DS_Store``.

The versions
------------

The package records the versions of affirmatrix and clingo. If a running version differs, the
verification states both (:need:`SEG-SREQ-544`). This fails no check. It can explain why the
rebuilt evidence differs.

The root
---------

``root`` calls :func:`affirmatrix.proof._package.sealed_root`, the same function
that seals a package at generation. It takes the scope, the revision, the node
hashes and the design edges from the design consistency proof and from nothing
else. The generator and the verifier share this one function, so they cannot
drift apart.

The root covers the design alone. A new set of consistent siblings passes this check and the
other checks of the package. The expected digest, the case and the run bundles are there for
this reason.

Whose rules
-----------

Rules of a project can accept what the starter rules block. So some checks are
stricter for the starter rules: each design edge must be active
(:need:`SEG-SREQ-556`), and the report must agree with the documents about skipped
outcomes, revisions and unready edges.

A package with rules records one state for each design edge, and none for another edge.
``agreement`` checks this (:need:`SEG-SREQ-557`). If the rules of a project accepted a design
edge that is not active, ``unblocked`` passes and names the edge with its state
(:need:`SEG-SREQ-530`). It needs only the package.

The manifest claims whose rules it holds, and anyone can change a claim. The verifier does
not trust it. If the ``verdict.lp`` of the package equals the starter rules of the running
affirmatrix, all checks for these rules run. Beside the checks, the verification says for
each file whether it equals the one that affirmatrix ships, the rules of the given case, or
neither (:need:`SEG-SREQ-528`). It never runs the ``core.lp`` of a package.

The verifier reads only the two files ``core.lp`` and ``verdict.lp`` in the folder of the
package. A manifest that names another file, or a file that is missing, makes the package
unreadable. So does a manifest that calls ``core.lp`` rules of the case (:need:`SEG-SREQ-531`).

Affirmations
-------------

A review event binds an edge when the node hash of each end, derived from the
content hashes that the event holds, equals the node hash that the package
records for that end. The edge needs one such event. The check asks whether these
hashes were ever affirmed. The store has no event that revokes an affirmation, so
one binding event is enough, and an older event made against other content does
not count against a later one.

If the rules of a project judged the package, an edge that the manifest records as not
active does not fail the check. The detail names it (:need:`SEG-SREQ-530`).

A pass shows that the case holds an affirmation for each other edge at the recorded
hashes. It does not show who made it. The case is not sealed.

The documentation builds
------------------------

``build-digests`` computes the digest of each given documentation build and compares
it with the digests that the package lists. A build that the package does not list
fails the check. If a listed build is not given, the check is not judged. The check
stands alone: the rebuild below does not wait for it. A build of the same commit on
another machine can have other bytes, for example a time in a file, and then it has
another digest. So keep the folder of the build together with the run bundles.

The run bundles and the rebuild
---------------------------------

With run bundles, the verifier works in this order.

1. ``bundle-digests`` computes the digest of each given bundle. A bundle that the
   package does not list is a mismatch and fails the check. If every given
   bundle is listed but a listed bundle is not given, the check is not judged.
   A mismatch outranks a missing bundle.
2. ``design-guard`` builds the design from the readers that the configuration
   names, with no run bundle, and compares it with the package. Each design node
   needs the same node hash, and each design edge needs to come from a reader. A
   change of requirement text since the package was made is a mismatch. The check
   reads the configured sources by hash and runs no git command.
3. Only when both passed, the rebuild runs. Otherwise ``rebuilt-evidence`` and
   ``snapshot-id`` are not judged, and nothing is rebuilt.

The rebuild reads the run bundles through the readers, collects the scope of the
package, and judges it with the package gate. It judges at the revision that the
package records and at the date of the snapshot timestamp that the recorded
identifier carries. It does not use today's date. It then compares the rebuilt
execution coverage record and the rebuilt coverage report with the recorded ones.
It mints the snapshot identifier again from the rebuilt scope, with the recorded
timestamp, and compares that too.

The rebuild judges with the ``verdict.lp`` of the package, and not with the rules of the
reader. A package without rules is older. The starter rules were part of affirmatrix then, so they
judge it. This is the only place where affirmatrix judges with its own copy.

The rebuild gives each design edge the state that the manifest records. An older package
records no states. Its scope was ready, so each design edge was active. A strong edge that the readers supply and the package does
not record keeps the state the readers give it. It shows as an unready edge, and
the rebuilt report then differs from the recorded one. ``affirmations`` shows the
affirmations separately, against the case.

``affirmations`` judges the case as it is now. When somebody withdrew the affirmation of a
design edge after the proof was made, the check fails and names the edge
(:need:`SEG-SREQ-484`). The package itself does not change.

A run bundle that the outcome extractor refuses ends the verb with exit status 2
and no report.

Where it lives
---------------

``affirmatrix.proof._verify`` holds the checks. ``affirmatrix.proof._stored``
holds the reader of a package directory and the summary for :cmd:`proof show`.
The reader is :func:`affirmatrix.case.read_package_directory`. It validates each
document with the schemas that the tool carries, so a package outside any case
reads the same way as one inside a case.

The verifier calls the configured readers. For this reason the proof component
may import the sources package, and ``tests/unit/test_import_layering.py`` lists
it. The sources package imports nothing above the records, so there is no cycle.
The verifier reads no repository, takes no current revision, and writes nothing.
