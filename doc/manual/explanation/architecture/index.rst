Architecture
============

The overview is the page to read first: an arc42-shaped account of what the
tool is for, what stands around it, how it is decomposed, what holds across
every component, and what iteration 0 leaves as known limits. The page on
what drift detection covers follows it.

The component pages are grouped by the layers of the architecture, the same
groups as in the requirement specification. Integrity is the layer a shape
check (SHACL) can cover later. In the verdict layer, a Datalog engine evaluates
the rules of satisfaction, and it can take over the rest later. Proof packages the evidence and recomputes it. The command line
is the interface. Some layers have no page yet. The backlog page, at the end,
says what is in scope to build.

The engine's decomposition into components is recorded in the decision
records: ADR-0004 maps the component vocabulary onto packages under
``src/affirmatrix``, and the per-module docstrings name the component each
module realizes.

.. toctree::
   :maxdepth: 1

   overview
   guarantee-boundary

.. toctree::
   :maxdepth: 1
   :caption: 1. Locators and extractors

   requirements-reader
   content-extractor
   outcome-extractor

.. toctree::
   :maxdepth: 1
   :caption: 3. Integrity

   case-store
   affirmation-store-write-face
   affirmation-store-read-face
   graph-builder
   affirmation-recorder

.. toctree::
   :maxdepth: 1
   :caption: 4. Verdict

   drift-derivation
   rules-engine
   package-gate

.. toctree::
   :maxdepth: 1
   :caption: 5. Proof

   proof-scope
   proof-package
   proof-verifier

.. toctree::
   :maxdepth: 1
   :caption: Interface

   command-line-interface

.. toctree::
   :maxdepth: 1

   iteration-0-backlog
