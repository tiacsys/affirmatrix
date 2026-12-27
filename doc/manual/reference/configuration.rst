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
       name, and which records come from which input
     - Yes. A change of it is a commit in the case
   * - ``affirmatrix.local.yaml``
     - Where each input lies on this machine
     - No. The case ignores it through its ``.gitignore``

No value of these files enters a hash. The configuration changes what
affirmatrix reads, never what it proves.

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
     docs-build: { kind: docs-build, built-from: water-heater }
     checks: { kind: verification-run, tested: water-heater }

   locators:
     requirements:
       - { input: docs-build, export: needs.json, types: [need, requirement], source-folder: doc }
     implementations:
       - { input: docs-build, export: needs.json, types: [impl], doxygen: xml }
     test-specifications:
       - { input: docs-build, export: needs.json, types: [test_case], doxygen: xml }
     test-outcomes:
       - { input: checks }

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
   * - ``locators``
     - No
     - Which records come from which input. See `The locators`_. Without a
       locator, a command that reads records needs ``--current``.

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
     - A folder that a documentation build wrote. ``built-from`` names the
       repository of its sources
   * - ``verification-run``
     - ``tested``, required
     - A run bundle. ``tested`` names the repository whose code the run tested

``built-from`` and ``tested`` name an input of the kind ``repository``
(:need:`SEG-SREQ-405`). The name of the repository goes into the records of the
case, so a new name for it is a change of the case.

The locators
~~~~~~~~~~~~

``locators`` has one list for each kind of record. Each entry of a list names one
input. A path lies inside the input that the table names, so it is relative and
does not lead out of it (:need:`SEG-SREQ-410`).

``requirements``, from an input of the kind ``docs-build``:

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``input``
     - Yes
     - The name of the documentation build
   * - ``export``
     - Yes
     - The path of the sphinx-needs export (``needs.json``) in the build
   * - ``types``
     - Yes
     - The need types that are requirements
   * - ``source-folder``
     - One of the two
     - The source folder of the documentation, as a path in the repository
   * - ``source-map``
     - One of the two
     - A map from the name of a document to its source file, as a path in the
       repository. Use it when the documents do not lie in one folder
   * - ``parent-field``
     - No
     - The field of a need that holds the links to its parents. Without it,
       ``refines``

``implementations`` and ``test-specifications``, from an input of the kind
``docs-build``:

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``input``
     - Yes
     - The name of the documentation build
   * - ``export``
     - Yes
     - The path of the sphinx-needs export in the build
   * - ``doxygen``
     - Yes
     - The path of the folder with the Doxygen XML in the build
   * - ``types``
     - No
     - The need types to read. Without it, all types
   * - ``doxygen-prefix``
     - No
     - Text that affirmatrix removes from the start of each path that the
       Doxygen XML names
   * - ``path-root``
     - No
     - A folder of the repository that affirmatrix puts in front of each path,
       after it removed the prefix
   * - ``need-ids``
     - No
     - The identifiers of the needs to read. Only for ``implementations``. See
       :doc:`../howto/narrow-an-implementation-export`

``test-outcomes``, from an input of the kind ``verification-run``, has the key
``input`` only.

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

:cmd:`proof verify` reads only the runs that you give with ``--input``, and never those
of the local file.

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
   input (:need:`SEG-SREQ-423`).
