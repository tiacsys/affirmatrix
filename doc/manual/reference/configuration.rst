Configuration
=============

The configuration of a case has two files. Both lie in the folder of the case,
which is ``./case`` unless you give ``--case``.

.. list-table::
   :header-rows: 1
   :widths: 30 45 25

   * - File
     - What it holds
     - In the history of the case
   * - ``affirmatrix.yaml``
     - The decisions of the project: the namespace, the roles, the inputs by
       name, which records come from which input, and the rules of the project
     - Yes. A change of it is a commit in the case
   * - ``affirmatrix.local.yaml``
     - Where each input lies on this machine
     - No. The case ignores it through its ``.gitignore``

Two kinds of keys change a proof. ``inputs`` and ``records`` decide what affirmatrix
reads. ``verdict-rules`` decides how it judges: which requirement is satisfied and
what blocks. So review a change of ``affirmatrix.yaml`` like a change of a requirement.

No value of these files enters the design root of a proof. The rules that
``verdict-rules`` names enter the snapshot identifier of the proof, and the package holds a
copy of them.

An example
----------

A project has its sources in one repository. Its documentation build writes the
sphinx-needs export and the Doxygen XML into one folder, and each test run
writes a run bundle.

.. code-block:: yaml
   :caption: case/affirmatrix.yaml

   schema-version: 1
   namespace: https://example.org/water-heater/

   roles:
     - requirements engineer
     - software maintainer
     - test engineer

   inputs:
     water-heater: { kind: repository }
     docs-build: { kind: docs-build, built-from: [water-heater] }
     checks: { kind: verification-run, tested: water-heater }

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

.. code-block:: yaml
   :caption: case/affirmatrix.local.yaml

   water-heater: ../water-heater
   docs-build: ../build/docs
   checks:

The run ``checks`` has no location in this file. The commands that need it get
it from the command line: ``--input checks=build/runs/latest``.

The keys of affirmatrix.yaml
----------------------------

affirmatrix refuses a key that it does not know, and the message names the key
(:need:`SEG-SREQ-376`). A key with nothing after it is the same as a key that is
not there.

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``schema-version``
     - Yes
     - The version of the schema that this file and ``affirmatrix.local.yaml`` have.
       This release reads version 1, and refuses every other one
       (:need:`SEG-SREQ-496`). It is not the version of your project, and not the
       version of affirmatrix.
   * - ``namespace``
     - Yes
     - The address that every identifier in the case starts with
       (:need:`SEG-SREQ-401`). It has a scheme and a host, and no query and no
       fragment. Decide it one time: the records of the case hold it.
   * - ``roles``
     - No
     - The roles that :cmd:`edge affirm --role` accepts
       (:need:`SEG-SREQ-124`). Without this key, every role is accepted.
   * - ``inputs``
     - No
     - The inputs, by name. See `The inputs`_.
   * - ``records``
     - No
     - Which records come from which input. See `The records`_. Without an
       entry, a command that reads records is refused.
   * - ``verdict-rules``
     - No
     - The file with the rules of the project, for example ``rules/verdict.lp``
       (:need:`SEG-SREQ-508`). They decide what is satisfied and what blocks a proof. The
       path starts at the folder of the case, and the file lies in this folder
       (:need:`SEG-SREQ-509`). :cmd:`case init` writes the file and the key for a new case.
       Without this key, :cmd:`proof check` and :cmd:`proof generate` refuse
       (:need:`SEG-SREQ-586`). See :doc:`project-rules`.

The inputs
~~~~~~~~~~

Each entry of ``inputs`` is a name and a kind. A name holds letters, digits,
full stops, underscores and hyphens.

.. list-table::
   :header-rows: 1
   :widths: 22 28 50

   * - ``kind``
     - Second key
     - What the location of the input is
   * - ``repository``
     - none
     - The top folder of a git repository with source files
   * - ``docs-build``
     - ``built-from``, required
     - A folder that a documentation build wrote. ``built-from`` is the list of
       the repositories of its sources (:need:`SEG-SREQ-445`)
   * - ``verification-run``
     - ``tested``, required
     - A run bundle. ``tested`` names the repository whose code the run tested

``built-from`` and ``tested`` name an input of the kind ``repository``
(:need:`SEG-SREQ-405`). The name of the repository goes into the records of the
case, so a new name for it is a change of the case.

.. _the-commit-of-a-build:

The commit of a build or a run
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A documentation build and a run bundle say which commit they were made from. At the
top of the folder, there are two files for each repository. Their names start with the
name of the repository in the configuration:

- ``water-heater.sha`` holds the full commit hash.
- ``water-heater.dirty`` is empty when the checkout had no uncommitted change.

Write them in the script that makes the build. Take the commit before the build
starts:

.. code-block:: console

   $ git rev-parse HEAD > water-heater.sha
   $ git status --porcelain > water-heater.dirty

Then copy the two files into the folder of the build. Keep the folder of the build
out of ``git status``, for example with ``.gitignore``.

What affirmatrix does with them:

- A documentation build without these files is refused (:need:`SEG-SREQ-425`).
- A documentation build from another commit than the current one is refused
  (:need:`SEG-SREQ-426`). See `The option --accept-build`_.
- After a sync from a documentation build with uncommitted changes,
  :cmd:`proof generate` refuses the case until a sync from a build without them
  (:need:`SEG-SREQ-434`).

The records
~~~~~~~~~~~

