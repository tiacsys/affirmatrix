*** Settings ***
Documentation       The steps of the journey of the CI pipeline administrator. Each time the
...                 pipeline asks, the step keeps the files of the workspace from before
...                 and after: the project, the case and what belongs to them.
Resource            journey.resource

*** Variables ***
@{BOTH NEEDS}       --scope    WH-NEED-1    --scope    WH-NEED-2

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
    ...    --input    test-run=runs/3-code-follows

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

# ---- another machine ---------------------------------------------------------------

a case that names its inputs, and a build machine where they lie in other folders
    [Documentation]    The build machine gets a clone of the case, which holds no location, and
    ...    the project, the documentation build and the run in folders with other names.
    The case of the first state, with every link affirmed
    ${first}=    Ask for JSON    proof    check    @{BOTH NEEDS}    --input    test-run=runs/1-start
    Set Test Variable    ${FIRST VERDICT}    ${{($RESULT.rc, $first)}}
    ${machine}=    A new directory    build-machine-
    Git    ${machine}    safety manager    clone    --quiet    ${CASE}    case
    Copy Directory    ${HEATER}    ${machine}${/}checkout
    Copy Directory    ${WORKSPACE}${/}generated    ${machine}${/}html
    Copy Directory    ${WORKSPACE}${/}runs${/}1-start    ${machine}${/}results
    File Should Not Exist    ${machine}${/}case${/}affirmatrix.local.yaml
    Set Test Variable    ${WORKSPACE}    ${machine}
    Set Test Variable    ${LOCAL FILE}    ${machine}${/}case${/}affirmatrix.local.yaml
    ${before}=    Files below    ${machine}
    Set Test Variable    ${BEFORE}    ${before}

the administrator asks for a local file on the build machine
    Affirmatrix    config    locate
    Show the output
    Exit Status Should Be    0

affirmatrix writes a file that lists each input, with its location left open
    ${text}=    Get File    ${LOCAL FILE}
    FOR    ${input}    IN    water-heater    docs-build    test-run
        Should Contain    ${text}    \n${input}:\n
    END
    ${configuration}=    Ask for JSON    config    show
    FOR    ${input}    IN    @{configuration}[inputs]
        Should Be Equal    ${configuration}[inputs][${input}][location]    ${None}
    END

the administrator fills in the locations, and the pipeline asks for a verdict
    ${text}=    Get File    ${LOCAL FILE}
    ${text}=    Replace String    ${text}    water-heater:\n    water-heater: ../checkout\n
    ${text}=    Replace String    ${text}    docs-build:\n    docs-build: ../html\n
    ${text}=    Replace String    ${text}    test-run:\n    test-run: ../results\n
    Create File    ${LOCAL FILE}    ${text}
    ${answer}=    Ask for JSON    proof    check    @{BOTH NEEDS}
    Set Test Variable    ${SECOND VERDICT}    ${{($RESULT.rc, $answer)}}

affirmatrix gives the same verdict as on the first machine
    Should Be Equal    ${SECOND VERDICT}    ${FIRST VERDICT}
    Should Be Equal As Integers    ${SECOND VERDICT}[0]    0

affirmatrix has changed neither the project nor the case
    [Documentation]    The local file is the only new file, and git does not see it in the case.
    ${after}=    Files below    ${WORKSPACE}
    ${rest}=    Evaluate    {name: data for name, data in $after.items() if 'affirmatrix.local.yaml' not in str(name)}
    Files should be the same    ${BEFORE}    ${rest}
    ${changes}=    Git    ${WORKSPACE}${/}case    safety manager    status    --porcelain
    Should Be Empty    ${changes}
