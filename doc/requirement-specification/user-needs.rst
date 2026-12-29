User Needs
==========

A user need names one item of information that a user needs to see, to
select, or to input. The need names no persona: the stories that it
refines give the persona (:doc:`user-stories`). A need that serves more
than one story refines each of them, and stands under the first one.

Start a safety case from the existing repositories
--------------------------------------------------

Refines :need:`SEG-US-001`.

.. un:: The location of the case
   :id: SEG-UN-001
   :refines: SEG-US-001

   A user needs to input the location of the case.

.. un:: The repositories that the case reads from
   :id: SEG-UN-002
   :refines: SEG-US-001

   A user needs to input the repositories that the case reads from.

.. un:: Where each kind of record is found in the documentation exports
   :id: SEG-UN-003
   :refines: SEG-US-001

   A user needs to input where each kind of record is found in the
   documentation exports.

.. un:: Whether a new case is ready for use
   :id: SEG-UN-004
   :refines: SEG-US-001

   A user needs to see whether a new case is ready for use.

Bring the current requirements, code and tests into the case
------------------------------------------------------------

Refines :need:`SEG-US-002`.

.. un:: The records that a sync wrote into the case
   :id: SEG-UN-005
   :refines: SEG-US-002

   A user needs to see the records that a sync wrote into the case.

.. un:: Why the current records cannot be read, before anything is written
   :id: SEG-UN-006
   :refines: SEG-US-002

   A user needs to see why the current records cannot be read, before
   anything is written.

.. un:: The links that no longer exist in the sources
   :id: SEG-UN-007
   :refines: SEG-US-002

   A user needs to see the links that no longer exist in the sources.

Know that the case is consistent
--------------------------------

Refines :need:`SEG-US-003`.

.. un:: Each finding that makes the case inconsistent, with the place where it lies
   :id: SEG-UN-008
   :refines: SEG-US-003

   A user needs to see each finding that makes the case inconsistent, with
   the place where it lies.

.. un:: Whether a check judged the case or the current sources
   :id: SEG-UN-009
   :refines: SEG-US-003

   A user needs to see whether a check judged the case or the current
   sources.

.. un:: Why a source cannot be read
   :id: SEG-UN-010
   :refines: SEG-US-003

   A user needs to see why a source cannot be read.

See the state of every trace link
---------------------------------

Refines :need:`SEG-US-004`.

.. un:: The state of every link
   :id: SEG-UN-011
   :refines: SEG-US-004

   A user needs to see the state of every link.

.. un:: Whether any link is suspect, broken or gone, as one verdict
   :id: SEG-UN-012
   :refines: SEG-US-004

   A user needs to see whether any link is suspect, broken, or affirmed and
   gone from the sources, as one verdict.

.. un:: The test evidence apart from the design links
   :id: SEG-UN-013
   :refines: SEG-US-004

   A user needs to see the test evidence apart from the design links.

.. un:: The rules that decide the state of a link
   :id: SEG-UN-104
   :refines: SEG-US-004

   A user needs to see the rules that decide the state of a link.

Find out whether one item still matches its record
--------------------------------------------------

Refines :need:`SEG-US-005`.

.. un:: For each content hash of an item, whether it matches its record
   :id: SEG-UN-014
   :refines: SEG-US-005

   A user needs to see for each content hash of an item, whether it matches
   its record.

.. un:: The current content behind each hash of an item
   :id: SEG-UN-015
   :refines: SEG-US-005

   A user needs to see the current content behind each hash of an item.

.. un:: The revision that the record of an item was extracted from
   :id: SEG-UN-016
   :refines: SEG-US-005

   A user needs to see the revision that the record of an item was extracted
   from.

.. un:: The revision and the cleanliness of the checkout that an item was read from
   :id: SEG-UN-017
   :refines: SEG-US-005

   A user needs to see the revision and the cleanliness of the checkout that
   an item was read from.

.. un:: An item without knowing its identifier
   :id: SEG-UN-018
   :refines: SEG-US-005

   A user needs to select an item without knowing its identifier.

Know whether each requirement is met
------------------------------------

Refines :need:`SEG-US-006`.

.. un:: Whether each requirement is satisfied
   :id: SEG-UN-019
   :refines: SEG-US-006

   A user needs to see whether each requirement is satisfied.

