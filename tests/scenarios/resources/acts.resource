*** Settings ***
Documentation       Act keywords. One keyword is one act of one persona. The persona names
...                 are the names of the manual. Each persona works as itself: its own git
...                 identity for each commit, and its own role for each affirmation.
Resource            cli.resource

*** Variables ***
${FIXTURE_STORE}    ${REPOSITORY}${/}tests${/}fixtures${/}would_be_store
${SCRATCH}          ${OUTPUT DIR}${/}scratch

*** Keywords ***
# ---- one scratch project for each scenario ---------------------------------

A project with its sources exists
    [Documentation]    The state before the scenario. The sources are a copy of the would-be
    ...    store. Its content directory is a git repository of its own, the source
    ...    repository. The case directory is a git repository that holds no case yet.
    Create Directory    ${SCRATCH}
    ${project}=    Evaluate    tempfile.mkdtemp(prefix='sc-', dir=$SCRATCH)    modules=tempfile
    Set Test Variable    ${PROJECT}    ${project}
    Set Test Variable    ${SOURCES}    ${project}${/}store${/}content
    Set Test Variable    ${CASE}       ${project}${/}case
    Copy Directory    ${FIXTURE_STORE}    ${project}${/}store
    ${configuration}=    Catenate    SEPARATOR=\n
    ...    case: ./case
    ...    roles: [safety manager, requirements engineer, software engineer, software maintainer, test engineer]
    ...    repositories:
    ...    ${SPACE}${SPACE}store/content: ./store/content
    ...    producer:
    ...    ${SPACE}${SPACE}root: ./store
    ...    ${EMPTY}
    Create File    ${project}${/}affirmatrix.yaml    ${configuration}
    Git    ${SOURCES}    software engineer    init    --quiet
    Commit All    ${SOURCES}    software engineer    The first state of the sources
    Create Directory    ${CASE}
    Git    ${CASE}    safety manager    init    --quiet

Remove the scratch project
    Remove Directory    ${PROJECT}    recursive=True

# ---- the safety manager ------------------------------------------------------

The safety manager creates the case
    Case Init
    Exit Status Should Be    0
    Commit All    ${CASE}    safety manager    Lay out the case

The safety manager syncs the records into the case
    Case Sync
    Exit Status Should Be    0
    Commit All    ${CASE}    safety manager    Sync the records

The safety manager sees that the case is ready
    Case Check
    Exit Status Should Be    0
    Output Should Contain    missing schemas: (none)
    Output Should Contain    producer readable: True

# ---- the reviewers: one act affirms one kind of link ----------------------------

The requirements engineer affirms the refinements
    [Arguments]    ${reason}=The refinements were reviewed
    Edge Affirm    Refines    requirements engineer    ${reason}
    Exit Status Should Be    0
    Commit All    ${CASE}    requirements engineer    Affirm the refinements

The software maintainer affirms the implementations
    [Arguments]    ${reason}=The implementations were reviewed
    Edge Affirm    Implements    software maintainer    ${reason}
    Exit Status Should Be    0
    Commit All    ${CASE}    software maintainer    Affirm the implementations

The test engineer affirms the verifications
    [Arguments]    ${reason}=The test specifications were reviewed
    Edge Affirm    Verifies    test engineer    ${reason}
    Exit Status Should Be    0
    Commit All    ${CASE}    test engineer    Affirm the verifications

All three reviewers have affirmed their links
    The requirements engineer affirms the refinements
    The software maintainer affirms the implementations
    The test engineer affirms the verifications

# ---- the changes in the sources ------------------------------------------------------

A software engineer changes the implementation
    [Documentation]    Add one line to the body of the function that implements SEG-SREQ-029.
    Append To File    ${SOURCES}${/}implementation${/}affirmatrix.taxonomy.node_kinds.body.txt
    ...    ${SPACE}${SPACE}${SPACE}${SPACE}# a changed body\n
    Commit All    ${SOURCES}    software engineer    Change the body of node_kinds

A requirements engineer changes a requirement
    [Documentation]    Replace the statement of SEG-SREQ-029.
    Create File    ${SOURCES}${/}requirement${/}SEG-SREQ-029.txt    The changed statement of the requirement.\n
    Commit All    ${SOURCES}    requirements engineer    Change the statement of SEG-SREQ-029

The requirements engineer syncs the case
    Case Sync
    Exit Status Should Be    0
    Commit All    ${CASE}    requirements engineer    Sync the changed sources

# ---- what a persona sees ---------------------------------------------------------------

Every link of kind ${kind} below ${node} should be recorded by ${persona}
    [Documentation]    Read the history of the links of one subtree. The history read costs
    ...    time for each link, so a scenario names a subtree, not the whole graph.
    ${data}=    Edge Show As Json    --kind    ${kind}    --below    ${node}
    Should Not Be Empty    ${data}[edges]
    FOR    ${edge}    IN    @{data}[edges]
        ${recorded}=    Set Variable    ${edge}[recordedInCaseHistory]
        Should Be Equal    ${recorded}[status]    found
        Should Be Equal    ${recorded}[committer][name]    ${{$persona.title()}}
        Should Be Equal    ${recorded}[signature]    none
    END

The graph should have no link to review
    Graph Status
    Exit Status Should Be    0
    Output Should Not Contain    (pending)
    Output Should Not Contain    Suspect
    Output Should Not Contain    Outdated
    Output Should Not Contain    (broken)
