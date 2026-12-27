Narrow an implementation export
===============================

An export of implementation needs can hold many needs, and you may want only a
few of them in the graph. This page shows how to read only the needs you
name. A need that you do not name is not read, and it is not checked.

Before you start
----------------

- The export and the Doxygen output of the implementation exist. The content
  extractor reads both (see :doc:`../explanation/architecture/content-extractor`).
- The source files that the Doxygen output names are in the repository that the
  documentation build names with ``built-from``.

Name the needs you want
-----------------------

Put the key ``need-ids`` in the ``reader-options`` of the entry. Its value is the
list of need identifiers to read. The example below also sets ``types`` and
``path-root``, because most real exports need them.

.. code-block:: yaml

   schema-version: 1
   namespace: https://example.org/queue/
   inputs:
     library: { kind: repository }
     docs-build: { kind: docs-build, built-from: [library] }
   records:
     - input: docs-build
       reader: sphinx-needs
       types: { impl: Implementation }
       reader-options:
         export: needs/api-needs.json
         doxygen: xml/api
         path-root: include/
         need-ids:
           - IMPL-QUEUE-DEFINE
           - IMPL-queue-put
           - IMPL-queue-get
           - IMPL-queue-peek

What each key does:

- ``types`` keeps the needs of the type ``impl``, and says that they are implementations.
- ``need-ids`` keeps the needs with the listed identifiers.
- ``path-root`` puts a directory in front of each path that the Doxygen output
  names (:need:`SEG-SREQ-349`).

When you give both ``types`` and ``need-ids``, a need is read only when both
admit it. Write ``types: Implementation``, and the type of a need does not matter.
Then every need is read that ``need-ids`` names, or every need without ``need-ids``.

All the keys are in :doc:`../reference/configuration`. A key that is not on that
page is refused (:need:`SEG-SREQ-376`).

What happens to a need you did not name
---------------------------------------

The extractor does not read it, and it does not check it. A need that has no
title, or a bad link, is not refused when it is not in the list
(:need:`SEG-SREQ-374`). A need that is in the list keeps every check.

An identifier that names no need
--------------------------------

Every identifier in the list must name a need of the export that the
configured types admit. If one does not, the extractor refuses the
configuration. The error names every such identifier, one on each line
(:need:`SEG-SREQ-360`). A typing error in an identifier then stops the run, and
the graph is never built without the need you wanted.

A mistyped key
--------------

The loader refuses a key that it does not know (:need:`SEG-SREQ-376`). If you
write ``need_ids`` and not ``need-ids``, the command exits with status 2. The
message names the key and where it stands, and it lists the keys of that
place. The case does not change.
