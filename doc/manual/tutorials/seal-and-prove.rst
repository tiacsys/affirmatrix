Sealing a proof
===============

.. admonition:: Prerequisites

   - The case of :doc:`detect-drift`: the limit is 85 °C, and all nine links are active.

Active links help you. A *proof* helps somebody else. It is a set of files that says:
this is the design, people affirmed all of it, and these tests passed. You make one for
the need that the water never boils over.

Ask first
---------

:cmd:`proof check` says what still blocks a proof, and writes nothing. The *scope* is
the need, with everything below it:

.. code-block:: console

   $ affirmatrix proof check --scope WH-NEED-1
   the verification run test-run has no location on this machine, and its results would be missing: give it in case/affirmatrix.local.yaml or with --input NAME=PATH
   $ echo $?
   2

A proof needs test results. The configuration names an input ``test-run``, and leaves its
place open, because every run lies in a directory of its own. ``--input`` gives the place
for one command. Take the run of the second state, from before the code changed:

.. code-block:: console

   $ affirmatrix proof check --scope WH-NEED-1 --input test-run=runs/2-limit-lowered
   blocked: True
     warning: the requirement's own coverage is incomplete (WH-REQ-1)
     warning: the requirement's own coverage is incomplete (WH-REQ-2)
     info: outcome's recorded revision differs from the current revision (2-limit-lowered-host-water_heater.unit/TC_OFF_ABOVE_LIMIT)
     info: outcome's recorded revision differs from the current revision (2-limit-lowered-host-water_heater.unit/TC_OFF_WITHOUT_TEMPERATURE)
   $ echo $?
   1

All these tests passed, but they ran on the old code. A test run names the commit that it
tested, and this is not the current one. So the results do not count, and both
requirements have no test. Now take the right run:

.. code-block:: console

   $ affirmatrix proof check --scope WH-NEED-1 --input test-run=runs/3-code-follows
   blocked: False
   $ echo $?
   0

Make the proof
--------------

.. code-block:: console

   $ affirmatrix proof generate --scope WH-NEED-1 --input test-run=runs/3-code-follows
   snapshot: <snapshot>
   wrote core.lp: …/case/proofs/<snapshot>/core.lp
   wrote coverage_report: …/case/proofs/<snapshot>/coverage_report.jsonld
   wrote design_consistency_proof: …/case/proofs/<snapshot>/design_consistency_proof.jsonld
   wrote evidence_manifest: …/case/proofs/<snapshot>/evidence_manifest.jsonld
   wrote execution_coverage_record: …/case/proofs/<snapshot>/execution_coverage_record.jsonld
   wrote verdict.lp: …/case/proofs/<snapshot>/verdict.lp
   digest: <digest>

The name of the *snapshot* is the time, and a fingerprint of the content. Yours is
different. The *digest* is one hash for the whole package, and you need it when you send the
proof. If something had blocked the proof, affirmatrix would have written nothing at
all.

Look inside
-----------

.. code-block:: console

   $ affirmatrix proof show <snapshot>
   snapshot: <snapshot>
   digest: <digest> (the files are not checked against it)
   revision: ef6c8f74b7f7288ba05506ecbef898474fbca8f8
   design root: aaf79d82479c7981a73daa5c6701442f9235fdb460cc2fb32ad970aa7f70bb51
   requested scope: WH-NEED-1
   member scope: 9 names
   total: no
   run bundles: sha256:bbacc8e17eac66c73463a3c3128c673ef9b8e84b2a384ad5ffc5be5f84b47309
   documentation builds: sha256:e322f216711dff79885b0b29932b7eba760065fb2071cfbc567a05a0e429d23c
   last act: fdd1998faa691d616725805be712ba3605dcb67ed7a385ff2d50e6d25b6601e2
   rules:
     core.lp: affirmatrix
     verdict.lp: case
   design edges not active: 0
   versions: affirmatrix …, clingo …
   findings: 0
   requirements:
     WH-NEED-1
       refined by: WH-REQ-1, WH-REQ-2
       specifications: none
       implementations: none
       outcomes: none
     WH-REQ-1
       refined by: none
       specifications: TC_OFF_ABOVE_LIMIT
       implementations: IMPL-heater_is_on
       outcomes: 3-code-follows-host-water_heater.unit/TC_OFF_ABOVE_LIMIT passed
     WH-REQ-2
       refined by: none
       specifications: TC_OFF_WITHOUT_TEMPERATURE
       implementations: IMPL-temperature_is_valid
       outcomes: 3-code-follows-host-water_heater.unit/TC_OFF_WITHOUT_TEMPERATURE passed

The six files behind this summary are:

- ``design_consistency_proof.jsonld``: every node with its hash and every link. The
  *design root* is one hash over all of them.
- ``execution_coverage_record.jsonld``: the test results.
- ``coverage_report.jsonld``: the answer of :cmd:`proof check` at this moment.
- ``evidence_manifest.jsonld``: the scope, the digests of the test run and of the
  documentation build, and the last act of the case. It also lists the five other files, each
  with its digest, and the versions of the programs that judged the case.
- ``core.lp`` and ``verdict.lp``: the rules that decided. ``affirmatrix`` after a name
  says that the rules are a part of affirmatrix, and ``case`` that they are the rules of
  the case. A project can :doc:`change its rules <../howto/bring-your-own-rules>`.

``total: no`` says that the case has another need, and that this proof does not speak
about it. A proof always says how much it covers.

Commit the proof
----------------

As with an affirmation, the files are a draft until you commit them:

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -q -m "Prove that the water does not boil over"

Send the proof
--------------

Somebody can change a file on its way to the reader. The digest finds this. It is the
SHA-256 of the manifest, and the manifest holds the digests of all other files. So one other
byte in any file gives another digest, or a file that does not agree with the manifest.

But anybody can calculate a new digest for a changed package. So send two things on two
ways:

- the directory ``case/proofs/<snapshot>``, for example as an archive
- the digest, in a way that nobody can change together with the package: on paper, in a
  signed message, or by telephone

Always send the whole digest, not only its first digits. :cmd:`proof show` prints it again
at any time, as long as the files have the same bytes.

git can convert the line ends of the files when somebody clones the case, for example with
``core.autocrlf=true`` on Windows. The files then have other bytes, and the digest does not
fit a genuine package. So send the directory as an archive, or turn this conversion off.

What a proof does not say
-------------------------

It does not say that the code is free of errors. It says which requirements, code and
tests belong together, that people affirmed this, and that these tests passed on this
commit. Whether 85 °C is the right limit is still a question for people.

Next: :doc:`verify-a-proof` looks at the proof from the other side of the table.
