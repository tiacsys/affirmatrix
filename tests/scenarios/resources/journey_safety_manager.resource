*** Settings ***
Documentation       The steps of the journey of the safety manager.
Resource            journey.resource

*** Variables ***
@{NEED_SCOPE}       --scope    WH-NEED-1    --input    test-run=runs/1-start
# The six links below the need that the water never boils over.
@{LINKS_BELOW}      ${REFINEMENT}
...                 WH-REQ-2 Refines WH-NEED-1
...                 ${LINK_FROM_CODE}
...                 IMPL-temperature_is_valid Implements WH-REQ-2
...                 ${LINK_FROM_TEST}
...                 TC_OFF_WITHOUT_TEMPERATURE Verifies WH-REQ-2

*** Keywords ***
the project of the water heater, without a case
    [Documentation]    The folder of the case holds its configuration and no record yet.
    A new workspace in state 1-start
    Directory Should Not Exist    ${CASE}${/}nodes

the safety manager starts a case and brings the project into it
    Start the case

affirmatrix reports that the case is consistent
    ${report}=    Ask for JSON    graph    check
    Exit Status Should Be    0
    ${nodes}=    Evaluate    {'Implementation': 2, 'Requirement': 5, 'TestSpecification': 3}
    ${edges}=    Evaluate    {'Implements': 3, 'Refines': 3, 'Verifies': 3}
    Should Be Equal    ${report}[checked][kind]    case
    Should Be Equal    ${report}[nodesByKind]    ${nodes}
    Should Be Equal    ${report}[edgesByKind]    ${edges}

affirmatrix names nine links, none of them reviewed
    The links that wait should be    @{ALL_LINKS}
    Length Should Be    ${ALL_LINKS}    9
    ${states}=    Link states
    FOR    ${state}    IN    @{states.values()}
        Should Be Equal    ${state}    pending
    END
    ${reviews}=    Reviews in the case
    Should Be Empty    ${reviews}

the safety manager asks what blocks a proof that the water never boils over
    ${blockers}=    Ask for JSON    proof    check    @{NEED_SCOPE}
    Exit Status Should Be    1
    Set Test Variable    ${BLOCKERS}    ${blockers}

affirmatrix names every link and every requirement below this need that is still open
    ${links}=    Named links    ${BLOCKERS}[unreadyEdges]
    Lists Should Be Equal    ${links}    ${LINKS_BELOW}    ignore_order=True
    ${requirements}=    Create List    WH-REQ-1    WH-REQ-2
    Lists Should Be Equal    ${BLOCKERS}[coverageGaps]    ${requirements}    ignore_order=True

the requirements engineer, the software maintainer and the test engineer affirm their links
    Each reviewer affirms the links of their kind

affirmatrix shows who affirmed each link, and when
    ${data}=    Ask for JSON    edge    show
    ${links}=    Named links    ${data}[edges]
    Lists Should Be Equal    ${links}    ${ALL_LINKS}    ignore_order=True
    FOR    ${edge}    IN    @{data}[edges]
        ${recorded}=    Set Variable    ${edge}[recordedInCaseHistory]
        Should Be Equal    ${recorded}[status]    found
        Should Be Equal    ${recorded}[committer][name]    ${{$REVIEWER_OF[$edge['kind']].title()}}
        ${date}=    Git    ${CASE}    safety manager    show    --no-patch    --format\=%cI
        ...    ${recorded}[commit]
        Should Be Equal    ${recorded}[committer][date]    ${date.strip()}
    END

affirmatrix names nothing that still blocks the proof
    ${blockers}=    Ask for JSON    proof    check    @{NEED_SCOPE}
    Exit Status Should Be    0
    Should Be Equal    ${blockers}[blocked]    ${False}
    Should Be Empty    ${blockers}[unreadyEdges]
    Should Be Empty    ${blockers}[coverageGaps]
    Should Be Empty    ${blockers}[diagnostics]

the safety manager makes the proof and verifies it
    Affirmatrix    proof    generate    @{NEED_SCOPE}
    Show the output
    Exit Status Should Be    0
    ${snapshot}=    Evaluate    re.search(r'^snapshot: (\\S+)', $RESULT.stdout, re.M)[1]    modules=re
    Set Test Variable    ${PACKAGE}    ${snapshot}
    Commit All    ${CASE}    safety manager    Make the proof
    ${checks}=    Proof verification    ${PACKAGE}    --input    test-run=runs/1-start    --affirmations
    Set Test Variable    ${CHECKS}    ${checks}
    Set Test Variable    ${VERIFIED}    ${RESULT.rc}

affirmatrix confirms the proof
    Should Be Equal As Integers    ${VERIFIED}    0
    The statuses of the checks should be    ${CHECKS}
    ...    root=passed    identity=passed    agreement=passed    unblocked=passed
    ...    affirmations=passed    bundle-digests=passed    design-guard=passed
    ...    rebuilt-evidence=passed    snapshot-id=passed    sibling-digests=not made

the safety manager looks at the history of the case
    ${history}=    Git    ${CASE}    safety manager    log    --reverse    --format\=%an: %s
    Log    ${history}
    Set Test Variable    ${HISTORY}    ${history}

they see who made each change
    ${changes}=    Split To Lines    ${HISTORY}
    ${expected}=    Create List
    ...    Safety Manager: Start the case
    ...    Safety Manager: Read the project into the case
    ...    Requirements Engineer: Affirm as requirements engineer
    ...    Software Maintainer: Affirm as software maintainer
    ...    Test Engineer: Affirm as test engineer
    ...    Safety Manager: Make the proof
    Lists Should Be Equal    ${changes}    ${expected}
