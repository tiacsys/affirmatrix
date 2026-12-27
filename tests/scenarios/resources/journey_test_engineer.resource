*** Settings ***
Documentation       The steps of the journey of the test engineer.
Resource            journey.resource

*** Variables ***
@{THE_TEST}         --kind    Verifies    --from    TC_OFF_ABOVE_LIMIT    --to    WH-REQ-1
@{BOTH_NEEDS}       --scope    WH-NEED-1    --scope    WH-NEED-2
@{REQUIREMENTS}     WH-REQ-1    WH-REQ-2    WH-REQ-3
&{TEST_OF}          WH-REQ-1=TC_OFF_ABOVE_LIMIT
...                 WH-REQ-2=TC_OFF_WITHOUT_TEMPERATURE
...                 WH-REQ-3=TC_ON_WHEN_COLD

*** Keywords ***
the code follows the lowered limit, and only the test engineer has a review left
    The case after the code followed
    Affirm and commit    software maintainer    The code follows the limit.    --kind    Implements
    The links that wait should be    ${LINK_FROM_TEST}

the test engineer looks at the changed test and affirms that it verifies the requirement
    Affirmatrix    edge    show    @{THE_TEST}    --verbose
    Show the output
    Exit Status Should Be    0
    Should Contain    ${RESULT.stdout}    heater_is_on(86, 95)
    Affirm and commit    test engineer    The test uses 86 °C, above the new limit.    @{THE_TEST}

affirmatrix asks for no more review
    No link should wait for a review

the test engineer brings in the test run from before the change
    ${proof}=    Ask for JSON    proof    check    @{BOTH_NEEDS}    --input    test-run=runs/2-limit-lowered
    Set Test Variable    ${PROOF}    ${proof}
    Set Test Variable    ${PROOF STATUS}    ${RESULT.rc}
    ${status}=    Ask for JSON    graph    status    --input    test-run=runs/2-limit-lowered
    Set Test Variable    ${EVIDENCE}    ${status}[evidence]

affirmatrix counts none of its results, and names every requirement as open
    Should Be Equal As Integers    ${PROOF STATUS}    1
    Should Be Equal As Integers    ${EVIDENCE}[current]    0
    Should Be Equal As Integers    ${EVIDENCE}[stale]    3
    ${stale}=    Evaluate    sorted(name.rsplit('/', 1)[1] for name in $PROOF['staleOutcomes'])
    ${tests}=    Evaluate    sorted($TEST_OF.values())
    Lists Should Be Equal    ${stale}    ${tests}
    Lists Should Be Equal    ${PROOF}[coverageGaps]    ${REQUIREMENTS}    ignore_order=True

the test engineer brings in a test run of the changed code
    [Documentation]    No command lists which result belongs to which test. A proof does,
    ...    so the step also makes one outside the case and reads it.
    ${proof}=    Ask for JSON    proof    check    @{BOTH_NEEDS}    --input    test-run=runs/3-code-follows
    Set Test Variable    ${PROOF}    ${proof}
    Set Test Variable    ${PROOF STATUS}    ${RESULT.rc}
    Affirmatrix    proof    generate    @{BOTH_NEEDS}    --input    test-run=runs/3-code-follows
    ...    --output-dir    look
    Exit Status Should Be    0
    ${snapshot}=    Evaluate    re.search(r'^snapshot: (\\S+)', $RESULT.stdout, re.M)[1]    modules=re
    ${report}=    Ask for JSON    proof    show    look/proofs/${snapshot}
    Set Test Variable    ${MATCHED}    ${report}[requirements]

affirmatrix matches each result with its test, without a list kept by hand
    [Documentation]    Neither the run nor the configuration names a test case. The run
    ...    names test functions, and the documentation of each test case names its function.
    FOR    ${requirement}    IN    @{MATCHED}
        ${found}=    Evaluate
        ...    [(o['id'].rsplit('/', 1)[1], o['result']) for o in $requirement['outcomes']]
        ${expected}=    Evaluate
        ...    [($TEST_OF[$requirement['id']], 'passed')] if $requirement['id'] in $TEST_OF else []
        Should Be Equal    ${found}    ${expected}    msg=Results of ${requirement}[id]
    END
    ${names}=    Evaluate    sorted(r['id'] for r in $MATCHED if r['outcomes'])
    Lists Should Be Equal    ${names}    ${REQUIREMENTS}
    FOR    ${file}    IN    case/affirmatrix.yaml    runs/3-code-follows/twister.json
        ${text}=    Get File    ${WORKSPACE}${/}${file}
        Should Not Contain    ${text}    TC_
    END

affirmatrix names no requirement as open
    Should Be Equal As Integers    ${PROOF STATUS}    0
    Should Be Empty    ${PROOF}[coverageGaps]
    Should Be Equal    ${PROOF}[blocked]    ${False}
