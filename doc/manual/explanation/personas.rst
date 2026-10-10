Who uses affirmatrix
====================

A persona describes one role of a person who works with affirmatrix: the
responsibilities, the goals, and what the person sees, selects and inputs in
the tool. The user stories and the user needs of the requirement
specification name these personas
(:external+srs:doc:`user-stories`, :external+srs:doc:`user-needs`).

One person can hold more than one persona. In a small project, one person
holds all of them. The tutorials show this: the reader acts as the
maintainer of this repository, and then as an assessor.

A pipeline that runs affirmatrix is not a persona. A persona is a human,
and a human can only see output, select an action, or input data. What a
pipeline does is a property of the system.

.. contents:: The personas
   :local:
   :depth: 1

.. _persona-safety-manager:

Safety manager
--------------

The person who owns the safety case of an item and keeps it in step with
the repositories.

Responsibilities:

* creates the case and declares what it is built from: the repositories
  and the other inputs,
* keeps the case in step with the repositories: brings in new and changed
  records and makes sure that the case is consistent,
* commits each change of the case,
* decides the scope of a proof and when a proof is generated,
* publishes the proof package,
* in an organization that supplies or integrates, publishes or imports the
  exchange documents (see :ref:`persona-organizations`).

Goals: a case that is complete and current, a proof that an assessor
accepts, and no surprise late in a release.

In affirmatrix, the safety manager:

* sees the state of each link, what blocks a proof of a scope, and who
  affirmed a link and when,
* selects a scope for a proof, and the records to remove from the case,
* inputs the location of the case, its repositories and the run evidence
  that a proof uses.

.. _persona-requirements-engineer:

Requirements engineer
---------------------

The person who writes the requirements and their refinements.

Responsibilities:

* writes the requirements and links each one to its parent,
* affirms the Refines links,
* reviews the Refines links again when a requirement changes and the links
  become suspect.

Goals: each requirement refines the right parent, and each change of a
requirement is reviewed.

In affirmatrix, the requirements engineer:

* sees the refinements below a requirement and their state, and what
  changed in a requirement since its last affirmation,
* selects a refinement, or a group of refinements, to affirm,
* inputs the reason and the role of an affirmation.

.. _persona-software-engineer:

Software engineer
-----------------

The person who writes the implementation.

Responsibilities:

* writes the code and marks each part with the requirement that it
  implements,
* finds out, before a change merges, which affirmed links the change makes
  suspect.

Goals: a change that does not break the evidence by surprise, and little
extra work for the safety process.

The software engineer writes code and marks, but does not affirm. The
software maintainer affirms the Implements links. This persona also covers a
contributor to an open-source project who has no safety role.

In affirmatrix, the software engineer:

* sees the affirmed links that a change makes suspect, and why a part of the
  code cannot be read into the case.

.. _persona-software-maintainer:

Software maintainer
-------------------

The subject-matter expert on an area of the code.

Responsibilities:

* reviews the code that a software engineer adds to that area,
* affirms the Implements links of that area,
* reviews the Implements links again when the code changes and the links
  become suspect.

Goals: each affirmed Implements link is true, and a person who knows the
code reviews each change in the area.

In affirmatrix, the software maintainer:

* sees the Implements links and their state, and what changed in the code
  since the last affirmation,
* selects an Implements link, or a group of links, to affirm,
* inputs the reason and the role of an affirmation, and the revision of the
  code when the tool cannot find it.

.. _persona-test-engineer:

Test engineer
-------------

The person who writes the test specifications and owns the tests.

Responsibilities:

* writes the test specifications and links each one to the requirement that
  it verifies,
* affirms the Verifies links,
* owns the tests and the run evidence,
* reviews the Verifies links again when they become suspect.

Goals: each requirement has a test, and each test result belongs to the
revision under review.

In a project with a pipeline, the pipeline runs the tests. The test engineer
owns the tests and the evidence. The CI pipeline administrator owns the
pipeline that produces the evidence.

In affirmatrix, the test engineer:

* sees the requirements with no test, the result of each test specification
  in a run, and the results that are stale because they ran against another
  revision,
* selects the run evidence that a verdict uses, and a Verifies link to
  affirm,
* inputs the reason and the role of an affirmation.

.. _persona-ci-pipeline-administrator:

CI pipeline administrator
-------------------------

The person who integrates affirmatrix into the CI builds.

Responsibilities:

* makes the pipeline run the affirmatrix checks on each change,
* gives the pipeline the inputs that the case needs: the checkouts, the
  build outputs and the run evidence,
* decides which result stops a merge,
* keeps the run evidence that a later proof needs.

Goals: a pipeline that reports drift and blocked scopes on each change with
no person in the loop, and a failure that says what went wrong.

In affirmatrix, the CI pipeline administrator:

* sees whether a command passed, failed or did not judge, and the full
  report in a form that a program reads,
* inputs the location of each input on the build machine.

.. _persona-assessor:

Assessor
--------

The person at a certification body who judges whether safety was achieved.

Responsibilities:

* receives a proof package from another organization,
* verifies the claims of the package by recomputation, without trust in the
  sender,
* reads what the package does not establish.

Goals: a judgement that rests on recomputation, not on the word of the
organization under assessment.

In affirmatrix, the assessor:

* sees the result of each verification check, and the gaps that a package
  lists,
* selects the package to verify,
* inputs the run evidence that the package names.

.. _persona-organizations:

The organizations
-----------------

A person works for an organization. Three kinds of organization take part
in a supply chain of safety cases:

* A **manufacturer** makes the end product. It integrates the items of its
  suppliers, and it supplies nobody.
* An **item provider** supplies an item to others. It can also integrate
  items from its own suppliers.
* An **assessor** only verifies. It supplies and integrates nothing.

An organization **supplies** when it publishes an exchange document (a
Safety BOM) for its case. It **integrates** when it imports such a document
from a supplier. The safety manager does both acts.

Each organization **verifies** what it publishes or imports. The assessor is
the organization that does nothing else. The assessor persona works for it.
