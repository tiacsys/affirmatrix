*** Settings ***
Documentation       The steps of the journey of the safety manager.
Resource            journey.resource

*** Variables ***
${TWO DOCUMENTS}     ${REPOSITORY}${/}tests${/}scenarios${/}two-documents
${OLD_CASE}          ${REPOSITORY}${/}tests${/}fixtures${/}old_case${/}history.stream
${PROJECT RULES}     ${REPOSITORY}${/}tests${/}scenarios${/}project-rules${/}verdict.lp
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
    ${checks}=    Proof verification    ${PACKAGE}    --input    test-run=runs/1-start
    ...    --input    docs-build=generated    --affirmations
    Set Test Variable    ${CHECKS}    ${checks}
    Set Test Variable    ${VERIFIED}    ${RESULT.rc}

affirmatrix confirms the proof
    Should Be Equal As Integers    ${VERIFIED}    0
    The statuses of the checks should be    ${CHECKS}
    ...    root=passed    identity=passed    agreement=passed    unblocked=passed
    ...    affirmations=passed    build-digests=passed    bundle-digests=passed    design-guard=passed
    ...    rebuilt-evidence=passed    snapshot-id=passed    sibling-digests=passed
    ...    expected-digest=not made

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

# ---- requirements from two documents -----------------------------------------------

the needs of the water heater in one document, and its requirements in another
    [Documentation]    Each document is a Sphinx project of its own. The one with the
    ...    requirements gets the needs of the other one as external needs.
    A new workspace in state 1-start
    Remove Directory    ${HEATER}${/}doc    recursive=True
    Remove Directory    ${WORKSPACE}${/}generated    recursive=True
    FOR    ${document}    IN    needs    requirements
        Copy Directory    ${TWO DOCUMENTS}${/}${document}    ${HEATER}${/}doc${/}${document}
    END
    Commit All    ${HEATER}    safety manager    Put needs and requirements in two documents
    FOR    ${document}    IN    needs    requirements
        Build the document    ${document}
    END
    ${revision}=    Git    ${HEATER}    safety manager    rev-parse    HEAD
    Create File    ${WORKSPACE}${/}generated${/}water-heater.sha    ${revision}
    Create File    ${WORKSPACE}${/}generated${/}water-heater.dirty
    Copy Files    ${TWO DOCUMENTS}${/}affirmatrix.yaml
    ...    ${TWO DOCUMENTS}${/}affirmatrix.local.yaml    ${CASE}

Build the document
    [Arguments]    ${document}
    ${result}=    Run Process    ${{sys.executable}}    -m    sphinx    -q    -b    needs
    ...    -d    ${WORKSPACE}${/}doctrees${/}${document}
    ...    ${HEATER}${/}doc${/}${document}    ${WORKSPACE}${/}generated${/}${document}
    ...    timeout=${COMMAND_LIMIT}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}

the safety manager brings both documents into the case
    Start the case

affirmatrix shows the links from the requirements to the needs
    ${data}=    Ask for JSON    edge    show
    Exit Status Should Be    0
    ${links}=    Named links    ${data}[edges]
    ${expected}=    Create List    ${REFINEMENT}    WH-REQ-2 Refines WH-NEED-1
    ...    WH-REQ-3 Refines WH-NEED-2
    Lists Should Be Equal    ${links}    ${expected}    ignore_order=True

affirmatrix calls no link broken
    ${states}=    Link states
    Length Should Be    ${states}    3
    FOR    ${state}    IN    @{states.values()}
        Should Be Equal    ${state}    pending
    END

# ---- an old documentation build ----------------------------------------------------

the limit is lowered to 85 °C, and the documentation build is from before this change
    [Documentation]    The project has the commit that lowers the limit. The folder of the
    ...    documentation build still holds the build from the commit before.
    The case of the first state, with every link affirmed
    ${old}=    Git    ${HEATER}    safety manager    rev-parse    HEAD
    Copy Directory    ${WORKSPACE}${/}generated    ${WORKSPACE}${/}old-build
    Bring the example to state 2-limit-lowered
    Remove Directory    ${WORKSPACE}${/}generated    recursive=True
    Move Directory    ${WORKSPACE}${/}old-build    ${WORKSPACE}${/}generated
    ${new}=    Git    ${HEATER}    safety manager    rev-parse    HEAD
    Should Not Be Equal    ${old}    ${new}
    Set Test Variable    ${OF THE BUILD}    ${old}
    Set Test Variable    ${OF THE PROJECT}    ${new}
    ${before}=    Files below    ${CASE}
    Set Test Variable    ${BEFORE}    ${before}