.. un:: The reason why a requirement is not satisfied
   :id: SEG-UN-020
   :refines: SEG-US-006

   A user needs to see the reason why a requirement is not satisfied.

.. un:: The rules that decide whether a requirement is satisfied
   :id: SEG-UN-102
   :refines: SEG-US-006

   A user needs to see the rules that decide whether a requirement is
   satisfied.

Know what blocks a proof of a scope
-----------------------------------

Refines :need:`SEG-US-007`.

.. un:: A scope, as the subtree below a requirement
   :id: SEG-UN-021
   :refines: SEG-US-007

   A user needs to select a scope, as the subtree below a requirement.

.. un:: Each finding that blocks a proof of the scope, with the place where it lies
   :id: SEG-UN-022
   :refines: SEG-US-007

   A user needs to see each finding that blocks a proof of the scope, with
   the place where it lies.

.. un:: The findings that only inform
   :id: SEG-UN-023
   :refines: SEG-US-007

   A user needs to see the findings that only inform.

.. un:: The rules that decide what blocks a proof
   :id: SEG-UN-103
   :refines: SEG-US-007

   A user needs to see the rules that decide what blocks a proof.

Produce a proof that others verify without trust in me
------------------------------------------------------

Refines :need:`SEG-US-008`.

.. un:: The reason when the tool refuses a proof
   :id: SEG-UN-024
   :refines: SEG-US-008

   A user needs to see the reason when the tool refuses a proof.

.. un:: The identifier of the generated package
   :id: SEG-UN-025
   :refines: SEG-US-008

   A user needs to see the identifier of the generated package.

.. un:: The digest of a package
   :id: SEG-UN-108
   :refines: SEG-US-008, SEG-US-044

   A user needs to see the digest of a package.

.. un:: The run evidence that a proof uses
   :id: SEG-UN-026
   :refines: SEG-US-008

   A user needs to input the run evidence that a proof uses.

.. un:: The location of a generated package
   :id: SEG-UN-027
   :refines: SEG-US-008

   A user needs to input the location of a generated package.

A proof to say what it does not cover
-------------------------------------

Refines :need:`SEG-US-009`.

.. un:: Whether the scope of a proof is the whole graph
   :id: SEG-UN-028
   :refines: SEG-US-009

   A user needs to see whether the scope of a proof is the whole graph.

.. un:: The stale outcomes that a proof left out
   :id: SEG-UN-029
   :refines: SEG-US-009

   A user needs to see the stale outcomes that a proof left out.

.. un:: The gaps in the coverage of a proof scope
   :id: SEG-UN-030
   :refines: SEG-US-009

   A user needs to see the gaps in the coverage of a proof scope.

Each case change to be a commit by a person
-------------------------------------------

Refines :need:`SEG-US-010`.

.. un:: The changes that a command wrote and that wait for a commit
   :id: SEG-UN-031
   :refines: SEG-US-010

   A user needs to see the changes that a command wrote and that wait for a
   commit.

Remove records that no longer belong to the project
---------------------------------------------------

Refines :need:`SEG-US-011`.

.. un:: The records to remove from the case
   :id: SEG-UN-032
   :refines: SEG-US-011

   A user needs to select the records to remove from the case.

.. un:: The links that lost an endpoint
   :id: SEG-UN-033
   :refines: SEG-US-011

   A user needs to see the links that lost an endpoint.

Choose which exported items enter the case
------------------------------------------

Refines :need:`SEG-US-012`.

.. un:: The item types that enter the case
   :id: SEG-UN-034
   :refines: SEG-US-012

   A user needs to input the item types that enter the case.

.. un:: The identifiers of the items that enter the case
   :id: SEG-UN-035
   :refines: SEG-US-012

   A user needs to input the identifiers of the items that enter the case.

.. un:: The listed identifiers that name no item of the export
   :id: SEG-UN-036
   :refines: SEG-US-012

   A user needs to see the listed identifiers that name no item of the
   export.

Know who made each affirmation and when
---------------------------------------

Refines :need:`SEG-US-013`.

.. un:: Who made the last affirmation of a link
   :id: SEG-UN-037
   :refines: SEG-US-013

   A user needs to see who made the last affirmation of a link.

.. un:: When the last affirmation of a link was made
   :id: SEG-UN-038
   :refines: SEG-US-013

   A user needs to see when the last affirmation of a link was made.

