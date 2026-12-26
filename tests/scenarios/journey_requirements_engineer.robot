*** Settings ***
Documentation       The journey of the requirements engineer, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_requirements_engineer.resource
Test Teardown       Remove the workspace

*** Test Cases ***
A requirements engineer lowers a limit and reviews what follows from it
    [Documentation]    A requirements engineer lowers the temperature limit in the
    ...    documentation of the water heater and brings the change into the case. The
    ...    case asks for a review of the links that the change concerns. The engineer
    ...    looks at what changed in the refinement and affirms it with a reason. The
    ...    links from the code and from the test wait for their own reviewers.
    ...
    ...    :test-id: SEG-SC-004
    ...    :verifies: SEG-US-014, SEG-US-015, SEG-US-017, SEG-US-018
    [Tags]    SEG-SC-004    SEG-US-014    SEG-US-015    SEG-US-017    SEG-US-018
    Given the case of the water heater, with every link affirmed
    When the requirements engineer lowers the limit from 90 °C to 85 °C in the documentation
    And brings the change into the case
    Then the case asks for a review of three links
    And one of them is a refinement, which the requirements engineer has to review
    When the requirements engineer looks at that refinement
    Then they see the old limit and the new limit, and no other change
    When the requirements engineer affirms that the refinement still holds, with a reason
    Then the case holds who affirmed it, in which role, and why
    And the refinement needs no more review
    And the links from the code and from the test still wait for their own reviewers