the safety manager brings the documentation build into the case
    Affirmatrix    case    sync
    Show the output

affirmatrix refuses it, and names the revision of the build and the current revision
    Exit Status Should Be    2
    Should Contain    ${RESULT.stdout}${RESULT.stderr}    ${OF THE BUILD}
    Should Contain    ${RESULT.stdout}${RESULT.stderr}    ${OF THE PROJECT}

affirmatrix leaves the case as it was
    ${after}=    Files below    ${CASE}
    Files should be the same    ${BEFORE}    ${after}

the safety manager decides to use the old build all the same
    Affirmatrix    case    sync    --accept-build    docs-build
    Show the output
    Exit Status Should Be    0

affirmatrix records the old limit, and the revision of the build beside it
    ${node}=    Ask for JSON    node    show    WH-REQ-1    --accept-build    docs-build
    Exit Status Should Be    0
    ${hash}=    Set Variable    ${node}[hashes][0]
    Should Contain    ${hash}[content]    90
    Should Be Equal    ${hash}[recordedRevision]    ${OF THE BUILD}

a case in the old format, with every link affirmed by its reviewer
    [Documentation]    An earlier version of affirmatrix wrote this case. Its history comes from a file.
    ...    The project is there too, and the configuration waits outside the case.
    A new workspace in state 1-start
    Move Directory    ${CASE}    ${WORKSPACE}${/}configuration
    Create Directory    ${CASE}
    Git    ${CASE}    safety manager    init    --quiet    --initial-branch    case
    Git    ${CASE}    safety manager    config    user.name    Safety Manager
    Git    ${CASE}    safety manager    config    user.email    safety.manager@example.org
    Make a branch from    ${OLD_CASE}
    Git    ${CASE}    safety manager    reset    --quiet    --hard    case
    ${old}=    Git    ${CASE}    safety manager    log    --format\=%an, %aI: %s    case
    Set Test Variable    ${OLD_HISTORY}    ${old}
    File Should Exist    ${CASE}${/}events${/}review_events.jsonld
    Affirmatrix    graph    check
    Exit Status Should Be    2
    Should Contain    ${RESULT.stdout}${RESULT.stderr}    affirmatrix case upgrade

the safety manager upgrades the case
    [Documentation]    affirmatrix writes a file. The safety manager makes a branch from it, adds the
    ...    configuration and reads the project into the case.
    ${file}=    Set Variable    ${WORKSPACE}${/}upgraded.stream
    Affirmatrix    case    upgrade    --output    ${file}    --namespace    https://example.org/water-heater/
    Show the output
    Exit Status Should Be    0
    Make a branch from    ${file}
    Git    ${CASE}    safety manager    switch    --quiet    case-upgraded
    Copy Files    ${WORKSPACE}${/}configuration${/}*.yaml    ${CASE}
    Affirmatrix    case    init
    Append To File    ${CASE}${/}affirmatrix.yaml    \nverdict-rules: rules/verdict.lp\n
    Exit Status Should Be    0
    Commit All    ${CASE}    safety manager    Add the configuration
    Read the project into the case    safety manager

Make a branch from
    [Documentation]    Git reads a history from a file, and makes its branch.
    [Arguments]    ${file}
    ${result}=    Run Process    git    fast-import    --quiet    cwd=${CASE}    stdin=${file}
    ...    timeout=${COMMAND_LIMIT}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}

