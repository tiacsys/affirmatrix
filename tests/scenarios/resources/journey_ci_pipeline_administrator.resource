*** Settings ***
Documentation       The steps of the journey of the CI pipeline administrator. Each time the
...                 pipeline asks, the step keeps the files of the workspace from before
...                 and after: the project, the case and what belongs to them.
Resource            journey.resource

*** Keywords ***
a change of the code is in the case, and its links wait for a review
    The case after the code followed
    The links that wait should be    ${LINK_FROM_CODE}    ${LINK_TO_WARMING}    ${LINK_FROM_TEST}
    ${asks}=    Create List
    Set Test Variable    ${ASKS}    ${asks}

the pipeline asks for a verdict on the case
    The pipeline runs    graph    status

affirmatrix gives a negative verdict, and names the open links in a form that a program reads
    [Documentation]    The answer is JSON. A link is open when its state is not active.
    Should Be Equal As Integers    ${VERDICT}    1
    ${open}=    Evaluate
    ...    {f"{e['from']} {e['kind']} {e['to']}": e['state'] for e in $ANSWER['edges'] if e['state'] != 'active'}
    ${expected}=    Create Dictionary
    ...    ${LINK_FROM_CODE}=directlyOutdated
    ...    ${LINK_TO_WARMING}=directlyOutdated
    ...    ${LINK_FROM_TEST}=directlyOutdated
    ...    ${REFINEMENT}=transitivelySuspect
    ...    WH-REQ-3 Refines WH-NEED-2=transitivelySuspect
    Dictionaries Should Be Equal    ${open}    ${expected}

the reviewers have affirmed the links and the pipeline asks again
    Affirm and commit    software maintainer    The code follows the limit.    --kind    Implements
    Affirm and commit    test engineer    The test follows the limit.    --kind    Verifies
    The pipeline runs    graph    status

affirmatrix gives a positive verdict
    Should Be Equal As Integers    ${VERDICT}    0
    Length Should Be    ${ANSWER}[edges]    9
    FOR    ${edge}    IN    @{ANSWER}[edges]
        Should Be Equal    ${edge}[state]    active
    END

the pipeline asks about a requirement that does not exist
    The pipeline runs    proof    check    --scope    WH-REQ-99

affirmatrix reports that it could not judge, which is neither passed nor failed
    [Documentation]    The exit status for passed is 0 and for failed is 1.
    Should Be Equal As Integers    ${VERDICT}    2
    Dictionary Should Not Contain Key    ${ANSWER}    blocked
    Should Be Equal    ${ANSWER}[error]    requested requirement 'WH-REQ-99' is not in the graph

affirmatrix has changed neither the project nor the case for the pipeline
    Length Should Be    ${ASKS}    3
    FOR    ${ask}    IN    @{ASKS}
        Files should be the same    ${ask}[0]    ${ask}[1]
    END

The pipeline runs
    [Arguments]    @{arguments}
    ${before}=    Files below    ${WORKSPACE}
    ${answer}=    Ask for JSON    @{arguments}
    Set Test Variable    ${ANSWER}    ${answer}
    Set Test Variable    ${VERDICT}    ${RESULT.rc}
    ${after}=    Files below    ${WORKSPACE}
    Append To List    ${ASKS}    ${{($before, $after)}}
