*** Settings ***
Documentation       The journeys of the safety manager, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_safety_manager.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
A safety manager goes from an empty case to a proof
    [Documentation]    A safety manager starts a case for the water heater and asks what blocks a proof
    ...    that the water never boils over. The reviewers affirm their links. The safety
    ...    manager makes the proof, verifies it and looks at the history of the case.
    ...
    ...    :test-id: SEG-SC-005
    ...    :verifies: SEG-US-001, SEG-US-002, SEG-US-003, SEG-US-004, SEG-US-007, SEG-US-008, SEG-US-009, SEG-US-010, SEG-US-013
    [Tags]    SEG-SC-005    SEG-US-001    SEG-US-002    SEG-US-003    SEG-US-004
    ...    SEG-US-007    SEG-US-008    SEG-US-009    SEG-US-010    SEG-US-013
    Given the project of the water heater, without a case
    When the safety manager starts a case and brings the project into it
    Then affirmatrix reports that the case is consistent
    And affirmatrix names nine links, none of them reviewed
    When the safety manager asks what blocks a proof that the water never boils over
    Then affirmatrix names every link and every requirement below this need that is still open
    When the requirements engineer, the software maintainer and the test engineer affirm their links
    Then affirmatrix shows who affirmed each link, and when
    And affirmatrix names nothing that still blocks the proof
    When the safety manager makes the proof and verifies it
    Then affirmatrix confirms the proof
    And affirmatrix states that the proof does not cover the whole project
    When the safety manager looks at the history of the case
    Then they see who made each change

A safety manager brings requirements from two documents into the case
    [Documentation]    The safety needs stand in one document, and the requirements in another. A
    ...    requirement refines a need of the other document.
    ...
    ...    :test-id: SEG-SC-012
    ...    :verifies: SEG-US-002
    [Tags]    SEG-SC-012    SEG-US-002
    Given the needs of the water heater in one document, and its requirements in another
    When the safety manager brings both documents into the case
    Then affirmatrix shows the links from the requirements to the needs
    And affirmatrix calls no link broken

A safety manager does not mistake an old documentation build for the current one
    [Documentation]    The limit in the documentation is lowered, but nobody has built the documentation
    ...    again. affirmatrix refuses the old build. The safety manager then decides to use
    ...    it all the same.
    ...
    ...    :test-id: SEG-SC-013
    ...    :verifies: SEG-US-002
    [Tags]    SEG-SC-013    SEG-US-002
    Given the limit is lowered to 85 °C, and the documentation build is from before this change
    When the safety manager brings the documentation build into the case
    Then affirmatrix refuses it, and names the revision of the build and the current revision
    And affirmatrix leaves the case as it was
    When the safety manager decides to use the old build all the same
    Then affirmatrix records the old limit, and the revision of the build beside it

A safety manager upgrades a case and loses no affirmation
    [Documentation]    A case was made with the version of affirmatrix before the format changed. Several
    ...    people affirmed its links. The safety manager upgrades it.
    ...
    ...    :test-id: SEG-SC-014
    ...    :verifies: SEG-US-013, SEG-US-041
    [Tags]    SEG-SC-014    SEG-US-013    SEG-US-041
    Given a case in the old format, with every link affirmed by its reviewer
    When the safety manager upgrades the case
    Then affirmatrix reports that the case is consistent
    And affirmatrix still names who affirmed each link, and when
    And affirmatrix asks for no new review

A safety manager uses the rules of the project
    [Documentation]    The rules of affirmatrix let an open test failure block a proof. A project has
    ...    another view of this failure and brings its own rules. The proof names them, so that
    ...    an assessor can read them. Rules that do not say what blocks are refused.
    ...
    ...    :test-id: SEG-SC-018
    ...    :verifies: SEG-US-043
    [Tags]    SEG-SC-018    SEG-US-043    target
    Given a case with an open test failure, which the rules of affirmatrix block
    When the safety manager gives the project its own rules, in which this failure is only a note
    Then affirmatrix does not block the proof, and shows the failure as a note
    And the proof names the rules that were used
    When the safety manager removes the rule that says what blocks
    Then affirmatrix refuses the rules and names what is missing