affirmatrix still names who affirmed each link, and when
    [Documentation]    The person and the date are the ones that the old history has.
    ${data}=    Ask for JSON    edge    show
    ${links}=    Named links    ${data}[edges]
    Lists Should Be Equal    ${links}    ${ALL_LINKS}    ignore_order=True
    &{dates}=    Create Dictionary    Refines=2026-09-02T10:00:00+02:00
    ...    Implements=2026-09-03T11:00:00+02:00    Verifies=2026-09-04T12:00:00+02:00
    FOR    ${edge}    IN    @{data}[edges]
        ${recorded}=    Set Variable    ${edge}[recordedInCaseHistory]
        Should Be Equal    ${recorded}[status]    found
        Should Be Equal    ${recorded}[author][name]    ${{$REVIEWER_OF[$edge['kind']].title()}}
        Should Be Equal    ${recorded}[author][date]    ${dates}[${edge}[kind]]
        Should Be Equal    ${recorded}[committer][name]    Safety Manager
        Should Contain    ${OLD_HISTORY}
        ...    ${recorded}[author][name], ${recorded}[author][date]: ${recorded}[subject]
    END

affirmatrix asks for no new review
    No link should wait for a review
    ${states}=    Link states
    Length Should Be    ${states}    9
    FOR    ${state}    IN    @{states.values()}
        Should Be Equal    ${state}    active
    END

# ---- the rules of the project ------------------------------------------------------

a case with an open test failure, which the starter rules block
    [Documentation]    Every link is affirmed. In the run, the test of the limit failed.
    The case of the first state, with every link affirmed
    ${run}=    Set Variable    ${WORKSPACE}${/}runs${/}1-start${/}twister.json
    ${results}=    Get File    ${run}
    ${results}=    Evaluate    json.loads($results)    modules=json
    ${failed}=    Evaluate
    ...    [case for suite in $results['testsuites'] for case in suite['testcases'] if case['identifier'].endswith('.off_above_limit')]
    Length Should Be    ${failed}    1
    Set To Dictionary    ${failed}[0]    status=failed
    ${results}=    Evaluate    json.dumps($results)    modules=json
    Create File    ${run}    ${results}
    ${report}=    Ask for JSON    proof    check    @{NEED_SCOPE}
    Exit Status Should Be    1
    Length Should Be    ${report}[unwaivedOutcomes]    1
    Set Test Variable    ${FAILURE}    ${report}[unwaivedOutcomes][0]

the safety manager gives the project its own rules, in which this failure is only a note
    Copy File    ${PROJECT RULES}    ${CASE}${/}rules${/}verdict.lp
    Commit All    ${CASE}    safety manager    Use the rules of the project

affirmatrix does not block the proof, and shows the failure as a note
    ${report}=    Ask for JSON    proof    check    @{NEED_SCOPE}
    Exit Status Should Be    0
    Should Be Equal    ${report}[blocked]    ${False}
    Length Should Be    ${report}[diagnostics]    1
    ${note}=    Set Variable    ${report}[diagnostics][0]
    Should Be Equal    ${note}[severity]    info
    Should Be Equal    ${note}[condition]    the team has an open test failure
    Should Be Equal    ${note}[subject]    ${FAILURE}

the proof names the rules that were used
    [Documentation]    The proof says whose rules they are, holds a copy of them, and is
    ...    confirmed with them.
    the safety manager makes the proof and verifies it
    affirmatrix confirms the proof
    ${report}=    Ask for JSON    proof    show    ${PACKAGE}
    ${rules}=    Evaluate    {one['file']: one['source'] for one in $report['rules']}
    Should Be Equal    ${rules}[verdict.lp]    case
    ${used}=    Get Binary File    ${PROJECT RULES}
    ${kept}=    Get Binary File    ${CASE}${/}proofs${/}${PACKAGE}${/}verdict.lp
    Should Be Equal    ${kept}    ${used}

the safety manager removes the rule that says what blocks
    ${rules}=    Get File    ${CASE}${/}rules${/}verdict.lp
    ${shorter}=    Evaluate    re.sub(r'(?m)^blocks\\(.*\\n', '', $rules)    modules=re
    Should Not Be Equal    ${shorter}    ${rules}
    Create File    ${CASE}${/}rules${/}verdict.lp    ${shorter}
    Commit All    ${CASE}    safety manager    Remove a rule

affirmatrix refuses the rules and names what is missing
    Affirmatrix    proof    check    @{NEED_SCOPE}
    Show the output
    Exit Status Should Be    2
    Should Contain    ${RESULT.stdout}${RESULT.stderr}    blocks
    Should Not Contain    ${RESULT.stdout}${RESULT.stderr}    blocked:
