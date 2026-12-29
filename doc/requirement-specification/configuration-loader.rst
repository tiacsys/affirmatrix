Configuration Loader
=====================

The configuration loader is the one seam between where content lives and
everything that reads it. The configuration belongs to a case and has two
layers, and each layer is one file in the case root. The **project layer**,
``affirmatrix.yaml``, holds the decisions of the project: the namespace, the
roles, the inputs by name and kind, and the locators. A locator says which
input a kind of record comes from, and where in that input. The **local
layer**, ``affirmatrix.local.yaml``, holds the location of each input on one
machine, and nothing else. The case does not record it.

Nothing that the loader carries reaches a content hash, a node hash, an edge
hash or a design root. It changes what the tool reads. The rules that judge the
case are the one exception: they change the verdict. The loader opens no input.

.. sreq:: Configuration supplies the decisions of the project and the input locations
   :id: SEG-SREQ-117
   :refines: SEG-SYS-010, SEG-UN-002

   The configuration loader shall supply the command-line interface with the
   decisions of the project about its case and with the location of each
   input, so that they need not be given on every invocation.

.. sreq:: Configuration is read from the case
   :id: SEG-SREQ-118
   :refines: SEG-SREQ-117

   The configuration loader shall read the configuration of a case from
   the file affirmatrix.yaml in the case root and, where it exists, from
   the file affirmatrix.local.yaml in the case root.

.. sreq:: The case root defaults to ./case
   :id: SEG-SREQ-120
   :refines: SEG-SYS-010, SEG-UN-001

   While the case root is not given, the configuration loader shall
   default it to ./case.

.. sreq:: A case without a project layer is refused
   :id: SEG-SREQ-400
   :refines: SEG-SREQ-117, SEG-UN-010

   If the case root holds no project layer, then the configuration
   loader shall refuse the case, naming the case root and the command
   that creates the project layer.

.. sreq:: A name that is no located repository resolves to no repository
   :id: SEG-SREQ-121
   :refines: SEG-SREQ-117

   Where a content anchor names a repository that the project layer does
   not declare or that has no location, the configuration loader shall
   resolve that anchor to no repository.

.. sreq:: An optional role vocabulary narrows accepted roles
   :id: SEG-SREQ-124
   :refines: SEG-SREQ-117, SEG-UN-049

   Where a role vocabulary is configured, the configuration loader shall
   carry it as the set of roles the command-line interface accepts for an
   affirmation.

.. sreq:: A caller's location overrides the local layer's
   :id: SEG-SREQ-125
   :refines: SEG-SREQ-117, SEG-UN-088

   The configuration loader shall prefer a location given by its caller
   over the location of the same input in the local layer.

.. sreq:: No configured value enters a hash
   :id: SEG-SREQ-126
   :refines: SEG-SYS-001

   The configuration loader shall supply no value it carries to the
   computation of a content hash, a node hash, an edge hash, or a design
   root.

.. sreq:: A relative location resolves against the case root
   :id: SEG-SREQ-135
   :refines: SEG-SREQ-117, SEG-UN-088

   Where the local layer gives a relative path, the configuration loader
   shall resolve that path against the directory that holds the local
   layer.

The version of the schema
-------------------------

The project layer states the version of the schema that it and the local layer
have. A later release can then tell from which version it has to migrate a file.

.. sreq:: The project layer states the version of its schema
   :id: SEG-SREQ-495
   :refines: SEG-SREQ-117, SEG-UN-101

   If the project layer gives no schema version, then the configuration
   loader shall refuse the configuration, naming the key and the version
   that it reads.

.. sreq:: Another version of the schema is refused
   :id: SEG-SREQ-496
   :refines: SEG-SREQ-495

   If the project layer gives another schema version than the one that the
   configuration loader reads, then the configuration loader shall refuse
   the configuration, naming both versions, whatever else the file holds.

The namespace
-------------

Each identifier in the records of a case starts with the namespace. A project
states its own, so that the identifiers of two projects never meet.

.. sreq:: The project layer states the namespace
   :id: SEG-SREQ-401
   :refines: SEG-SREQ-117

   If the project layer gives no namespace, then the configuration
   loader shall refuse the configuration, naming the key.

.. sreq:: A namespace that no identifier can start with is refused
   :id: SEG-SREQ-402
   :refines: SEG-SREQ-401

   If the namespace is not an absolute address with a scheme and a host,
   or holds a query or a fragment, then the configuration loader shall
   refuse the namespace, naming it.

The inputs
----------

An input has a name and a kind. A ``repository`` holds the sources. A
``docs-build`` is the output of a documentation build, and ``built-from`` lists the
repositories of its sources. A ``verification-run`` is the output of a test
run, and ``tested`` names the repository whose code it ran. The kind
``safety-bom`` is reserved for the case of a supplier and cannot be read yet.

.. sreq:: The declared inputs are carried
   :id: SEG-SREQ-403
   :refines: SEG-SREQ-117, SEG-UN-002, SEG-UN-089

   The configuration loader shall carry the name and the kind of each
   input that the project layer declares and, for a documentation build
   and a verification run, the name of each repository behind it.

.. sreq:: An input that is not well formed is refused
   :id: SEG-SREQ-404
   :refines: SEG-SREQ-403

   If an input has a kind that the configuration loader cannot read, or
   a name that holds a character other than a letter, a digit, a full
   stop, an underscore or a hyphen, then the configuration loader shall
   refuse the configuration, naming the input.

.. sreq:: A documentation build lists its repositories
   :id: SEG-SREQ-445
   :refines: SEG-SREQ-403

   If a documentation build gives the repositories that it was built from
   as anything other than a non-empty list that names each repository one
   time, then the configuration loader shall refuse the configuration,
   naming the build.

.. sreq:: The repository behind an input is a declared repository
   :id: SEG-SREQ-405
   :refines: SEG-SREQ-403

   If a documentation build or a verification run names no repository,
   or names one that is not a declared input of the kind repository,
   then the configuration loader shall refuse the configuration, naming
   the input.

.. sreq:: The local layer gives locations only
   :id: SEG-SREQ-407
   :refines: SEG-SREQ-403, SEG-UN-088

   If the local layer, or the caller, gives a location for a name that
   the project layer does not declare, then the configuration loader
   shall refuse the configuration, naming that name and the declared
   inputs.

.. sreq:: An open entry of the local layer gives no location
   :id: SEG-SREQ-408
   :refines: SEG-SREQ-407, SEG-UN-088

   While an entry of the local layer is null, the configuration loader
   shall treat the location of that input as not given.

.. sreq:: An input without a location is not an error of the configuration
   :id: SEG-SREQ-409
   :refines: SEG-SREQ-403, SEG-UN-089

   Where a declared input has no location, the configuration loader
   shall supply the configuration and carry that the input has no
   location.

The locators
------------

An entry of the list ``records`` says that one reader reads one input. There are two
built-in readers. ``sphinx-needs`` reads a documentation build, and ``twister`` reads
a verification run. An entry for ``sphinx-needs`` maps each need type to the kind of
record that it becomes: Requirement, Implementation or TestSpecification.

A *locator* is one entry seen from one kind of record. So an entry that gives
requirements and implementations is a locator of requirements and a locator of
implementations. An entry for ``twister`` is a locator of test outcomes.

The keys ``input``, ``reader``, ``types``, ``text-in`` and ``code-in`` mean the same for
every reader. The keys below ``reader-options`` belong to the reader. A path of a
locator lies inside an input. ``export`` and ``doxygen`` lie inside the documentation
build. ``source-folder`` and the values of ``source-map`` lie inside the repository that
holds the text. The Doxygen path prefix and the path root are text.

.. sreq:: The configuration loader carries where each kind of record comes from
   :id: SEG-SREQ-191
   :refines: SEG-SREQ-117, SEG-UN-003

   The configuration loader shall carry, for each kind of record, the
   inputs that records of that kind are read from, in the order of the
   project layer.

