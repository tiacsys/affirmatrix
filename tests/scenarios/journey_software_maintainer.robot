*** Settings ***
Documentation       The journeys of the software maintainer, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_software_maintainer.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
A software maintainer reviews the code that changed
    [Documentation]    The code follows the lowered limit. A software maintainer asks which links from
    ...    the code need a review, looks at the function and affirms its links in one act.
    ...
    ...    :test-id: SEG-SC-007
    ...    :verifies: SEG-US-022, SEG-US-023, SEG-US-024, SEG-US-037, SEG-US-038
    [Tags]    SEG-SC-007    SEG-US-022    SEG-US-023    SEG-US-024    SEG-US-037
    ...    SEG-US-038
    Given the code follows the lowered limit, and the change is in the case
    When the software maintainer asks which links from the code need a review
    Then affirmatrix names two links, both from the function that switches the heater
    When the software maintainer looks at the function
    Then affirmatrix shows the old limit and the new limit, and no other change in the code
    When the software maintainer affirms both links in one act
    Then affirmatrix records the exact revision of the code that was reviewed
    And affirmatrix asks for no more review of a link from the code

A software maintainer withdraws a wrong affirmation
    [Documentation]    A software maintainer has affirmed a link and published the affirmation. Then they
    ...    find that the code does not implement the requirement.
    ...
    ...    :test-id: SEG-SC-016
    [Tags]    SEG-SC-016    target
    Given a published affirmation that turns out to be wrong
    When the software maintainer withdraws it, with a reason
    Then affirmatrix asks for a new review of this link, and of no other
    And affirmatrix still shows the affirmation, who withdrew it, and the reason
