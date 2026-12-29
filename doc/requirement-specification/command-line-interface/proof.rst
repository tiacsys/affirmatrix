Proof
=====

The verbs that ask the gate, generate a package, and show or verify one.

.. sreq:: The operator asks the gate about a scope, generates the package, and shows and verifies a package
   :id: SEG-SREQ-089
   :refines: SEG-SYS-010, SEG-UN-022

   The command-line interface shall let the operator ask the proof gate
   about a scope's readiness, generate an evidence package for it, and show
   and verify an evidence package, each as its own verb.

.. sreq:: proof check reports the gate's coverage verdict
   :id: SEG-SREQ-090
   :refines: SEG-SREQ-089

   The command-line interface shall have :cmd:`proof check` report the coverage
   the gate finds for a requested scope, without generating a package.

.. sreq:: Proof check's machine-readable output is the coverage report
   :id: SEG-SREQ-091
   :refines: SEG-SREQ-090, SEG-UN-087

   For :cmd:`proof check`, the command-line interface shall render its
   machine-readable output as exactly the coverage report the gate
   produced.

.. sreq:: proof generate assembles and persists the package, or refuses
   :id: SEG-SREQ-092
   :refines: SEG-SREQ-089, SEG-UN-025

   The command-line interface shall have :cmd:`proof generate` assemble and
   persist an evidence package for a requested scope when the gate finds
   it ready, and refuse with the gate's report otherwise.

.. sreq:: A proof needs committed affirmations
   :id: SEG-SREQ-473
   :refines: SEG-SREQ-089, SEG-UN-095

   If the last commit of the case does not hold every act of affirmation of the
   case, then the command-line interface shall refuse :cmd:`proof check` and
   :cmd:`proof generate` with status 2, naming the acts.

.. sreq:: The rules of the case judge a scope
   :id: SEG-SREQ-510
   :refines: SEG-SYS-016, SEG-SREQ-089, SEG-UN-105

   The command-line interface shall have :cmd:`proof check` and
   :cmd:`proof generate` judge the scope with the rules that the case names,
   and never with other rules.

.. sreq:: A case without rules cannot be judged
   :id: SEG-SREQ-586
   :refines: SEG-SREQ-095, SEG-SYS-016, SEG-UN-106

   If the case names no rules, then the command-line interface shall have
   :cmd:`proof check` and :cmd:`proof generate` name the configuration of the
   case and exit with status 2, a request it could not judge.

.. note::

   affirmatrix does not use the starter rules in this place. Another version can
   ship other starter rules, and the same case would then get another answer
   without a change in the case.

.. sreq:: Refused rules cannot judge
   :id: SEG-SREQ-516
   :refines: SEG-SREQ-095, SEG-SYS-016, SEG-UN-106

   If the rules of the case are refused, then the command-line interface shall
   have :cmd:`proof check` and :cmd:`proof generate` render the reason and exit
   with status 2, a request it could not judge.

.. sreq:: A proof needs committed rules
   :id: SEG-SREQ-518
   :refines: SEG-SREQ-092, SEG-SYS-016, SEG-UN-024

   If the rules that judge the scope are not the rules that the last commit of
   the case names and holds, then the command-line interface shall refuse
   :cmd:`proof generate` with status 2, naming the file of rules that is not
   committed.

.. note::

   A commit holds what its identifier stands for. Git can be told to show other
   content in its place, for example with a replacement object. Such content is not
   committed.

.. sreq:: proof check says that the rules are not committed
   :id: SEG-SREQ-519
   :refines: SEG-SREQ-090, SEG-SYS-016

   If the rules that judge the scope are not the rules that the last commit of
   the case names and holds, then the command-line interface shall have
   :cmd:`proof check` name the file of rules that is not committed, beside the
   verdict that it reports.

.. sreq:: proof generate reports the digest of the package
   :id: SEG-SREQ-545
   :refines: SEG-SREQ-092, SEG-SYS-017, SEG-UN-108

   The command-line interface shall have :cmd:`proof generate` report the digest
   of the package that it generated, also in its machine-readable output.