.. sreq:: A locator names a declared input of the right kind
   :id: SEG-SREQ-406
   :refines: SEG-SREQ-191

   If a locator names an input that the project layer does not declare,
   or one whose kind cannot supply the records of that locator, then the
   configuration loader shall refuse the configuration, naming the
   locator and the input.

.. sreq:: An entry names a built-in reader
   :id: SEG-SREQ-446
   :refines: SEG-SREQ-191

   If an entry of the records names no reader, or a reader that is not
   built in, then the configuration loader shall refuse the
   configuration, naming the entry and the readers that it knows.

.. sreq:: An option without a use is refused
   :id: SEG-SREQ-447
   :refines: SEG-SREQ-191, SEG-UN-003

   If an entry gives an option of its reader that no kind of record of
   this entry uses, then the configuration loader shall refuse the
   configuration, naming the entry and the option.

.. sreq:: An entry names the repository of its text and of its code
   :id: SEG-SREQ-448
   :refines: SEG-SREQ-191, SEG-UN-002

   Where a documentation build was built from more than one repository,
   the configuration loader shall refuse an entry that does not name,
   from these repositories, the one that holds the text of its
   requirements and the one that holds the code of its implementations
   and test specifications.

.. sreq:: A path of a locator stays inside its input
   :id: SEG-SREQ-410
   :refines: SEG-SREQ-191, SEG-UN-003

   If a path of a locator is absolute or leads out of its input, then
   the configuration loader shall refuse the configuration, naming the
   locator and the path.

.. sreq:: The requirement export's location is carried
   :id: SEG-SREQ-193
   :refines: SEG-SREQ-191

   The configuration loader shall carry the path of the requirement export
   inside the documentation build that the requirements reader reads.

.. sreq:: The Requirement types are carried
   :id: SEG-SREQ-194
   :refines: SEG-SREQ-191, SEG-UN-034

   The configuration loader shall carry the need types the requirements
   reader treats as Requirements.

.. sreq:: The test-specification inputs are carried
   :id: SEG-SREQ-195
   :refines: SEG-SREQ-191

   The configuration loader shall carry the paths of the test-case export
   and of the Doxygen output inside the documentation build that the content
   extractor reads for test specifications.

.. sreq:: The implementation inputs are carried
   :id: SEG-SREQ-196
   :refines: SEG-SREQ-191

   The configuration loader shall carry the paths of the implementation
   export and of the Doxygen output inside the documentation build that the
   content extractor reads for implementations.

.. sreq:: The requirement source directory is carried
   :id: SEG-SREQ-198
   :refines: SEG-SREQ-191

   Where the configuration names a source directory for the requirements
   reader, the configuration loader shall carry its path, against
   which a need's docname and doctype resolve to the source file.

.. sreq:: The parent-link field is carried
   :id: SEG-SREQ-284
   :refines: SEG-SREQ-191

   The configuration loader shall carry the name of the need field from
   which the requirements reader takes parent links.

.. sreq:: The types of test-case and implementation needs are carried
   :id: SEG-SREQ-285
   :refines: SEG-SREQ-191, SEG-UN-034

   The configuration loader shall carry, for the test-case export and for
   the implementation export, the need types the content extractor treats
   as test cases and as implementations, or, where the entry names the
   kind of record alone, that every need of the export is of this kind.

.. sreq:: The Doxygen path prefix is carried
   :id: SEG-SREQ-287
   :refines: SEG-SREQ-191

   The configuration loader shall carry, for each Doxygen output the
   content extractor reads, the path prefix by which that output's paths
   are mapped into the repository.

.. sreq:: The source map is carried
   :id: SEG-SREQ-288
   :refines: SEG-SREQ-191

   The configuration loader shall carry the map from need docnames to the
   source files of the requirement document.

.. sreq:: A source directory and a source map exclude each other
   :id: SEG-SREQ-289
   :refines: SEG-SREQ-191

   If the configuration names both a source directory and a source map for
   the requirements reader, or neither, then the configuration loader
   shall refuse the configuration.

