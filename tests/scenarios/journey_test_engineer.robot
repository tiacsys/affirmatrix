*** Settings ***
Documentation       The journey of the test engineer, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_test_engineer.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
A test engineer sees that only results for this code count
    [Documentation]    A test engineer reviews the changed test. A test run from before the change does
    ...    not count. A test run of the changed code counts, and each result finds its
    ...    test.
    ...
    ...    :test-id: SEG-SC-008
    ...    :verifies: SEG-US-025, SEG-US-026, SEG-US-027, SEG-US-028, SEG-US-040
    [Tags]    SEG-SC-008    SEG-US-025    SEG-US-026    SEG-US-027    SEG-US-028
    ...    SEG-US-040
    Given the code follows the lowered limit, and only the test engineer has a review left
    When the test engineer looks at the changed test and affirms that it verifies the requirement
    Then affirmatrix asks for no more review
    When the test engineer brings in the test run from before the change
    Then affirmatrix counts none of its results, and names every requirement as open
    When the test engineer brings in a test run of the changed code
    Then affirmatrix matches each result with its test, without a list kept by hand
    And affirmatrix names no requirement as open
