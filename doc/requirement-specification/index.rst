Requirement Specification
=========================

The affirmatrix requirement specification — the first half of the repo's own
safety evidence graph (the dogfood case). IDs follow the SEG conventions:
``SEG-US-nnn`` (user story), ``SEG-UN-nnn`` (user need), ``SEG-SYS-nnn``
(system), ``SEG-SREQ-nnn`` (software).

The user stories and the user needs come first, each on one page. The
system requirements follow, on one page. The software
requirements are grouped by the component that owns them, so each page reads
as the contract for one part of the engine. A requirement's page is decided
by its subject, not by its parent, so refinement links cross pages freely.

The groups follow the layers of the architecture. A group is only a reading
aid. It adds no refinement level and changes no requirement.

* **Locators and extractors** find the records and read their content.
* **Commitment** folds content hashes into the integrity values.
* **Integrity** builds the graph and stores the affirmations. A shape check
  (SHACL) can cover this layer later.
* **Verdict** judges satisfaction, suspect edges and the gate. The rules
  are Datalog programs: one for the states of the edges, and one for
  satisfaction and the gate. A project can replace the second one.
* **Proof** packages the evidence for a scope and recomputes it.
* **Configuration and model** holds what the user declares: the
  configuration and the taxonomy. When a language describes the model, the
  taxonomy loads partly as user configuration.
* **Interface** holds how the user operates the tool. The command-line
  interface has one page for each noun, and one page for the rules that every
  verb obeys alike.

The retired identifiers are at the end.

.. toctree::
   :maxdepth: 1

   user-stories
   user-needs
   system-requirements

.. toctree::
   :maxdepth: 1
   :caption: 1. Locators and extractors

   record-source
   requirements-reader
   content-extractor
   outcome-extractor

.. toctree::
   :maxdepth: 1
   :caption: 2. Commitment

   commitment-layer

.. toctree::
   :maxdepth: 1
   :caption: 3. Integrity

   graph-builder
   affirmation-recorder
   affirmation-store

.. toctree::
   :maxdepth: 1
   :caption: 4. Verdict

   satisfaction-evaluator
   suspect-detector
   gate-evaluator

.. toctree::
   :maxdepth: 1
   :caption: 5. Proof

   proof-generator
   proof-verifier

.. toctree::
   :maxdepth: 1
   :caption: Configuration and model

   configuration-loader
   taxonomy-provider

.. toctree::
   :maxdepth: 1
   :caption: Interface

   command-line-interface/index

.. toctree::
   :maxdepth: 1

   retired-identifiers