.. sreq:: Generation defaults to the case
   :id: SEG-SREQ-093
   :refines: SEG-SREQ-092, SEG-UN-001, SEG-UN-027

   While :cmd:`proof generate` is given no output directory, the command-line
   interface shall write the generated package under the case.

.. sreq:: An output directory relocates generation's write root
   :id: SEG-SREQ-094
   :refines: SEG-SREQ-092, SEG-UN-027

   Where :cmd:`proof generate` is given an output directory, the command-line
   interface shall write the whole generated package under it instead of
   the case.

.. sreq:: proof show reports a package
   :id: SEG-SREQ-247
   :refines: SEG-SREQ-089, SEG-UN-096

   The command-line interface shall let the operator show an evidence
   package, as its own verb.

.. sreq:: A package is named three ways
   :id: SEG-SREQ-248
   :refines: SEG-SREQ-247, SEG-UN-025, SEG-UN-090

   The command-line interface shall let the operator name an evidence package
   for :cmd:`proof show` and :cmd:`proof verify` by its snapshot identifier, by
   a unique prefix of that identifier, or by the path of its directory.

.. sreq:: An ambiguous prefix is refused
   :id: SEG-SREQ-249
   :refines: SEG-SREQ-247, SEG-UN-090

   If a prefix names more than one evidence package, then the command-line
   interface shall exit with status 2, a request it could not judge, naming
   the packages.

.. sreq:: proof show reports what the package records
   :id: SEG-SREQ-250
   :refines: SEG-SREQ-247, SEG-UN-097

   The command-line interface shall have :cmd:`proof show` report an evidence
   package's snapshot, requested scope, member scope, revision, totality,
   design root, run bundle digests and the gate's recorded findings, and, for
   each requirement in the scope, the specifications, outcomes and
   implementations the package records for it.

.. sreq:: proof show reports the documentation builds
   :id: SEG-SREQ-439
   :refines: SEG-SREQ-247, SEG-UN-096

   The command-line interface shall have :cmd:`proof show` report the digests of
   the documentation builds that an evidence package lists.

.. sreq:: proof show reports the last act
   :id: SEG-SREQ-475
   :refines: SEG-SREQ-247, SEG-UN-095

   The command-line interface shall have :cmd:`proof show` report the last act
   of affirmation that an evidence package names.

.. sreq:: proof show reports whose rules judged the package
   :id: SEG-SREQ-529
   :refines: SEG-SREQ-247, SEG-UN-107

   The command-line interface shall have :cmd:`proof show` report each file of
   rules that an evidence package holds and whose rules they are, or that the
   package does not record the rules that judged it.

.. sreq:: proof show reports the design edges that are not active
   :id: SEG-SREQ-558
   :refines: SEG-SREQ-247, SEG-SYS-016, SEG-UN-097

   The command-line interface shall have :cmd:`proof show` report each design edge
   that an evidence package records as not active, with its state.

.. sreq:: proof show reports the digest of the package
   :id: SEG-SREQ-546
   :refines: SEG-SREQ-247, SEG-UN-108

   The command-line interface shall have :cmd:`proof show` report the digest of
   an evidence package, and that it did not check the files of the package
   against it.

.. sreq:: proof show reports the versions that a package records
   :id: SEG-SREQ-559
   :refines: SEG-SREQ-247, SEG-UN-112

   The command-line interface shall have :cmd:`proof show` report the version of
   affirmatrix and the version of the program that evaluated the rules, as an
   evidence package records them, or that the package does not record them.

.. sreq:: A legacy package says its digests are not recorded
   :id: SEG-SREQ-251
   :refines: SEG-SREQ-247

   Where an evidence package records no run bundle digest, the command-line
   interface shall have :cmd:`proof show` report that none is recorded.

.. sreq:: proof show reads the package alone
   :id: SEG-SREQ-252
   :refines: SEG-SREQ-247

   The command-line interface shall read no run bundle and no current stream
   in :cmd:`proof show`.

.. sreq:: proof show judges nothing
   :id: SEG-SREQ-253
   :refines: SEG-SREQ-247

   When :cmd:`proof show` has read the package, the command-line interface shall
   exit with status 0, whatever the package records.

.. sreq:: proof verify checks a package
   :id: SEG-SREQ-255
   :refines: SEG-SREQ-089, SEG-UN-091

   The command-line interface shall let the operator verify an evidence
   package with the checks of the proof verifier, as its own verb.

