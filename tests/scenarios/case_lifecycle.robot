*** Settings ***
Documentation       Scenarios for the life of a safety case. Safety manager, requirements
...                 engineer, software engineer, software maintainer and test engineer act
...                 in turn on one case. Each scenario runs on a scratch project of its own.
Resource            resources/acts.resource
Test Setup          A project with its sources exists
Test Teardown       Remove the scratch project

*** Variables ***
${SUBTREE}    SEG-SYS-009

*** Test Cases ***
A safety manager starts a case and finds it ready
    [Documentation]    A safety manager starts a case for a project that has sources.
    ...    The manager lays out the case and commits it. A check says that the case
    ...    is ready. The manager syncs the records of the sources into the case and
    ...    commits them. Every link is pending, so the graph status gives its
    ...    positive verdict and lists the links as pending. No link is active yet.
    ...
    ...    :test-id: SEG-SC-001
    ...    :verifies: SEG-US-001, SEG-US-002, SEG-US-004, SEG-UN-001, SEG-UN-002, SEG-UN-004, SEG-UN-011, SEG-UN-012
    [Tags]    SEG-SC-001    SEG-US-001    SEG-US-002    SEG-US-004
    ...    SEG-UN-001    SEG-UN-002    SEG-UN-004    SEG-UN-011    SEG-UN-012
    The safety manager creates the case
    The safety manager sees that the case is ready
    The safety manager syncs the records into the case
    Graph Status
    Exit Status Should Be    0
    Output Should Contain    (pending)
    Output Should Not Contain    (active)

The reviewers affirm their links and commit each act
    [Documentation]    The requirements engineer affirms the refinements, the software
    ...    maintainer affirms the implementations, and the test engineer affirms the
    ...    verifications. Each reviewer commits the act in the case, as itself.
    ...    Before the commit, the history reports the affirmation as not committed.
    ...    After the commit, the history names the reviewer as the committer of
    ...    each affirmation of that kind. At the end every link is active.
    ...
    ...    :test-id: SEG-SC-002
    ...    :verifies: SEG-US-010, SEG-US-013, SEG-US-015, SEG-US-016, SEG-US-022, SEG-US-025, SEG-US-037, SEG-US-039, SEG-UN-031, SEG-UN-037, SEG-UN-038, SEG-UN-039, SEG-UN-040, SEG-UN-047, SEG-UN-048, SEG-UN-049, SEG-UN-064, SEG-UN-073
    [Tags]    SEG-SC-002    SEG-US-010    SEG-US-013    SEG-US-015    SEG-US-016
    ...    SEG-US-022    SEG-US-025    SEG-US-037    SEG-US-039
    ...    SEG-UN-031    SEG-UN-037    SEG-UN-038    SEG-UN-039    SEG-UN-040
    ...    SEG-UN-047    SEG-UN-048    SEG-UN-049    SEG-UN-064    SEG-UN-073
    Given the safety manager has synced the records
    Edge Affirm    Refines    requirements engineer    The refinements were reviewed
    Exit Status Should Be    0
    ${before}=    Edge Show As Json    --kind    Refines    --below    ${SUBTREE}
    Should Be Equal    ${before}[edges][0][recordedInCaseHistory][status]    notCommitted
    Commit All    ${CASE}    requirements engineer    Affirm the refinements
    Every link of kind Refines below ${SUBTREE} should be recorded by requirements engineer
    The software maintainer affirms the implementations
    Every link of kind Implements below ${SUBTREE} should be recorded by software maintainer
    The test engineer affirms the verifications
    Every link of kind Verifies below ${SUBTREE} should be recorded by test engineer
    The graph should have no link to review

A changed requirement and changed code make links suspect, and the reviewers affirm again
    [Documentation]    All links are affirmed. A software engineer changes the body of
    ...    the function that implements SEG-SREQ-029. A requirements engineer
    ...    changes the statement of SEG-SREQ-029. The requirements engineer syncs the
    ...    case. The graph status gives its negative verdict. The refinement, the
    ...    implementations and the verification of SEG-SREQ-029 are suspect. The
    ...    reviewer sees the old and the new statement as removed and added lines.
    ...    The requirements engineer, the software maintainer and the test engineer
    ...    affirm again and commit. The links are active again.
    ...
    ...    :test-id: SEG-SC-003
    ...    :verifies: SEG-US-004, SEG-US-005, SEG-US-017, SEG-US-018, SEG-US-020, SEG-US-024, SEG-US-038, SEG-US-040, SEG-UN-012, SEG-UN-014, SEG-UN-055, SEG-UN-056, SEG-UN-057, SEG-UN-058, SEG-UN-060, SEG-UN-069, SEG-UN-070, SEG-UN-072, SEG-UN-076
    [Tags]    SEG-SC-003    SEG-US-004    SEG-US-005    SEG-US-017    SEG-US-018
    ...    SEG-US-020    SEG-US-024    SEG-US-038    SEG-US-040
    ...    SEG-UN-012    SEG-UN-014    SEG-UN-055    SEG-UN-056    SEG-UN-057
    ...    SEG-UN-058    SEG-UN-060    SEG-UN-069    SEG-UN-070    SEG-UN-072    SEG-UN-076
    Given the reviewers have affirmed their links
    A software engineer changes the implementation
    A requirements engineer changes a requirement
    The requirements engineer syncs the case
    Graph Status
    Exit Status Should Be    1
    Output Should Contain    SEG-SREQ-029 --[Refines]--> SEG-SYS-009 (doublyOutdated)
    Output Should Contain    affirmatrix.taxonomy.node_kinds --[Implements]--> SEG-SREQ-029 (directlyOutdated)
    Output Should Contain    SEG-TS-001 --[Verifies]--> SEG-SREQ-029 (directlyOutdated)
    Edge Show    --kind    Refines    --from    SEG-SREQ-029    --verbose
    Output Should Contain    from: changed since revision
    Output Should Contain    -The taxonomy provider shall declare exactly the node kinds and edge kinds
    Output Should Contain    +The changed statement of the requirement.
    Output Should Contain    (differing)
    Edge Show    --kind    Implements    --from    affirmatrix.taxonomy.node_kinds    --verbose
    Output Should Contain    bodyHash
    Output Should Contain    (differing)
    The requirements engineer affirms the refinements    The changed requirement was reviewed
    The software maintainer affirms the implementations    The changed body was reviewed
    The test engineer affirms the verifications    The verification of the changed requirement was reviewed
    The graph should have no link to review
    Every link of kind Verifies below ${SUBTREE} should be recorded by test engineer

*** Keywords ***
Given the safety manager has synced the records
    The safety manager creates the case
    The safety manager syncs the records into the case

Given the reviewers have affirmed their links
    Given the safety manager has synced the records
    All three reviewers have affirmed their links
