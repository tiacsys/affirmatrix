Read requirements from several documents
========================================

A project can keep its needs in one document and its requirements in another. With
sphinx-needs, each document writes its own ``needs.json``. This page shows how to
read all of them into one case, so that the links between the documents work.

Before you start
----------------

- Each document writes a ``needs.json`` with ``needs_reproducible_json = True``.
- A document that links to a need of another document imports it with
  ``needs_external_needs``. Do not set ``id_prefix`` there. A prefix changes the link
  target, and then the target is no longer the identifier of the need.

Name each document
------------------

Put one entry for each document in ``records``. In this example, one documentation
build holds both documents:

.. code-block:: yaml

   schema-version: 1
   namespace: https://example.org/water-heater/
   inputs:
     water-heater: { kind: repository }
     docs-build: { kind: docs-build, built-from: [water-heater] }
   records:
     - input: docs-build
       reader: sphinx-needs
       types: { userneed: Requirement }
       reader-options:
         export: needs/needs.json
         source-folder: doc/needs
     - input: docs-build
       reader: sphinx-needs
       types: { requirement: Requirement }
       reader-options:
         export: requirements/needs.json
         source-folder: doc/requirements

A link from a requirement to a need of the other document is now a normal link
(:need:`SEG-SREQ-444`). You can affirm it like every other link.

Each entry has its own ``types`` and ``reader-options``. So the documents
can use different names for the same thing.

If the documents come from different repositories, declare one repository and one
documentation build for each. Name the right build in ``input``. The case then
records the revision of each repository.

If a link is broken
-------------------

:cmd:`graph status` calls a link broken when nothing supplies its target. Look for
these causes:

- The document of the target has no entry in ``records``.
- The type of the target does not become a ``Requirement`` in ``types`` of that entry.
- The link has a prefix from ``id_prefix``.

A need in more than one export
------------------------------

An export can also hold the needs of other documents:

- **External needs.** sphinx-needs leaves them out, unless the project changes
  ``needs_builder_filter``. If they are in the export, affirmatrix passes over them
  (:need:`SEG-SREQ-442`). Only the document that declares a need supplies it, so
  that document needs an entry too.
- **Copies.** The directive ``needimport`` writes a copy of a need into the document.
  Then two exports hold the same identifier. affirmatrix refuses that, and names the
  identifier and both exports (:need:`SEG-SREQ-443`). Use ``needs_external_needs``, or
  leave the type of the copies out of ``types``.
