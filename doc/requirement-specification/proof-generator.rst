Proof Generator
===============

The proof generator assembles an evidence package for a defined scope: what
the package contains, what it must carry so a reader can recompute its claims
without the graph in hand, and what it must leave untouched while doing so.
Its requirements also cover the refusal path — when the proof gate reports a
scope blocked, no part of a package for that scope comes into existence, and
the refusal arrives with the gate's report attached.

.. sreq:: An evidence package has four parts
   :id: SEG-SREQ-035
   :refines: SEG-SYS-005

   The proof generator shall assemble every evidence package from a design
   consistency proof, an execution coverage record, a coverage report, and an
   evidence manifest.

.. sreq:: Scope is collected over strong edges
   :id: SEG-SREQ-036
   :refines: SEG-SYS-005, SEG-UN-021

   The proof generator shall include in a package's scope every node reachable
   from the requested requirements through strong edges, where a Refines edge
   leads only from a requirement to the requirements that refine it, never
   to the requirement it refines.

.. sreq:: Scope carries the evidence for what it covers
   :id: SEG-SREQ-066
   :refines: SEG-SYS-005

   The proof generator shall include in a package's scope every test
   outcome confirming an in-scope test specification and every waiver
   excusing an in-scope test outcome.

.. sreq:: Packages carry what their root recomputes from
   :id: SEG-SREQ-037
   :refines: SEG-SYS-005

   The proof generator shall record in every evidence package every input
   from which that package's design root is recomputed: the node hashes and
   the edges of its design set, the requested scope, and the revision the
   scope was judged against.

.. sreq:: A package's root is sealed over nothing but the design, scope and revision
   :id: SEG-SREQ-133
   :refines: SEG-SYS-005

   The proof generator shall compute every evidence package's design root
   over the node hashes and edges of its design set, the requested scope
   and the revision, and over nothing else.

.. sreq:: Packages say whether their scope is total
   :id: SEG-SREQ-039
   :refines: SEG-SYS-005, SEG-UN-028, SEG-UN-097

   The proof generator shall report in every evidence package whether that
   package's scope includes every requirement that refines no other
   requirement.

.. note::

   A requirement that refines no other requirement is *top-level*. A
   ``refines`` edge to a requirement that is absent from the graph does not
   count: the requirement at its source is top-level too.

.. sreq:: Stale outcomes are excluded
   :id: SEG-SREQ-040
   :refines: SEG-SYS-005, SEG-UN-029

   The proof generator shall exclude from an evidence package every outcome
   the gate evaluator reports as stale.

.. sreq:: Generation changes nothing
   :id: SEG-SREQ-041
   :refines: SEG-SYS-005, SEG-US-032

   The proof generator shall leave node, edge and affirmation state unchanged
   when it generates an evidence package.

.. sreq:: Snapshot identifiers are portable path names
   :id: SEG-SREQ-052
   :refines: SEG-SYS-005

   The proof generator shall mint every snapshot identifier using only
   characters that are valid in a file name on both POSIX and Windows
   filesystems.

.. sreq:: A blocked scope yields no package at all
   :id: SEG-SREQ-046
   :refines: SEG-SYS-008

   If the proof gate reports a scope as blocked, then the proof generator
   shall produce no part of an evidence package for that scope.

.. sreq:: Refusals are explained
   :id: SEG-SREQ-047
   :refines: SEG-SYS-008

   The proof generator shall accompany every refusal with the gate's report
   for the refused scope.

.. sreq:: Only blocked scopes are refused
   :id: SEG-SREQ-048
   :refines: SEG-SYS-008

   The proof generator shall refuse only those scopes the proof gate reports
   as blocked.

.. sreq:: Packages record the run bundles they used
   :id: SEG-SREQ-226
   :refines: SEG-SYS-013

   The proof generator shall record in every evidence package the digest of
   every run bundle that supplied a test outcome in the package's scope.

.. sreq:: Packages record the documentation builds they were read from
   :id: SEG-SREQ-437
   :refines: SEG-SYS-005

   The proof generator shall record in every evidence package the digest of
   every documentation build that the current stream was read from.