.. un:: The commit that recorded an affirmation
   :id: SEG-UN-039
   :refines: SEG-US-013

   A user needs to see the commit that recorded an affirmation.

.. un:: Whether the commit that recorded an affirmation is signed
   :id: SEG-UN-040
   :refines: SEG-US-013

   A user needs to see whether the commit that recorded an affirmation is
   signed.

.. un:: Whether the history of the case is incomplete
   :id: SEG-UN-041
   :refines: SEG-US-013

   A user needs to see whether the history of the case is incomplete.

.. un:: Affirmations by several people at the same time
   :id: SEG-UN-099
   :refines: SEG-US-013

   A user needs to affirm links while another person affirms other links of
   the same case, and to keep the maker, the time and the order of all
   these affirmations.

.. un:: Take back an affirmation that turns out to be wrong
   :id: SEG-UN-100
   :refines: SEG-US-013

   A user needs to take back an affirmation that turns out to be wrong, and to
   keep the affirmation, the person who took it back, the time and the reason.

The case to read my requirements from my documentation
------------------------------------------------------

Refines :need:`SEG-US-014`.

.. un:: The requirements of the export that the case cannot read, each with its reason
   :id: SEG-UN-045
   :refines: SEG-US-014

   A user needs to see the requirements of the export that the case cannot
   read, each with its reason.

.. un:: The field that names the parent of a requirement
   :id: SEG-UN-046
   :refines: SEG-US-014

   A user needs to input the field that names the parent of a requirement.

Record that a refinement holds
------------------------------

Refines :need:`SEG-US-015`.

.. un:: The refinement to affirm
   :id: SEG-UN-047
   :refines: SEG-US-015

   A user needs to select the refinement to affirm.

.. un:: The reason for an affirmation
   :id: SEG-UN-048
   :refines: SEG-US-015, SEG-US-022, SEG-US-025

   A user needs to input the reason for an affirmation.

.. un:: The role in which the affirmation is made
   :id: SEG-UN-049
   :refines: SEG-US-015, SEG-US-022, SEG-US-025

   A user needs to input the role in which the affirmation is made.

.. un:: The links that need an affirmation
   :id: SEG-UN-098
   :refines: SEG-US-015, SEG-US-022, SEG-US-025

   A user needs to see the links that need an affirmation, without the other
   links.

.. un:: The content of both ends that an affirmation binds
   :id: SEG-UN-050
   :refines: SEG-US-015

   A user needs to see the content of both ends that an affirmation binds.

.. un:: The links of a selection that cannot be affirmed
   :id: SEG-UN-051
   :refines: SEG-US-015

   A user needs to see the links of a selection that cannot be affirmed.

.. un:: The role in which a link was last affirmed
   :id: SEG-UN-113
   :refines: SEG-US-015, SEG-US-017

   A user needs to see the role in which a link was last affirmed.

.. un:: The reason for the last affirmation of a link
   :id: SEG-UN-114
   :refines: SEG-US-015, SEG-US-017

   A user needs to see the reason for the last affirmation of a link.

.. un:: The place of a link in the tree of the links
   :id: SEG-UN-117
   :refines: SEG-US-015, SEG-US-017

   A user needs to see the place of a link in the tree of the links.

.. un:: The links that lead to a link that needs an affirmation
   :id: SEG-UN-118
   :refines: SEG-US-015, SEG-US-017

   A user needs to see the links that lead from the top of the tree to a link
   that needs an affirmation.

.. un:: The title of an item in the tree of the links
   :id: SEG-UN-119
   :refines: SEG-US-015, SEG-US-017

   A user needs to see the title of an item in the tree of the links.

.. un:: The number of links that need an affirmation
   :id: SEG-UN-120
   :refines: SEG-US-015, SEG-US-017

   A user needs to see the number of links that need an affirmation.

Affirm a group of related links in one act
------------------------------------------

Refines :need:`SEG-US-016`.

.. un:: The subtree of refinements below a requirement
   :id: SEG-UN-052
   :refines: SEG-US-016

   A user needs to select the subtree of refinements below a requirement.

.. un:: The kind, the source or the target that narrows a group of links
   :id: SEG-UN-053
   :refines: SEG-US-016

   A user needs to input the kind, the source or the target that narrows a
   group of links.

