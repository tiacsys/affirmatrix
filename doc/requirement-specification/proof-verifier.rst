Proof Verifier
==============

The proof verifier reads an evidence package and checks it. The design root
seals the design, and the evidence manifest lists the digest of every other
file. Somebody who changes a package can calculate both again. So the verifier
makes several checks and names each one, and it compares the package with an
expected digest if the operator gives one. A check that needs more than
the package, such as the run bundles or the case, is made only when the
operator gives them. The verifier names every check it did not make, so a pass
never says more than the package supports.

Some checks need only the package: the digests of its files, the root, the
identity, the agreement of the documents and the verdict the package records. They are made whatever else
is given. A package named by the path of its directory is read whether or not a
configuration file or a case exists (:need:`SEG-SREQ-270`).

The verifier judges a package at the revision the package records. It reads no
repository and needs no current revision.

When it rebuilds the evidence from run bundles, the verifier first checks that
the readers the configuration names supply the design the package records
(:need:`SEG-SREQ-244`). It then takes the state of each design edge from the
package (:need:`SEG-SREQ-526`). A package of an earlier version records no
states. Its design edges count as active, because the starter rules
accepted no other state. The check of the affirmations (:need:`SEG-SREQ-241`)
checks the affirmations separately, against the case.

.. sreq:: The verifier reports each check it makes
   :id: SEG-SREQ-236
   :refines: SEG-SYS-005

   The proof verifier shall report, for every check it makes of an evidence
   package, whether the package passes that check.

.. sreq:: The design root is recomputed
   :id: SEG-SREQ-237
   :refines: SEG-SREQ-236, SEG-UN-092

   The proof verifier shall recompute the design root of an evidence package
   from the node hashes, the design edges, the scope and the revision that the
   package's design consistency proof records, and report whether it equals
   the recorded root.

.. sreq:: The documents agree on what the package is
   :id: SEG-SREQ-238
   :refines: SEG-SREQ-236, SEG-UN-092

   The proof verifier shall report whether the documents of an evidence
   package agree on the snapshot, the requested scope and the revision.

.. sreq:: The documents agree on the evidence
   :id: SEG-SREQ-239
   :refines: SEG-SREQ-236, SEG-UN-094

   The proof verifier shall report whether every outcome and every finding
   that the documents of an evidence package name is a member of the package's
   scope, and whether the execution coverage record and the coverage report
   agree on which outcomes are set aside and excused and, where the starter
   rules judged the package, on which outcomes are skipped.

.. sreq:: A package records an unblocked scope
   :id: SEG-SREQ-240
   :refines: SEG-SREQ-236, SEG-UN-092

   The proof verifier shall report whether the coverage report of an
   evidence package records the scope as not blocked.

.. sreq:: Affirmations stand behind the design edges
   :id: SEG-SREQ-241
   :refines: SEG-SREQ-236, SEG-UN-095

   While it is given a case, the proof verifier shall report, for every
   strong edge of an evidence package's design set, whether the case holds a
   review event that binds the edge's endpoints to the node hashes the
   package records for them.

.. sreq:: An edge that a project accepts without an affirmation is named
   :id: SEG-SREQ-530
   :refines: SEG-SREQ-241, SEG-SYS-016

   Where the rules of a case judged an evidence package and the package records a
   design edge as not active, the proof verifier shall name this edge and its
   state, and shall not fail the package because of this state or because a case
   that it is given holds no review event for the edge.

.. sreq:: The starter rules accept only active design edges
   :id: SEG-SREQ-556
   :refines: SEG-SREQ-236, SEG-UN-092

   If the starter rules judged an evidence package and the package records
   a design edge as not active, then the proof verifier shall report the check for
   an unblocked scope as failed, naming the edge and its state.

.. sreq:: The case still holds the last act the package names
   :id: SEG-SREQ-474
   :refines: SEG-SREQ-236, SEG-UN-095

   While it is given a case, if the chain of the case does not hold the last act
   that the evidence package names, then the proof verifier shall report the check
   of the affirmations as failed, naming the act.

.. sreq:: A withdrawn affirmation does not stand behind a design edge
   :id: SEG-SREQ-484
   :refines: SEG-SREQ-241, SEG-UN-100

   If every review event that binds a design edge is withdrawn, then the proof
   verifier shall report the check of the affirmations as failed, naming the
   edge.

.. sreq:: A bundle the package does not list is a mismatch
   :id: SEG-SREQ-242
   :refines: SEG-SREQ-236, SEG-UN-094

   If a run bundle given to the proof verifier has a digest that the
   evidence package does not list, then the proof verifier shall report a
   mismatch.

