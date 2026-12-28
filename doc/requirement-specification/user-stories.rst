User Stories
============

A user story says what a person wants to achieve with affirmatrix, and
why. Each story names a persona. The manual describes each persona, in
the explanation page "Who uses affirmatrix". The user needs that refine the
stories are on the next page (:doc:`user-needs`).

Safety manager
--------------

.. us:: Start a safety case from the existing repositories
   :id: SEG-US-001

   As a safety manager, I want to start a safety case from the existing
   repositories, so that the project evidence has one place.

.. us:: Bring the current requirements, code and tests into the case
   :id: SEG-US-002

   As a safety manager, I want to bring the current requirements, code and
   tests into the case, so that the case shows the current trace.

.. us:: Know that the case is consistent
   :id: SEG-US-003

   As a safety manager, I want to know that the case is consistent, so that
   I can trust what it reports.

.. us:: See the state of every trace link
   :id: SEG-US-004

   As a safety manager, I want to see the state of every trace link, so that
   I know how much still needs review.

.. us:: Find out whether one item still matches its record
   :id: SEG-US-005

   As a safety manager, I want to find out whether one item still matches
   its record, so that I know if it needs review.

.. us:: Know whether each requirement is met
   :id: SEG-US-006

   As a safety manager, I want to know whether each requirement is met, so
   that I see where the requirement tree is not discharged.

.. us:: Know what blocks a proof of a scope
   :id: SEG-US-007

   As a safety manager, I want to know what blocks a proof of a scope, so
   that I can plan the remaining work.

.. us:: Produce a proof that others verify without trust in me
   :id: SEG-US-008

   As a safety manager, I want to produce a proof that others verify without
   trust in me, so that an assessor gets evidence, not claims.

.. us:: A proof to say what it does not cover
   :id: SEG-US-009

   As a safety manager, I want a proof to say what it does not cover, so
   that nobody reads more into it than it holds.

.. us:: Each case change to be a commit by a person
   :id: SEG-US-010

   As a safety manager, I want each case change to be a commit by a person,
   so that the history shows who changed what.

.. us:: Remove records that no longer belong to the project
   :id: SEG-US-011

   As a safety manager, I want to remove records that no longer belong to
   the project, so that the case holds only what exists.

.. us:: Choose which exported items enter the case
   :id: SEG-US-012

   As a safety manager, I want to choose which exported items enter the
   case, so that it holds only the items in scope.

.. us:: Know who made each affirmation and when
   :id: SEG-US-013

   As a safety manager, I want to know who made each affirmation and when,
   so that I can show that the right people judged.

.. us:: Upgrade an existing case to a new version of affirmatrix
   :id: SEG-US-041

   As a safety manager, I want to upgrade an existing case to a new version
   of affirmatrix, so that its evidence survives tool upgrades.

.. us:: The case to hold no copy of the sources
   :id: SEG-US-042

   As a safety manager, I want the case to hold no copy of the sources, so
   that it never holds a stale copy.

.. us:: Judge a case with the rules of my project
   :id: SEG-US-043

   As a safety manager, I want to judge a case with the rules of my project,
   so that the verdict follows what my project accepts as evidence.

Requirements engineer
---------------------

.. us:: The case to read my requirements from my documentation
   :id: SEG-US-014

   As a requirements engineer, I want the case to read my requirements from
   my documentation, so that I keep one source of requirements.

.. us:: Record that a refinement holds
   :id: SEG-US-015

   As a requirements engineer, I want to record that a refinement holds, so
   that my judgement names the exact text.

.. us:: Affirm a group of related links in one act
   :id: SEG-US-016

   As a requirements engineer, I want to affirm a group of related links in
   one act, so that I need not affirm each link alone.

.. us:: Know which refinements a requirement change made suspect
   :id: SEG-US-017

   As a requirements engineer, I want to know which refinements a
   requirement change made suspect, so that I review my earlier judgements
   again.

.. us:: See what changed in a requirement since its last affirmation
   :id: SEG-US-018

   As a requirements engineer, I want to see what changed in a requirement
   since its last affirmation, so that I review only the change.

Software engineer
-----------------

.. us:: Mark in my code documentation which requirement the code implements
   :id: SEG-US-019

   As a software engineer, I want to mark in my code documentation which
   requirement the code implements, so that the trace costs little extra
   work.

