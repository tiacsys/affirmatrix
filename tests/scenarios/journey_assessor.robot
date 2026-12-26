*** Settings ***
Documentation       The journey of the assessor, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_assessor.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
An assessor trusts the package, not the sender
    [Documentation]    An assessor verifies a proof package with only the package and the tool. Then
    ...    the assessor also gets the project, the test runs and the case. Last, the
    ...    assessor verifies with a test run that someone has changed.
    ...
    ...    :test-id: SEG-SC-010
    ...    :verifies: SEG-US-033, SEG-US-034, SEG-US-035, SEG-US-036
    [Tags]    SEG-SC-010    SEG-US-033    SEG-US-034    SEG-US-035    SEG-US-036
    Given a proof package that the safety manager has sent
    When the assessor verifies the package with only the package and the tool
    Then affirmatrix confirms the package, and names the checks that need more than the package
    And affirmatrix states that the proof does not cover the whole project
    When the assessor also gets the project, the test runs and the case, and verifies again
    Then affirmatrix confirms that every result comes from a recorded test run
    And affirmatrix confirms that a person affirmed every link in the package
    When the assessor verifies with a test run in which someone has changed a result
    Then affirmatrix rejects the verification and names that test run