.. sreq:: A listed bundle that is not given leaves the evidence unjudged
   :id: SEG-SREQ-243
   :refines: SEG-SREQ-236, SEG-UN-094

   If an evidence package lists the digest of a run bundle and the proof
   verifier is given run bundles but none with that digest, then the proof
   verifier shall report that the evidence cannot be judged.

.. sreq:: The documentation builds are the ones that the package lists
   :id: SEG-SREQ-438
   :refines: SEG-SREQ-236, SEG-UN-092

   While it is given documentation builds, the proof verifier shall report
   whether the digests of these builds are the digests of documentation
   builds that the evidence package lists.

.. sreq:: The configured design must be the package's design
   :id: SEG-SREQ-244
   :refines: SEG-SREQ-236, SEG-UN-092

   If the readers the configuration names do not supply a design node of an
   evidence package with the node hash the package records, or do not supply
   a design edge the package records, then the proof verifier shall report
   that the evidence cannot be judged.

.. sreq:: The evidence follows from the bundles
   :id: SEG-SREQ-245
   :refines: SEG-SREQ-236, SEG-UN-094

   While it is given run bundles whose digests the package lists, the proof
   verifier shall report whether the outcomes and findings it rebuilds from
   those run bundles at the revision the package records, judged at the date
   of the snapshot timestamp that the recorded snapshot identifier carries,
   equal the outcomes and findings the package records.

.. sreq:: The snapshot identifier follows from the scope
   :id: SEG-SREQ-246
   :refines: SEG-SREQ-236, SEG-UN-092

   While it rebuilds the evidence of an evidence package, the proof verifier
   shall report whether the snapshot identifier minted from the rebuilt
   scope, with the timestamp the recorded identifier carries, equals the
   recorded identifier.

.. sreq:: The snapshot identifier is the package's directory name
   :id: SEG-SREQ-264
   :refines: SEG-SREQ-236

   The proof verifier shall report whether the snapshot identifier that an
   evidence package records equals the name of the package's directory.

.. sreq:: The outcomes of the record are fresh
   :id: SEG-SREQ-265
   :refines: SEG-SREQ-236, SEG-UN-094

   Where the starter rules judged an evidence package, the proof
   verifier shall report whether every outcome in the execution coverage
   record of that package carries the revision the package records.

.. sreq:: No outcome of the record is also stale
   :id: SEG-SREQ-266
   :refines: SEG-SREQ-236, SEG-UN-094

   The proof verifier shall report whether any outcome of an evidence
   package's execution coverage record is also listed as stale in its
   coverage report.

.. sreq:: The member scope is what the documents name
   :id: SEG-SREQ-267
   :refines: SEG-SREQ-236, SEG-UN-092

   Where the starter rules judged an evidence package, the proof
   verifier shall report whether the member scope of that package is exactly
   the nodes of its design consistency proof, the outcomes of its execution
   coverage record and its coverage report, and the waivers its execution
   coverage record names.

.. sreq:: A package lists no unready edge
   :id: SEG-SREQ-268
   :refines: SEG-SREQ-236, SEG-UN-092

   Where the starter rules judged an evidence package, the proof
   verifier shall report whether the coverage report of that package lists any
   unready edge.

.. sreq:: A package holds no finding that blocks
   :id: SEG-SREQ-269
   :refines: SEG-SREQ-236, SEG-UN-092

   The proof verifier shall report whether the coverage report of an
   evidence package holds any finding that blocks.

The rules of a package
----------------------

The verifier judges the rebuilt evidence with the rules that the package holds,
and not with the rules of the case or of its own version. It does not trust these
rules: they pass the same checks as the rules of a case. A package of an earlier
version holds no rules. The starter rules judged it, and the verifier
judges it with them.

Some checks of the documents compare the package with what the starter
rules always give, for example a note for each skipped outcome. The rules
of a case can leave such a note out, or accept an edge that is not active. So
the verifier makes these checks only if the package does not say that the rules
of a case judged it. The check for findings that block
(:need:`SEG-SREQ-269`) is made for every package.

.. sreq:: The rebuilt evidence is judged with the rules of the package
   :id: SEG-SREQ-524
   :refines: SEG-SREQ-245, SEG-SYS-016, SEG-UN-107

   Where an evidence package holds the rules that judged it, the proof verifier
   shall judge the evidence that it rebuilds with these rules.

.. sreq:: A package that lacks its rules cannot be read
   :id: SEG-SREQ-531
   :refines: SEG-SREQ-236, SEG-UN-107

   If an evidence package names a file of rules that is not one of the files of
   rules in the package itself, or names the rules for the states of the edges as
   rules of the case, then the proof verifier shall refuse to read the package,
   naming the file.

.. sreq:: Refused rules leave the evidence unjudged
   :id: SEG-SREQ-525
   :refines: SEG-SREQ-236, SEG-UN-106

   If the satisfaction evaluator refuses the rules that an evidence package
   holds, then the proof verifier shall report that the evidence cannot be
   judged, naming the reason.