.. un:: The links that a selection holds, before the affirmation
   :id: SEG-UN-054
   :refines: SEG-US-016, SEG-US-037, SEG-US-039

   A user needs to see the links that a selection holds, before the
   affirmation.

Know which refinements a requirement change made suspect
--------------------------------------------------------

Refines :need:`SEG-US-017`.

.. un:: The suspect refinements below a requirement
   :id: SEG-UN-055
   :refines: SEG-US-017

   A user needs to see the suspect refinements below a requirement.

.. un:: For a suspect link, whether its own ends changed or a link that it rests on
   :id: SEG-UN-056
   :refines: SEG-US-017

   A user needs to see for a suspect link, whether its own ends changed or a
   link that it rests on.

.. un:: The end of a link that changed since the last affirmation
   :id: SEG-UN-115
   :refines: SEG-US-017, SEG-US-018

   A user needs to see the end of a link that changed since the last
   affirmation.

.. un:: The colours that mark a change
   :id: SEG-UN-116
   :refines: SEG-US-017, SEG-US-018

   A user needs to input the colours that mark a change.

See what changed in a requirement since its last affirmation
------------------------------------------------------------

Refines :need:`SEG-US-018`.

.. un:: For each hash of a requirement, whether it differs from the affirmed hash
   :id: SEG-UN-057
   :refines: SEG-US-018

   A user needs to see for each hash of a requirement, whether it differs
   from the affirmed hash.

.. un:: What changed in a requirement since its last affirmation
   :id: SEG-UN-058
   :refines: SEG-US-018

   A user needs to see what changed in the text of a requirement since its
   last affirmation.

Mark in my code documentation which requirement the code implements
-------------------------------------------------------------------

Refines :need:`SEG-US-019`.

.. un:: The requirements that a part of the code implements
   :id: SEG-UN-059
   :refines: SEG-US-019

   A user needs to see the requirements that a part of the code implements.

Know which affirmed links my change makes suspect
-------------------------------------------------

Refines :need:`SEG-US-020`.

.. un:: The affirmed links that a change makes suspect
   :id: SEG-UN-060
   :refines: SEG-US-020

   A user needs to see the affirmed links that a change makes suspect.

.. un:: The change to judge, before it merges
   :id: SEG-UN-061
   :refines: SEG-US-020

   A user needs to input the change to judge, before it merges.

Know why the case cannot read a part of my code
-----------------------------------------------

Refines :need:`SEG-US-021`.

.. un:: Each part of the code that the case cannot read, with its reason
   :id: SEG-UN-062
   :refines: SEG-US-021

   A user needs to see each part of the code that the case cannot read, with
   its reason.

.. un:: Each malformed item of an export, with its reason
   :id: SEG-UN-063
   :refines: SEG-US-021

   A user needs to see each malformed item of an export, with its reason.

Record that code in my area implements its requirement
------------------------------------------------------

Refines :need:`SEG-US-022`.

.. un:: The Implements link to affirm
   :id: SEG-UN-064
   :refines: SEG-US-022

   A user needs to select the Implements link to affirm.

.. un:: The code and the requirement that an affirmation binds
   :id: SEG-UN-065
   :refines: SEG-US-022

   A user needs to see the code and the requirement that an affirmation
   binds.

My affirmation to name the revision that I reviewed
---------------------------------------------------

Refines :need:`SEG-US-023`.

.. un:: The revision that an affirmation names
   :id: SEG-UN-066
   :refines: SEG-US-023

   A user needs to see the revision that an affirmation names.

.. un:: The revision of the code, when the tool cannot find it
   :id: SEG-UN-067
   :refines: SEG-US-023

   A user needs to input the revision of the code, when the tool cannot find
   it.

.. un:: Why the tool cannot find the revision of the code
   :id: SEG-UN-068
   :refines: SEG-US-023

   A user needs to see why the tool cannot find the revision of the code.

See what changed in the code since my last affirmation
------------------------------------------------------

Refines :need:`SEG-US-024`.

.. un:: For each hash of the code, whether it differs from the affirmed hash
   :id: SEG-UN-069
   :refines: SEG-US-024

   A user needs to see for each hash of the code, whether it differs from
   the affirmed hash.