.. sreq:: The implementation need identifiers are carried
   :id: SEG-SREQ-357
   :refines: SEG-SREQ-191, SEG-UN-035

   Where the configuration lists need identifiers for the implementation
   export, the configuration loader shall carry that list.

.. sreq:: Need types that lead to no kind of record are refused
   :id: SEG-SREQ-341
   :refines: SEG-SREQ-191, SEG-UN-034

   If an entry gives its need types as anything other than a non-empty
   map from a need type to a kind of record that a need can become, or
   the kind Implementation or TestSpecification alone, then the
   configuration loader shall refuse the configuration, naming the entry.

.. sreq:: Implementation need identifiers that are empty or not text are refused
   :id: SEG-SREQ-362
   :refines: SEG-SREQ-191, SEG-UN-035

   If the configuration gives the need identifiers of the implementation
   export as anything other than a non-empty list of non-empty text
   values, then the configuration loader shall refuse the configuration,
   naming the block.

.. sreq:: A null list of implementation need identifiers is not given
   :id: SEG-SREQ-370
   :refines: SEG-SREQ-191, SEG-UN-035

   While the list of need identifiers given for the implementation export
   is null, the configuration loader shall treat the list as not given.

.. sreq:: The Doxygen path root is carried
   :id: SEG-SREQ-348
   :refines: SEG-SREQ-191

   The configuration loader shall carry, for each Doxygen output the
   content extractor reads, the directory inside the repository that the
   content extractor puts in front of each path of that output, after
   any path prefix is removed.

The rules that judge the case
-----------------------------

The key ``verdict-rules`` names the rules of the project, a file in the case.
Without it, the proof commands cannot judge the case (:need:`SEG-SREQ-586`), and
all other commands work. The key belongs to the project layer, because all who judge the case need the same rules. The local
layer gives locations of inputs and nothing else, so it cannot name rules
(:need:`SEG-SREQ-407`).

.. sreq:: The file of the project's rules is carried
   :id: SEG-SREQ-508
   :refines: SEG-SYS-016, SEG-SREQ-117, SEG-UN-105

   Where the project layer names a file of rules, the configuration loader
   shall carry this file as the rules of the case.

.. sreq:: Rules that are no file inside the case are refused
   :id: SEG-SREQ-509
   :refines: SEG-SREQ-508, SEG-UN-106

   If the project layer names as the rules of the case anything other than an
   existing file that lies inside the case root, also after every symbolic
   link is resolved, then the configuration loader shall refuse the
   configuration, naming the key and the path.

.. _the-names-of-the-keys:

The names of the keys
---------------------

The loader knows the keys below and refuses every other key. A mistyped key
then stops the run instead of being dropped.

* At the top of the project layer: ``schema-version``, ``namespace``, ``roles``,
  ``inputs``, ``records`` and ``verdict-rules``.
* In an input: ``kind``, and ``built-from`` for a documentation build or
  ``tested`` for a verification run.
* In an entry of ``records`` with the reader ``sphinx-needs``: ``input``, ``reader``,
  ``types``, ``text-in``, ``code-in`` and ``reader-options``.
* In the ``reader-options`` of this entry: ``export``; ``source-folder``,
  ``source-map`` and ``parent-field`` for requirements; ``doxygen``,
  ``doxygen-prefix`` and ``path-root`` for implementations and test specifications;
  and ``need-ids`` for implementations.
* In an entry with the reader ``twister``: ``input`` and ``reader``.
* In the local layer: the names of the declared inputs.

A key whose value is empty (``roles:`` with nothing after it) is the same as a
key that is not given. The loader refuses a key at the top of the file by the
name of the key, because the top of the file is no block.

.. sreq:: A key the configuration loader does not know is refused
   :id: SEG-SREQ-376
   :refines: SEG-SREQ-117, SEG-UN-003

   If the configuration holds a key that the configuration loader does not
   know, then the configuration loader shall refuse the configuration,
   naming the block that holds the key and the key.