.. sreq:: Each design edge has one recorded state
   :id: SEG-SREQ-557
   :refines: SEG-SREQ-236, SEG-UN-092

   Where an evidence package holds the rules that judged it, the proof verifier
   shall report whether the package records exactly one state for each edge of its
   design set and no state for any other edge.

.. sreq:: The states of the design edges come from the package
   :id: SEG-SREQ-526
   :refines: SEG-SREQ-245

   Where an evidence package records the states of its design edges, the proof
   verifier shall judge the evidence that it rebuilds with these states.

.. sreq:: The rules of the package count for its snapshot identifier
   :id: SEG-SREQ-527
   :refines: SEG-SREQ-246

   Where an evidence package holds the rules that judged it, the proof verifier
   shall include these rules when it mints the snapshot identifier for the
   comparison.

.. sreq:: The verifier says whose rules a package holds
   :id: SEG-SREQ-528
   :refines: SEG-SREQ-236, SEG-UN-107

   The proof verifier shall state, for each file of rules in an evidence
   package, whether it equals the file that the running affirmatrix ships, the
   rules of the case that the verifier is given, or neither.

.. note::

   This statement is information. It fails no check: another version of
   affirmatrix can ship other rules, and an assessor can lack the case.

The digest of a package
-----------------------

The proof generator describes the digest of a package (:doc:`proof-generator`).
The verifier makes two checks with it. The first one compares the files with the
list in the manifest. It needs only the package, and it finds a change by
accident or a careless one. The second one compares the package with the digest
that the operator expects. It also finds a change by somebody who calculated the
list again.

A package of an earlier version lists no files. Somebody can also remove all the
newer fields from a package, so that it looks like an earlier one. The verifier
cannot see this without an expected digest.

.. sreq:: The files are the ones that the manifest lists
   :id: SEG-SREQ-537
   :refines: SEG-SREQ-236, SEG-SYS-017, SEG-UN-111

   Where the evidence manifest lists the files of an evidence package, the proof
   verifier shall report whether the files of the package, apart from the
   manifest, are exactly the listed files with exactly the recorded SHA-256,
   naming each file that is not.

.. sreq:: A package without a list of files says that they are not checked
   :id: SEG-SREQ-538
   :refines: SEG-SREQ-537

   Where the evidence manifest lists no files, the proof verifier shall report
   the check of the files as not made.

.. sreq:: A manifest with only some of the newer fields is refused
   :id: SEG-SREQ-539
   :refines: SEG-SREQ-537

   If an evidence manifest holds one of the list of files, the files of rules,
   the states of the design edges and the versions, but not all four, then the
   proof verifier shall refuse to read the package, naming what is missing.

.. sreq:: A package holds only regular files
   :id: SEG-SREQ-540
   :refines: SEG-SREQ-537

   If the directory of an evidence package holds anything other than a regular
   file, such as a symbolic link or a directory, then the proof verifier shall
   refuse to read the package, naming it.

.. sreq:: A document that gives a field two times is refused
   :id: SEG-SREQ-550
   :refines: SEG-SREQ-236, SEG-UN-092

   If a document of an evidence package gives the same field of one object two
   times, then the proof verifier shall refuse to read the package, naming the
   document and the field.

.. note::

   A person can read the first value, and a program takes the last one. The
   digests do not show this, because the bytes are the same for both.

.. sreq:: The package is the expected one
   :id: SEG-SREQ-541
   :refines: SEG-SREQ-236, SEG-SYS-017, SEG-UN-110

   While it is given an expected digest, the proof verifier shall report the
   evidence package as the expected one when, and only when, the SHA-256 of the
   bytes of the evidence manifest is this digest and the check of the files
   passes.

.. sreq:: The digest of a package without a list of files covers only the manifest
   :id: SEG-SREQ-542
   :refines: SEG-SREQ-541

   If the SHA-256 of an evidence manifest that lists no files is the expected
   digest, then the proof verifier shall report that it cannot judge whether the
   package is the expected one, because the digest covers only the manifest.

.. sreq:: A wrong digest stops no other check
   :id: SEG-SREQ-543
   :refines: SEG-SREQ-236, SEG-UN-092

   If the check of the files or the check against the expected digest fails,
   then the proof verifier shall still make every other check that it makes for
   an unchanged package.

.. sreq:: Another version is named
   :id: SEG-SREQ-544
   :refines: SEG-SREQ-236, SEG-UN-112

   If an evidence package records another version of affirmatrix, or of the
   program that evaluates the rules, than the running one, then the proof
   verifier shall state both versions.

.. note::

   The statement on the versions is information and fails no check.