.. un:: What changed in the code since its last affirmation
   :id: SEG-UN-070
   :refines: SEG-US-024

   A user needs to see what changed in the code since its last affirmation.

Record that a test specification verifies its requirement
---------------------------------------------------------

Refines :need:`SEG-US-025`.

.. un:: The Verifies link to affirm
   :id: SEG-UN-073
   :refines: SEG-US-025

   A user needs to select the Verifies link to affirm.

.. un:: The test specification and the requirement that an affirmation binds
   :id: SEG-UN-074
   :refines: SEG-US-025

   A user needs to see the test specification and the requirement that an
   affirmation binds.

Test results matched with their test specifications automatically
-----------------------------------------------------------------

Refines :need:`SEG-US-026`.

.. un:: Each result of a run that matches no test specification
   :id: SEG-UN-077
   :refines: SEG-US-026

   A user needs to see each result of a run that matches no test
   specification.

.. un:: The result of each test specification in a run
   :id: SEG-UN-078
   :refines: SEG-US-026

   A user needs to see the result of each test specification in a run.

.. un:: The status of a result that has no counterpart in the result set
   :id: SEG-UN-079
   :refines: SEG-US-026

   A user needs to see the status of a result that has no counterpart in the
   result set.

A result to count only for the revision that it ran against
-----------------------------------------------------------

Refines :need:`SEG-US-027`.

.. un:: The results that are stale because they ran against another revision
   :id: SEG-UN-080
   :refines: SEG-US-027

   A user needs to see the results that are stale because they ran against
   another revision.

.. un:: Why a run cannot be used as evidence
   :id: SEG-UN-081
   :refines: SEG-US-027

   A user needs to see why a run cannot be used as evidence.

.. un:: The run evidence that a verdict uses
   :id: SEG-UN-082
   :refines: SEG-US-027

   A user needs to select the run evidence that a verdict uses.

See which requirements have no test or no passing result
--------------------------------------------------------

Refines :need:`SEG-US-028`.

.. un:: The requirements with no test specification
   :id: SEG-UN-083
   :refines: SEG-US-028

   A user needs to see the requirements with no test specification.

.. un:: The requirements whose tests have no passing result
   :id: SEG-UN-084
   :refines: SEG-US-028

   A user needs to see the requirements whose tests have no passing result.

Know whether each check passed, failed or was not judged
--------------------------------------------------------

Refines :need:`SEG-US-029`.

.. un:: Whether a command passed, failed or did not judge
   :id: SEG-UN-085
   :refines: SEG-US-029

   A user needs to see whether a command passed, failed or did not judge.

.. un:: The reason when a command did not judge
   :id: SEG-UN-086
   :refines: SEG-US-029

   A user needs to see the reason when a command did not judge.

The results in a form that a program reads
------------------------------------------

Refines :need:`SEG-US-030`.

.. un:: The full report of a command in a form that a program reads
   :id: SEG-UN-087
   :refines: SEG-US-030

   A user needs to see the full report of a command in a form that a program
   reads.

Give input locations per build machine, outside the project files
-----------------------------------------------------------------

Refines :need:`SEG-US-031`.

.. un:: The location of each input on one build machine
   :id: SEG-UN-088
   :refines: SEG-US-031

   A user needs to input the location of each input on one build machine.

.. un:: The inputs that the case needs from a build machine
   :id: SEG-UN-089
   :refines: SEG-US-031

   A user needs to see the inputs that the case needs from a build machine.

Verify a proof package with only the package and the tool
---------------------------------------------------------

Refines :need:`SEG-US-033`.

.. un:: The package to verify
   :id: SEG-UN-090
   :refines: SEG-US-033

   A user needs to select the package to verify.

.. un:: The result of each verification check
   :id: SEG-UN-091
   :refines: SEG-US-033

   A user needs to see the result of each verification check.

.. un:: The check that failed, and why
   :id: SEG-UN-092
   :refines: SEG-US-033

   A user needs to see the check that failed, and why.

Verify the test evidence of a package against the recorded runs
---------------------------------------------------------------

Refines :need:`SEG-US-034`.

.. un:: The run evidence that a package names
   :id: SEG-UN-093
   :refines: SEG-US-034

   A user needs to input the run evidence that a package names.

