*** Settings ***
Documentation       The journeys of the requirements engineer, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_requirements_engineer.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
A requirements engineer lowers a limit and reviews what follows from it
    [Documentation]    A requirements engineer lowers the temperature limit in the
    ...    documentation of the water heater and brings the change into the case.
    ...    affirmatrix asks for a review of the links that the change concerns. The
    ...    engineer looks at what changed in the refinement and affirms it with a
    ...    reason. The links from the code and from the test wait for their own
    ...    reviewers.
    ...
    ...    :test-id: SEG-SC-004
    ...    :verifies: SEG-US-014, SEG-US-015, SEG-US-017, SEG-US-018
    [Tags]    SEG-SC-004    SEG-US-014    SEG-US-015    SEG-US-017    SEG-US-018
    Given the case of the water heater, with every link affirmed
    When the requirements engineer lowers the limit from 90 °C to 85 °C in the documentation
    And brings the change into the case
    Then affirmatrix asks for a review of three links
    And one of them is a refinement, which the requirements engineer has to review
    When the requirements engineer looks at that refinement
    Then affirmatrix shows the old limit and the new limit, and no other change
    When the requirements engineer affirms that the refinement still holds, with a reason
    Then affirmatrix records the role and the reason in the case, and shows who affirmed it
    And affirmatrix asks for no more review of the refinement
    And affirmatrix still asks for a review of the links from the code and from the test

A requirements engineer and a software maintainer review at the same time
    [Documentation]    Both start from the same case, and each affirms their own links. The requirements
    ...    engineer publishes first. The software maintainer puts their affirmation behind it.
    ...
    ...    :test-id: SEG-SC-015
    ...    :verifies: SEG-US-013
    [Tags]    SEG-SC-015    SEG-US-013
    Given a requirements engineer and a software maintainer who start from the same case
    When each of them affirms their own links
    And the requirements engineer publishes first
    And the software maintainer puts their affirmation behind the published one
    Then no file of the case is in conflict
    And affirmatrix shows one line of affirmations, the later one behind the first
    And affirmatrix still names who affirmed each link, and when

A requirements engineer sees at a glance what waits
    [Documentation]    One requirement has changed. The requirements engineer sees where in the
    ...    tree the waiting links are and why they wait, and reads on what ground each link was
    ...    affirmed before.
    ...
    ...    :test-id: SEG-SC-020
    ...    :verifies: SEG-US-014, SEG-US-015
    [Tags]    SEG-SC-020    SEG-US-014    SEG-US-015    target
    Given a case in which one requirement has changed since its affirmation
    When the requirements engineer asks for the tree of the links that need an affirmation
    Then affirmatrix shows only the branches that lead to these links, and names the changed requirement
    When the requirements engineer looks at one of these links
    Then affirmatrix shows in which role and for which reason it was last affirmed
