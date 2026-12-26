*** Settings ***
Documentation       The journey of the safety manager, on the water-heater example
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
