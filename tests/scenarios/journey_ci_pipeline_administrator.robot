*** Settings ***
Documentation       The journeys of the CI pipeline administrator, on the water-heater example
...                 (examples/water-heater). One sentence is one step. The commands and
...                 the checks are in the keywords.
Resource            resources/journey_ci_pipeline_administrator.resource
Test Teardown       Remove the scratch directories

*** Test Cases ***
A CI pipeline administrator lets a pipeline judge the case and change nothing
    [Documentation]    A pipeline asks for a verdict on a case with open links, then on the case after
    ...    the reviews, then about a requirement that does not exist. The pipeline changes
    ...    no file of the project or of the case.
    ...
    ...    :test-id: SEG-SC-009
    ...    :verifies: SEG-US-029, SEG-US-030, SEG-US-032
    [Tags]    SEG-SC-009    SEG-US-029    SEG-US-030    SEG-US-032
    Given a change of the code is in the case, and its links wait for a review
    When the pipeline asks for a verdict on the case
    Then affirmatrix gives a negative verdict, and names the open links in a form that a program reads
    When the reviewers have affirmed the links and the pipeline asks again
    Then affirmatrix gives a positive verdict
    When the pipeline asks about a requirement that does not exist
    Then affirmatrix reports that it could not judge, which is neither passed nor failed
    And affirmatrix has changed neither the project nor the case for the pipeline

A CI pipeline administrator runs the case on another machine
    [Documentation]    The case names its inputs. On the build machine they lie in other folders. The
    ...    administrator gives the locations in a local file. The verdict is the same, and
    ...    neither the case nor the project changes.
    ...
    ...    :test-id: SEG-SC-011
    ...    :verifies: SEG-US-031
    [Tags]    SEG-SC-011    SEG-US-031    target
    Given a case that names its inputs, and a build machine where they lie in other folders
    When the administrator asks for a local file on the build machine
    Then affirmatrix writes a file that lists each input, with its location left open
    When the administrator fills in the locations, and the pipeline asks for a verdict
    Then affirmatrix gives the same verdict as on the first machine
    And affirmatrix has changed neither the project nor the case
