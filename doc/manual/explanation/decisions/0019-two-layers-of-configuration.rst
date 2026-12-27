0019. The case says what it reads, and each machine says where it lies
======================================================================

Status
------

Accepted, 2026-12-27. Extends ADR-0010 by one read, after the ones of ADR-0015,
ADR-0017 and ADR-0018. Changes ADR-0013: the configuration declares a test run
again, by name and without a path or a digest.

Context
-------

One file, ``affirmatrix.yaml``, holds two kinds of facts. Some are decisions about
the project: which types of needs are requirements, which repository the tests ran
against, which roles exist. Others are true on one machine only: where a checkout
or a build folder lies.

The file stands outside the case. So a change of a decision leaves no trace in the
history of the case. Two files for one case are possible, and a sync with the wrong
one replaces the records of the case. On another machine, a person has to edit a
file that belongs to the project.

A documentation build says nothing about the commit it was made from. The case can
then record the hash of an old text beside the current revision, and nothing
notices it.

Decision
--------

**Two layers.** The *project layer* is the file ``affirmatrix.yaml`` in the root of
the case. It is committed there, so each change has a person and a date. The *local
layer* gives the location of each input on one machine, and nothing else. It is
never committed.

**A command finds the case first**, in ``./case`` or where ``--case`` points. Then
it reads the project layer from the case. The key ``case`` goes away.

**The project layer declares inputs by name.** Each input has a kind:

- ``repository``: a git repository with requirements, code or tests;
- ``docs-build``: a folder with the need exports and the Doxygen XML, and the
  repositories it was ``built-from``. A build in one repository can describe the code
  of another one, and the entry then says with ``text-in`` and ``code-in`` which is
  which;
- ``verification-run``: a folder with test results, and the repository that was
  ``tested``.

The key ``tested`` replaces ``implementation``, so two runs can test two
repositories. All names stand in one list, so a name has one meaning.

**Entries of** ``records`` **say where records come from.** An entry names one input, the
reader for it, and for each need type the kind of record that it becomes. The kinds are
written as in the case. ``records`` and ``inputs`` replace ``producer`` and
``repositories``.

.. code-block:: yaml

   schema-version: 1
   namespace: https://example.org/water-heater/
   roles: [requirements engineer, software maintainer, test engineer]
   inputs:
     water-heater: { kind: repository }
     docs-build:   { kind: docs-build, built-from: [water-heater] }
     checks:       { kind: verification-run, tested: water-heater }
   records:
     - input: docs-build
       reader: sphinx-needs
       types:
         userneed: Requirement
         requirement: Requirement
         impl: Implementation
         test_case: TestSpecification
       reader-options:
         export: needs.json
         source-folder: doc
         doxygen: xml
     - input: checks
       reader: twister

**What the reader owns stands apart.** ``input``, ``reader``, ``types``, ``text-in`` and
``code-in`` mean the same for every reader. The keys below ``reader-options`` belong to
the reader. There are two built-in readers, ``sphinx-needs`` and ``twister``. A reader
from outside is a later decision, and it needs no other shape of this file.

**The local layer binds names to paths.** It is the file ``affirmatrix.local.yaml``
beside the project layer, which the case ignores through its ``.gitignore``. A
relative path starts at the folder of this file. The option ``--input NAME=PATH``
does the same for one command and wins over the file. It replaces ``--bundle``. A
command writes the file with one open entry for each declared input.

.. code-block:: yaml
   :caption: case/affirmatrix.local.yaml

   water-heater: ../water-heater
   docs-build: ../build/docs
   checks:

**A missing location is an error only when a command needs that input.** A name that
the project layer does not declare is always an error.

**The project layer states the version of its schema.** The key ``schema-version`` is
required, and it covers both layers. The number goes up when an older loader could not
read a file any more, or would read it as something else. A loader reads its own version
and refuses every other one. So a later release knows which schema it has to migrate
from, and does not have to guess it from the keys.

**The namespace is required.** The identifiers of nodes, links and affirmations in
the case start with it. The schemas and the vocabulary keep the address of
affirmatrix. The namespace enters no hash, as ADR-0007 says.

**A documentation build names its commit**, in the same two files as a test run:
``<built-from>.sha`` and ``<built-from>.dirty``, for each repository. A build without them is refused.

- If the commit is not the current one of the repository, the command refuses the
  build and names both. An option on that one command accepts it. The case then
  records the commit of the build, and the source files are read at that commit. No
  key of the configuration does this, and :cmd:`proof generate` has no such option.
- If the build was made with uncommitted changes, :cmd:`case sync` warns, and the
  case marks its records. :cmd:`proof generate` refuses a case with this mark. The
  next sync from a clean build removes it.
- A proof records the digest of each documentation build, as it does for a test run.

**One new read.** To read a source file at the commit of a build, the command-line
adapter asks git for that version. The rules of ADR-0010 apply: the adapter reads and
never writes, the library runs no git, and a read that fails gives one error.

**One interface for all kinds.** Each kind of input stands behind the same interface
in the package ``sources``. The three kinds are part of affirmatrix. Kinds from
outside are a later decision. The kind ``safety-bom``, for the case of a supplier, is
reserved and refused until then.

Consequences
------------

- One case has one configuration. A sync can no longer apply the configuration of
  another case.
- A change of the configuration is a commit in the case. A person who only reads the
  history of the case sees when the project began to read something else.
- A case is not usable right after a clone: the locations are missing. The error
  names them and the command that writes the local file.
- A test run needs a name in the project layer before a command can use it.
- The build of the documentation has to write two small files. The manual shows how.
- The adapter has seven reads. An eighth is a new decision.
- No configured value enters a hash, as before.
- The configuration and the case of earlier versions do not work any more. The
  upgrade of a case is a separate change.
- The stand-in records (``producer: root``) have no place in the configuration. They
  stay a helper of this repository's own tests.

Alternatives considered
-----------------------

- **One list for each kind of record.** The first version of this decision had the lists
  ``requirements``, ``implementations`` and ``test-specifications``. One export was then
  named three times, and its options stood beside the common keys.
- **Work out which changed files matter for an old build.** Includes, generated pages
  and settings of Doxygen all take part in a build. The list would never be complete,
  and a wrong list says "still fine".
- **Only warn about an old build.** The warning is soon forgotten, and the wrong
  record stays.
- **Local paths in the project layer, replaced by environment variables.** The file
  then still names folders of one machine, and a missing variable is found late.
- **The local file in the project folder.** It is easier to see there, but a command
  finds it only from that folder, and two cases can mix up their files.
- **A digest of each input in the project layer.** It is out of date after each build
  (ADR-0013).