.. sreq:: Every check is named
   :id: SEG-SREQ-256
   :refines: SEG-SREQ-255

   The command-line interface shall have :cmd:`proof verify` report each check
   by name as passed, failed or not judged, and name each check it did not make.

.. sreq:: Runs are named at invocation for verification
   :id: SEG-SREQ-257
   :refines: SEG-SREQ-255, SEG-UN-093

   Where an invocation of :cmd:`proof verify` gives the locations of
   verification runs, the command-line interface shall give exactly
   those runs to the proof verifier.

.. sreq:: Documentation builds are named at invocation for verification
   :id: SEG-SREQ-440
   :refines: SEG-SREQ-255, SEG-UN-092

   Where an invocation of :cmd:`proof verify` gives the locations of
   documentation builds, the command-line interface shall give exactly
   those builds to the proof verifier.

.. sreq:: The expected digest is named at invocation
   :id: SEG-SREQ-547
   :refines: SEG-SREQ-255, SEG-SYS-017, SEG-UN-109

   Where an invocation of :cmd:`proof verify` gives an expected digest, the
   command-line interface shall give exactly this digest to the proof verifier.

.. sreq:: An expected digest that is no digest is refused
   :id: SEG-SREQ-548
   :refines: SEG-SREQ-547, SEG-UN-086

   If the expected digest is anything other than ``sha256:`` and 64 hexadecimal
   digits in small letters, then the command-line interface shall exit with
   status 2, a request it could not judge, before it reads the package.

.. sreq:: proof verify says that no expected digest was given
   :id: SEG-SREQ-549
   :refines: SEG-SREQ-255, SEG-UN-110

   While an invocation of :cmd:`proof verify` gives no expected digest, the
   command-line interface shall state, also in its machine-readable output, that
   nothing shows whether the package is the one that was sent.

.. sreq:: Affirmations are checked on request
   :id: SEG-SREQ-258
   :refines: SEG-SREQ-255, SEG-UN-095

   Where an invocation of :cmd:`proof verify` asks for the affirmations to be
   checked, the command-line interface shall give the case of that
   invocation to the proof verifier.

.. sreq:: A failed check is the negative verdict
   :id: SEG-SREQ-259
   :refines: SEG-SREQ-255, SEG-UN-092

   If a check of :cmd:`proof verify` fails, then the command-line interface
   shall exit with status 1, its negative verdict.

.. sreq:: An unjudged check is a request it could not judge
   :id: SEG-SREQ-260
   :refines: SEG-SREQ-255, SEG-UN-092

   While no check of :cmd:`proof verify` has failed and a check it was asked to
   make cannot be judged, the command-line interface shall exit with status 2, a
   request it could not judge.

.. sreq:: A verified package is the positive verdict
   :id: SEG-SREQ-261
   :refines: SEG-SREQ-255

   While every check of :cmd:`proof verify` that was made has passed and every
   check it was asked to make was judged, the command-line interface shall
   exit with status 0, its positive verdict.

.. sreq:: proof verify needs no revision
   :id: SEG-SREQ-262
   :refines: SEG-SREQ-255

   The command-line interface shall obtain no implementation revision for
   :cmd:`proof verify`.

.. sreq:: show and verify write nothing
   :id: SEG-SREQ-263
   :refines: SEG-SREQ-089

   The command-line interface shall write nothing in response to
   :cmd:`proof show` and :cmd:`proof verify`.

.. sreq:: A package named by its path is read without a configuration or a case
   :id: SEG-SREQ-270
   :refines: SEG-SREQ-089, SEG-UN-090

   Where an invocation of :cmd:`proof show` or :cmd:`proof verify` names an
   evidence package by the path of its directory, the command-line interface
   shall read that package whether or not a configuration or a case exists.

.. sreq:: An unreadable package cannot be judged
   :id: SEG-SREQ-254
   :refines: SEG-SREQ-095, SEG-UN-090

   If the evidence package named to :cmd:`proof show` or :cmd:`proof verify`
   cannot be read, then the command-line interface shall exit with status 2, a
   request it could not judge.