``records`` is a list. Each entry says that one reader reads one input. These keys mean
the same for every reader:

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``input``
     - Yes
     - The name of the input
   * - ``reader``
     - Yes
     - ``sphinx-needs`` reads an input of the kind ``docs-build``. ``twister`` reads an
       input of the kind ``verification-run`` and gives test outcomes
       (:need:`SEG-SREQ-446`)
   * - ``types``
     - For ``sphinx-needs``
     - What the documentation calls an item, and which kind of record it becomes in
       the case: ``Requirement``, ``Implementation`` or ``TestSpecification``
   * - ``text-in``
     - See below
     - The repository that holds the text of the requirements
   * - ``code-in``
     - See below
     - The repository that holds the code of the implementations and tests
   * - ``reader-options``
     - For ``sphinx-needs``
     - The keys of the reader

In ``types``, the left side is a word of your project. The right side is a kind of
record, written as in the case. affirmatrix does not read a need whose type is not in
the map. If an export holds only implementations or only test specifications, you can
write the kind alone, for example ``types: Implementation``. Then affirmatrix reads
every need of the export.

``text-in`` and ``code-in`` are necessary only when ``built-from`` names more than one
repository (:need:`SEG-SREQ-448`). For example, the documentation of one repository
can describe the tests in another one:

.. code-block:: yaml

   schema-version: 1
   namespace: https://example.org/pump/
   inputs:
     pump-docs: { kind: repository }
     pump-code: { kind: repository }
     docs-build: { kind: docs-build, built-from: [pump-docs, pump-code] }
   records:
     - input: docs-build
       reader: sphinx-needs
       types: { requirement: Requirement, test_case: TestSpecification }
       text-in: pump-docs
       code-in: pump-code
       reader-options:
         export: needs.json
         source-folder: doc
         doxygen: xml

The options of the reader sphinx-needs
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A path lies inside the build, or inside the repository that holds the text. So it is
relative and does not lead out of it (:need:`SEG-SREQ-410`). An option that no kind of
record in ``types`` uses is refused (:need:`SEG-SREQ-447`).

.. list-table::
   :header-rows: 1
   :widths: 20 25 55

   * - Option
     - Required
     - Meaning
   * - ``export``
     - Yes
     - The path of the sphinx-needs export (``needs.json``) in the build
   * - ``source-folder``
     - For ``Requirement``, this or ``source-map``
     - The source folder of the documentation, as a path in the repository
   * - ``source-map``
     - For ``Requirement``, this or ``source-folder``
     - A map from the name of a document to its source file, as a path in the
       repository. Use it when the documents do not lie in one folder
   * - ``parent-field``
     - No, only for ``Requirement``
     - The field of a need that holds the links to its parents. Without it,
       ``refines``
   * - ``doxygen``
     - For ``Implementation`` and ``TestSpecification``
     - The path of the folder with the Doxygen XML in the build
   * - ``doxygen-prefix``
     - No
     - Text that affirmatrix removes from the start of each path that the
       Doxygen XML names
   * - ``path-root``
     - No
     - A folder of the repository that affirmatrix puts in front of each path,
       after it removed the prefix
   * - ``need-ids``
     - No, only for ``Implementation``
     - The identifiers of the needs to read. See
       :doc:`../howto/narrow-an-implementation-export`

If the code and the tests have separate exports or separate Doxygen folders, write one
entry for each. For requirements in more than one document, see
:doc:`../howto/read-requirements-from-several-documents`.

The entries of affirmatrix.local.yaml
-------------------------------------

Each entry is the name of a declared input and its location on this machine.

- A relative path starts at the folder of the file (:need:`SEG-SREQ-135`).
- An entry with nothing after the name leaves the location open
  (:need:`SEG-SREQ-408`).
- A name that ``affirmatrix.yaml`` does not declare is refused
  (:need:`SEG-SREQ-407`).

A location that is open is an error only when a command needs that input
(:need:`SEG-SREQ-418`). :cmd:`graph status` still gives a verdict without a run,
and its report names each run that it left out (:need:`SEG-SREQ-422`).
:cmd:`proof check` and :cmd:`proof generate` refuse to leave out a run
(:need:`SEG-SREQ-419`).

A second working tree of the case, for example one that ``git worktree`` made, has
a local file of its own.

The option --input
------------------

``--input NAME=PATH`` gives the location of one input for one command. It wins over
the local file (:need:`SEG-SREQ-125`). A relative path starts at the working
directory. You can give the option several times, for different inputs.

:cmd:`proof verify` checks only the runs and the documentation builds that you give
with ``--input``. For the runs, it never uses the local file.

The option --accept-build
-------------------------

``--accept-build NAME`` uses a documentation build although it is not from the
current commit. Give it when you know that the build is older and you want to
continue all the same:

- affirmatrix reads the source files as the commit of the build holds them
  (:need:`SEG-SREQ-428`).
- The records and the affirmations get the commit of the build
  (:need:`SEG-SREQ-429`).

The option is for one command, so give it to each command that reads the old build.
No key of the configuration does this. :cmd:`proof check` and :cmd:`proof generate`
do not have the option (:need:`SEG-SREQ-436`).

The commands
------------

:cmd:`affirmatrix case init --namespace ADDRESS`
   Makes a case. It writes ``affirmatrix.yaml`` with the namespace, and the
   ``.gitignore`` file. An existing configuration does not change.

:cmd:`affirmatrix config locate`
   Writes ``affirmatrix.local.yaml`` with one open entry for each declared input
   (:need:`SEG-SREQ-416`). If the file exists, the command adds the entries that
   are missing and keeps every line (:need:`SEG-SREQ-417`).

:cmd:`affirmatrix config show`
   Shows the configuration as affirmatrix reads it, with the location of each
   input (:need:`SEG-SREQ-423`). The line ``rules`` names the file of rules of the case,
   or says that the case names none (:need:`SEG-SREQ-532`).