.. un:: Whether the test evidence of a package follows from the runs
   :id: SEG-UN-094
   :refines: SEG-US-034

   A user needs to see whether the test evidence of a package follows from
   the runs.

Verify that a person affirmed each design link in a package
-----------------------------------------------------------

Refines :need:`SEG-US-035`.

.. un:: Whether an affirmation stands behind each design link of a package
   :id: SEG-UN-095
   :refines: SEG-US-035

   A user needs to see whether an affirmation stands behind each design link
   of a package.

Read what a package does not establish
--------------------------------------

Refines :need:`SEG-US-036`.

.. un:: The scope, the revision and the runs that a package records
   :id: SEG-UN-096
   :refines: SEG-US-036

   A user needs to see the scope, the revision and the runs that a package
   records.

.. un:: The gaps that a package lists
   :id: SEG-UN-097
   :refines: SEG-US-036

   A user needs to see the gaps that a package lists.

.. un:: The versions of the programs that judged a proof
   :id: SEG-UN-112
   :refines: SEG-US-036

   A user needs to see the versions of the programs that judged a proof.

Know that a package is the one that the safety manager sent
-----------------------------------------------------------

Refines :need:`SEG-US-044`.

.. un:: The expected digest of a package
   :id: SEG-UN-109
   :refines: SEG-US-044

   A user needs to input the expected digest of a package.

.. un:: Whether a package is the one that the expected digest names
   :id: SEG-UN-110
   :refines: SEG-US-044

   A user needs to see whether a package is the one that the expected digest
   names.

.. un:: Each file of a package that is not as the package records it
   :id: SEG-UN-111
   :refines: SEG-US-044

   A user needs to see each file of a package that is not as the package
   records it.

Affirm a group of related links in one act
------------------------------------------

Refines :need:`SEG-US-037`.

.. un:: The Implements links of one area of the code
   :id: SEG-UN-071
   :refines: SEG-US-037

   A user needs to select the Implements links of one area of the code.

Know which Implements links a code change made suspect
------------------------------------------------------

Refines :need:`SEG-US-038`.

.. un:: The suspect Implements links of one area of the code
   :id: SEG-UN-072
   :refines: SEG-US-038

   A user needs to see the suspect Implements links of one area of the code.

Affirm a group of related links in one act
------------------------------------------

Refines :need:`SEG-US-039`.

.. un:: The Verifies links below a requirement
   :id: SEG-UN-075
   :refines: SEG-US-039

   A user needs to select the Verifies links below a requirement.

Know which Verifies links a change made suspect
-----------------------------------------------

Refines :need:`SEG-US-040`.

.. un:: The suspect Verifies links below a requirement
   :id: SEG-UN-076
   :refines: SEG-US-040

   A user needs to see the suspect Verifies links below a requirement.

Upgrade an existing case to a new version of affirmatrix
--------------------------------------------------------

Refines :need:`SEG-US-041`.

.. un:: Each schema of the case that differs from the schema of the tool
   :id: SEG-UN-042
   :refines: SEG-US-041

   A user needs to see each schema of the case that differs from the schema
   of the tool.

.. un:: The upgrade of the schema copy of a case
   :id: SEG-UN-043
   :refines: SEG-US-041

   A user needs to select the upgrade of the schema copy of a case.

.. un:: The upgrade of a case of an earlier format
   :id: SEG-UN-101
   :refines: SEG-US-041

   A user needs to select the upgrade of a case of an earlier format, with
   the person and the date of each affirmation.

The case to hold no copy of the sources
---------------------------------------

Refines :need:`SEG-US-042`.

.. un:: The content behind a recorded hash, read from its repository
   :id: SEG-UN-044
   :refines: SEG-US-042

   A user needs to see the content behind a recorded hash, read from its
   repository.

Judge a case with the rules of my project
-----------------------------------------

Refines :need:`SEG-US-043`.

.. un:: The rules that judge a case
   :id: SEG-UN-105
   :refines: SEG-US-043

   A user needs to input the rules that judge a case.

.. un:: The reason why rules are refused, with the place where it lies
   :id: SEG-UN-106
   :refines: SEG-US-043

   A user needs to see the reason why rules are refused, with the place
   where it lies.

.. un:: The rules that judged a proof
   :id: SEG-UN-107
   :refines: SEG-US-043, SEG-US-036

   A user needs to see the rules that judged a proof.
