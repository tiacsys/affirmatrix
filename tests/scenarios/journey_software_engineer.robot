*** Settings ***
Documentation       The journey of the software engineer, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_software_engineer.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
A software engineer asks which reviews a change costs
    [Documentation]    A requirement has a new limit, and the code still has the old one. A software
    ...    engineer changes the code and its test, and asks which links the change concerns
    ...    before the change is in the case.
    ...
    ...    :test-id: SEG-SC-006
    ...    :verifies: SEG-US-020
    [Tags]    SEG-SC-006    SEG-US-020
    Given the requirement says 85 °C, and the code still says 90 °C
    And the links from the code and from the test to this requirement wait for a review
    When the software engineer lowers the limit in the code and in its test
    And asks which links the change concerns, before it is in the case
    Then affirmatrix names one more link, because the same function also warms cold water
    And affirmatrix leaves the case as it was
