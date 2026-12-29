Proof Verifier
==============

The proof verifier reads an evidence package and checks it. A package is
sealed by its design root, and the other three documents are not. So the
verifier makes several checks and names each one. A check that needs more than
the package, such as the run bundles or the case, is made only when the
operator gives them. The verifier names every check it did not make, so a pass
never says more than the package supports.

Some checks need only the package: the root, the identity, the agreement of
the documents and the verdict the package records. They are made whatever else
is given. A package named by the path of its directory is read whether or not a
configuration file or a case exists (:need:`SEG-SREQ-270`).

The verifier judges a package at the revision the package records. It reads no
repository and needs no current revision.

When it rebuilds the evidence from run bundles, the verifier first checks that
the readers the configuration names supply the design the package records
(:need:`SEG-SREQ-244`). It then takes the state of each design edge from the
package (:need:`SEG-SREQ-526`). A package of an earlier version records no
states. Its design edges count as active, because the rules of affirmatrix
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
   agree on which outcomes are set aside and excused and, where the rules of
   affirmatrix judged the package, on which outcomes are skipped.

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

.. sreq:: The rules of affirmatrix accept only active design edges
   :id: SEG-SREQ-556
   :refines: SEG-SREQ-236, SEG-UN-092

   If the rules of affirmatrix judged an evidence package and the package records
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

   Where the rules of affirmatrix judged an evidence package, the proof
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

   Where the rules of affirmatrix judged an evidence package, the proof
   verifier shall report whether the member scope of that package is exactly
   the nodes of its design consistency proof, the outcomes of its execution
   coverage record and its coverage report, and the waivers its execution
   coverage record names.

.. sreq:: A package lists no unready edge
   :id: SEG-SREQ-268
   :refines: SEG-SREQ-236, SEG-UN-092

   Where the rules of affirmatrix judged an evidence package, the proof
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
version holds no rules. The rules of affirmatrix judged it, and the verifier
judges it with them.

Some checks of the documents compare the package with what the rules of
affirmatrix always give, for example a note for each skipped outcome. The rules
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
   package, whether it equals the rules of the running affirmatrix, the rules
   of the case that the verifier is given, or neither.

.. note::

   This statement is information. It fails no check: another version of
   affirmatrix can have other rules, and an assessor can lack the case.