.. sreq:: Packages name the last act of affirmation
   :id: SEG-SREQ-472
   :refines: SEG-SYS-005

   Where the case holds an act of affirmation, the proof generator shall record in
   every evidence package the identifier of the last act of the chain, outside the
   design root.

The rules that judged the scope
-------------------------------

An assessor has to read the rules to know what a proof claims. So a package
holds a copy of them, beside its four parts. The rules for the states of the
edges are always those of affirmatrix. The rules for satisfaction and the gate
are those of affirmatrix or those of the case. The design root does not cover the
rules (:need:`SEG-SREQ-133`), and the snapshot identifier does.

.. sreq:: Packages hold the rules that judged them
   :id: SEG-SREQ-520
   :refines: SEG-SYS-005, SEG-SYS-016, SEG-UN-107

   The proof generator shall put into every evidence package, beside its four
   parts, a copy of every file of rules that judged the scope, byte for byte.

.. sreq:: Packages say whose rules judged them
   :id: SEG-SREQ-521
   :refines: SEG-SREQ-520, SEG-UN-107

   The proof generator shall record in every evidence package, for each file of
   rules in it, whether these are the rules of affirmatrix or the rules of the
   case.

.. sreq:: Other rules give another snapshot identifier
   :id: SEG-SREQ-522
   :refines: SEG-SREQ-520

   The proof generator shall mint different snapshot identifiers for evidence
   packages that different rules judged, also if the packages are equal in
   everything else.

.. sreq:: No outcome of the scope is lost
   :id: SEG-SREQ-555
   :refines: SEG-SYS-005, SEG-SYS-016, SEG-UN-029

   The proof generator shall record every test outcome of a package's scope in the
   execution coverage record, unless the coverage report of the package names the
   outcome as stale.

.. sreq:: No package for an edge with an absent end
   :id: SEG-SREQ-533
   :refines: SEG-SYS-005, SEG-SYS-016

   If a strong edge that touches the scope has an end that is absent from the
   graph, then the proof generator shall write no evidence package, whatever the
   rules of the case decide.

.. note::

   A package records the content of each item. There is no content to record for an
   absent item, so nobody could check the package.

.. sreq:: Packages record the state of each design edge
   :id: SEG-SREQ-523
   :refines: SEG-SYS-005, SEG-SYS-016

   The proof generator shall record in every evidence package, outside the
   design root, the state of every edge of its design set.

.. note::

   The starter rules let only active design edges into a package. The
   rules of a case can accept other states. Without the recorded states, nobody
   can judge such a package again.

The digest of a package
-----------------------

The evidence manifest lists every other file of the package with its SHA-256.
*The digest of the package* is the SHA-256 of the bytes of the manifest. It is
written as ``sha256:`` and 64 hexadecimal digits in small letters. If one byte of
one file changes, either the list or the digest does not match any more.

A package cannot hold its own digest. Everybody who changes a package can also
calculate the list again. So the digest protects a package only if it reaches the
assessor on another way than the package. It does not show who made the package.

The snapshot identifier does not cover the digests and the versions. The same
case, judged with another version of a program, is the same proof.

.. sreq:: The manifest lists every other file of the package
   :id: SEG-SREQ-534
   :refines: SEG-SYS-005, SEG-SYS-017, SEG-UN-111

   The proof generator shall record in the evidence manifest the name and the
   SHA-256 of the bytes of every other file of the evidence package.

.. sreq:: The manifest is written last
   :id: SEG-SREQ-535
   :refines: SEG-SREQ-534

   The proof generator shall write the evidence manifest of a package only
   after every other file of the package is complete.

.. note::

   A directory without a manifest is no package. So a package is never read if
   its generation broke off.

.. sreq:: Packages record the versions of the programs that judged them
   :id: SEG-SREQ-536
   :refines: SEG-SYS-005, SEG-UN-112

   The proof generator shall record in every evidence package the version of
   affirmatrix and the version of the program that evaluated the rules.
