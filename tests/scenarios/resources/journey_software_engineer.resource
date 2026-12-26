*** Settings ***
Documentation       The steps of the journey of the software engineer.
Resource            journey.resource

*** Keywords ***
the requirement says 85 °C, and the code still says 90 °C
    The case after the limit was lowered in the documentation
    ${requirement}=    Get File    ${HEATER}${/}doc${/}requirements.rst
    Should Contain    ${requirement}    hotter than 85 °C, the heater shall be off
    ${code}=    Get File    ${HEATER}${/}src${/}heater.c
    Should Contain    ${code}    limit = 90;

the links from the code and from the test to this requirement wait for a review
    The links that wait should be    ${LINK_FROM_CODE}    ${LINK_FROM_TEST}

the software engineer lowers the limit in the code and in its test
    [Documentation]    The third state of the example is this change. The requirement
    ...    stays as it is. Nothing is read into the case.
    ${waiting}=    Links that wait for a review
    Set Test Variable    ${WAITING BEFORE}    ${waiting}
    ${case}=    Files below    ${CASE}
    Set Test Variable    ${CASE BEFORE}    ${case}
    Bring the example to state 3-code-follows
    ${changed}=    Git    ${HEATER}    software engineer    diff    --name-only    HEAD~1    HEAD
    ${files}=    Split To Lines    ${changed}
    ${expected}=    Create List    doc/tests.rst    src/heater.c    tests/test_heater.c
    Lists Should Be Equal    ${files}    ${expected}
    ${code}=    Get File    ${HEATER}${/}src${/}heater.c
    Should Contain    ${code}    limit = 85;

asks which links the change concerns, before it is in the case
    ${waiting}=    Links that wait for a review
    Set Test Variable    ${WAITING AFTER}    ${waiting}

affirmatrix names one more link, because the same function also warms cold water
    ${more}=    Evaluate    sorted(set($WAITING_AFTER) - set($WAITING_BEFORE))
    ${expected}=    Create List    ${LINK_TO_WARMING}
    Lists Should Be Equal    ${more}    ${expected}
    List Should Contain Sub List    ${WAITING AFTER}    ${WAITING BEFORE}
    # The new link goes to the requirement about warming, from the function that
    # the waiting link to the limit starts at.
    ${requirement}=    Get File    ${HEATER}${/}doc${/}requirements.rst
    Should Match Regexp    ${requirement}    The heater warms cold water\\s+:id: WH-REQ-3

affirmatrix leaves the case as it was
    ${case}=    Files below    ${CASE}
    Files should be the same    ${CASE BEFORE}    ${case}