.. us:: Know which affirmed links my change makes suspect
   :id: SEG-US-020

   As a software engineer, I want to know which affirmed links my change
   makes suspect, so that I can tell the reviewers before it merges.

.. us:: Know why the case cannot read a part of my code
   :id: SEG-US-021

   As a software engineer, I want to know why the case cannot read a part of
   my code, so that I can correct it.

Software maintainer
-------------------

.. us:: Record that code in my area implements its requirement
   :id: SEG-US-022

   As a software maintainer, I want to record that code in my area
   implements its requirement, so that my judgement names the exact code.

.. us:: My affirmation to name the revision that I reviewed
   :id: SEG-US-023

   As a software maintainer, I want my affirmation to name the revision that
   I reviewed, so that anyone can find that code again.

.. us:: See what changed in the code since my last affirmation
   :id: SEG-US-024

   As a software maintainer, I want to see what changed in the code since my
   last affirmation, so that I review only the change.

.. us:: Affirm a group of related links in one act
   :id: SEG-US-037

   As a software maintainer, I want to affirm a group of related links in
   one act, so that I need not affirm each link alone.

.. us:: Know which Implements links a code change made suspect
   :id: SEG-US-038

   As a software maintainer, I want to know which Implements links a code
   change made suspect, so that I review my earlier judgements again.

Test engineer
-------------

.. us:: Record that a test specification verifies its requirement
   :id: SEG-US-025

   As a test engineer, I want to record that a test specification verifies
   its requirement, so that my judgement names the exact specification.

.. us:: Test results matched with their test specifications automatically
   :id: SEG-US-026

   As a test engineer, I want test results matched with their test
   specifications automatically, so that I keep no mapping by hand.

.. us:: A result to count only for the revision that it ran against
   :id: SEG-US-027

   As a test engineer, I want a result to count only for the revision that
   it ran against, so that an old result never passes.

.. us:: See which requirements have no test or no passing result
   :id: SEG-US-028

   As a test engineer, I want to see which requirements have no test or no
   passing result, so that I know where tests are missing.

.. us:: Affirm a group of related links in one act
   :id: SEG-US-039

   As a test engineer, I want to affirm a group of related links in one act,
   so that I need not affirm each link alone.

.. us:: Know which Verifies links a change made suspect
   :id: SEG-US-040

   As a test engineer, I want to know which Verifies links a change made
   suspect, so that I review my earlier judgements again.

CI pipeline administrator
-------------------------

.. us:: Know whether each check passed, failed or was not judged
   :id: SEG-US-029

   As a CI pipeline administrator, I want to know whether each check passed,
   failed or was not judged, so that only failures stop a merge.

.. us:: The results in a form that a program reads
   :id: SEG-US-030

   As a CI pipeline administrator, I want the results in a form that a
   program reads, so that the pipeline can report the details.

.. us:: Give input locations per build machine, outside the project files
   :id: SEG-US-031

   As a CI pipeline administrator, I want to give input locations per build
   machine, outside the project files, so that the pipeline runs anywhere.

.. us:: Pipeline runs to commit nothing
   :id: SEG-US-032

   As a CI pipeline administrator, I want pipeline runs to commit nothing,
   so that a run cannot change the sources or the case.

Assessor
--------

.. us:: Verify a proof package with only the package and the tool
   :id: SEG-US-033

   As an assessor, I want to verify a proof package with only the package
   and the tool, so that I need not trust the sender.

.. us:: Verify the test evidence of a package against the recorded runs
   :id: SEG-US-034

   As an assessor, I want to verify the test evidence of a package against
   the recorded runs, so that every claimed result really ran.

.. us:: Verify that a person affirmed each design link in a package
   :id: SEG-US-035

   As an assessor, I want to verify that a person affirmed each design link
   in a package, so that no link rests on the tool.

.. us:: Read what a package does not establish
   :id: SEG-US-036

   As an assessor, I want to read what a package does not establish, so that
   I judge its gaps as well as its passes.

.. us:: Know that a package is the one that the safety manager sent
   :id: SEG-US-044

   As an assessor, I want to know that a package is the one that the safety
   manager sent, so that I do not judge a package that someone changed.
