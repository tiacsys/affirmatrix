*** Settings ***
Documentation       The steps of the journey of the requirements engineer.
Resource            journey.resource

*** Variables ***
${REASON}               A heater that is off above 85 °C still meets the need.
@{THE_REFINEMENT}       --kind    Refines    --from    WH-REQ-1    --to    WH-NEED-1

*** Keywords ***
the case of the water heater, with every link affirmed
    The case of the first state, with every link affirmed

the requirements engineer lowers the limit from ${old} to ${new} in the documentation
    [Documentation]    The second state of the example is this change. The step checks that
    ...    the requirements document is the only file of the project that differs.
    Set Test Variable    ${OLD LIMIT}    ${old}
    Set Test Variable    ${NEW LIMIT}    ${new}
    Bring the example to state 2-limit-lowered
    ${changed}=    Git    ${HEATER}    requirements engineer    diff    --name-only    HEAD~1    HEAD
    Should Be Equal    ${changed.strip()}    doc/requirements.rst

brings the change into the case
    Read the project into the case    requirements engineer

affirmatrix asks for a review of three links
    The links that wait should be    ${REFINEMENT}    ${LINK_FROM_CODE}    ${LINK_FROM_TEST}

one of them is a refinement, which the requirements engineer has to review
    ${waiting}=    Links that wait for a review
    ${refinements}=    Evaluate    [link for link in $waiting if link.split()[1] == 'Refines']
    ${expected}=    Create List    ${REFINEMENT}
    Lists Should Be Equal    ${refinements}    ${expected}

the requirements engineer looks at that refinement
    Affirmatrix    edge    show    @{THE_REFINEMENT}    --verbose
    Show the output
    Exit Status Should Be    0
    Set Test Variable    ${SEEN}    ${RESULT.stdout}

affirmatrix shows the old limit and the new limit, and no other change
    ${changed}=    Changed lines of code or text    ${SEEN}    from
    Length Should Be    ${changed}    2    msg=The changed lines are not two: ${changed}
    Should Start With    ${changed}[0]    -
    Should Contain    ${changed}[0]    ${OLD LIMIT}
    Should Start With    ${changed}[1]    +
    Should Contain    ${changed}[1]    ${NEW LIMIT}
    # The other end of the link, the need, is as it was.
    Should Match Regexp    ${SEEN}    (?m)^\\s+to: unchanged since revision

the requirements engineer affirms that the refinement still holds, with a reason
    [Documentation]    Keeps the hashes of the two texts as they are before the act, and
    ...    the reviews the case holds before it.
    # Only the verbose report gives each hash in full.
    ${shown}=    Ask for JSON    edge    show    @{THE_REFINEMENT}    --verbose
    Set Test Variable    ${TEXTS BEFORE}    ${shown}[edges][0][comparison]
    ${reviews}=    Reviews in the case
    Set Test Variable    ${REVIEWS BEFORE}    ${reviews}
    Affirm and commit    requirements engineer    ${REASON}    @{THE_REFINEMENT}

affirmatrix records the role and the reason in the case, and shows who affirmed it
    [Documentation]    The role, the reason and the two texts, each as its hash, come from
    ...    the review that the case holds. The name comes from the commit of the case.
    ${reviews}=    Reviews in the case
    ${new}=    Evaluate    [review for review in $reviews if review not in $REVIEWS_BEFORE]
    Length Should Be    ${new}    1
    ${review}=    Set Variable    ${new}[0]
    Should End With    ${review}[seg:from]    /WH-REQ-1
    Should Be Equal    ${review}[seg:relation]    seg:Refines
    Should End With    ${review}[seg:to]    /WH-NEED-1
    Should Be Equal    ${review}[seg:affirmingRole]    requirements engineer
    Should Be Equal    ${review}[seg:reason]    ${REASON}
    # The texts of the review are the texts as they were when the engineer looked.
    Length Should Be    ${TEXTS BEFORE}    2
    FOR    ${text}    IN    @{TEXTS BEFORE}
        Should Be Equal    ${review}[seg:${text}[endpoint]ContentAnchors][seg:contentHash]
        ...    ${text}[current]
    END
    ${shown}=    Ask for JSON    edge    show    @{THE_REFINEMENT}
    ${recorded}=    Set Variable    ${shown}[edges][0][recordedInCaseHistory]
    Should Be Equal    ${recorded}[status]    found
    Should Be Equal    ${recorded}[committer][name]    Requirements Engineer
    ${head}=    Git    ${CASE}    requirements engineer    rev-parse    HEAD
    Should Be Equal    ${recorded}[commit]    ${head.strip()}

affirmatrix asks for no more review of the refinement
    [Documentation]    It is not among the links that wait. Its state stays
    ...    transitivelySuspect while the links below it wait.
    ${waiting}=    Links that wait for a review
    List Should Not Contain Value    ${waiting}    ${REFINEMENT}
    ${states}=    Link states
    Should Contain Any    ${states}[${REFINEMENT}]    active    transitivelySuspect

affirmatrix still asks for a review of the links from the code and from the test
    The links that wait should be    ${LINK_FROM_CODE}    ${LINK_FROM_TEST}

# ---- two people review at the same time ----------------------------------------------

a requirements engineer and a software maintainer who start from the same case
    [Documentation]    The case has the changed requirement. The refinement waits for the
    ...    requirements engineer, and the link from the code for the software maintainer.
    ...    Each works in a copy of the workspace, over one shared repository of the case.
    The case of the first state, with every link affirmed
    Bring the example to state 2-limit-lowered
    Read the project into the case    requirements engineer
    ${common}=    Reviews in the case
    Set Test Variable    ${COMMON REVIEWS}    ${common}
    ${shared}=    A new directory    shared-
    Git    ${shared}    safety manager    clone    --quiet    --bare    ${CASE}    case.git
    Git    ${CASE}    safety manager    remote    add    origin    ${shared}${/}case.git
    Git    ${CASE}    safety manager    fetch    --quiet    origin
    ${branch}=    Git    ${CASE}    safety manager    rev-parse    --abbrev-ref    HEAD
    Git    ${CASE}    safety manager    branch    --quiet    --set-upstream-to    origin/${branch.strip()}
    ${second}=    A new directory    journey-
    Copy Directory    ${WORKSPACE}    ${second}${/}workspace
    Set Test Variable    ${ENGINEER WORKSPACE}    ${WORKSPACE}
    Set Test Variable    ${MAINTAINER WORKSPACE}    ${second}${/}workspace

each of them affirms their own links
    Work in    ${ENGINEER WORKSPACE}
    Affirm and commit    requirements engineer    The need is still met.    @{THE_REFINEMENT}
    Work in    ${MAINTAINER WORKSPACE}
    Affirm and commit    software maintainer    The code is still correct.
    ...    --kind    Implements    --to    WH-REQ-1
    ${reviews}=    Reviews in the case
    Set Test Variable    ${MAINTAINER REVIEW}    ${reviews}[-1]

the requirements engineer publishes first
    Publish    ${ENGINEER WORKSPACE}    requirements engineer

the software maintainer puts their affirmation behind the published one
    [Documentation]    This is the line that affirmatrix prints for a case with a fork, and
    ...    that the manual gives.
    Work in    ${MAINTAINER WORKSPACE}
    Git    ${CASE}    software maintainer    fetch    --quiet
    ${output}=    Git    ${CASE}    software maintainer    rebase    \@{upstream}    --exec
    ...    '${AFFIRMATRIX}' case rechain --case . && git add --all && git commit --amend --no-edit
    Log    ${output}

no file of the case is in conflict
    [Documentation]    The rebase came to its end, nothing is left to commit, and the shared
    ...    repository accepts the result.
    ${left}=    Git    ${CASE}    software maintainer    status    --porcelain
    Should Be Empty    ${left}
    Publish    ${MAINTAINER WORKSPACE}    software maintainer

affirmatrix shows one line of affirmations, the later one behind the first
    ${report}=    Ask for JSON    case    check
    Exit Status Should Be    0
    ${reviews}=    Reviews in the case
    ${added}=    Evaluate    $reviews[len($COMMON_REVIEWS):]
    ${roles}=    Evaluate    [review['seg:affirmingRole'] for review in $added]
    ${expected}=    Create List    requirements engineer    software maintainer
    Lists Should Be Equal    ${roles}    ${expected}
    Should Be Equal    ${added}[1][seg:previousAct]    ${added}[0][act]
    Should Be Equal    ${report}[lastAct]    ${added}[1][act]
    Should Be Equal    ${added}[1][seg:edgeHash]    ${MAINTAINER REVIEW}[seg:edgeHash]
    Should Not Be Equal    ${added}[1][act]    ${MAINTAINER REVIEW}[act]

affirmatrix still names who affirmed each link, and when
    ${refinement}=    The history of the link    @{THE_REFINEMENT}
    Should Be Equal    ${refinement}[author][name]    Requirements Engineer
    ${implementation}=    The history of the link
    ...    --kind    Implements    --from    IMPL-heater_is_on    --to    WH-REQ-1
    Should Be Equal    ${implementation}[author][name]    Software Maintainer
    ${dates}=    Git    ${CASE}    software maintainer    log    -2    --format\=%aI
    ${expected}=    Create List    ${implementation}[author][date]    ${refinement}[author][date]
    Lists Should Be Equal    ${dates.split()}    ${expected}

a case in which one requirement has changed since its affirmation
    [Documentation]    Every link is affirmed. Then the limit in one requirement changes, and
    ...    the case has the change. Nobody has affirmed the links of this requirement again.
    The case of the first state, with every link affirmed
    Bring the example to state 2-limit-lowered
    Read the project into the case    requirements engineer

the requirements engineer asks for the tree of the links that need an affirmation
    Affirmatrix    edge    show    --tree    --needs-affirmation
    Show the output
    Exit Status Should Be    0

affirmatrix shows only the branches that lead to these links, and names the changed requirement
    [Documentation]    The other need, the other requirements and their links are not in the
    ...    tree. The step looks at the identifiers, the state and the changed end of each line.
    ${lines}=    Evaluate    $RESULT.stdout.splitlines()
    ${items}=    Evaluate    [re.sub('^[^A-Z]*', '', line).split()[0] for line in $lines[:-1]]    modules=re
    ${expected}=    Create List    WH-NEED-1    WH-REQ-1    IMPL-heater_is_on    TC_OFF_ABOVE_LIMIT
    Lists Should Be Equal    ${items}    ${expected}
    FOR    ${line}    IN    @{lines}[1:-1]
        Should Match Regexp    ${line}    \\((directly|doubly)Outdated, changed: WH-REQ-1\\)$
    END
    Should Be Equal    ${lines}[-1]    3 links, 3 need an affirmation

the requirements engineer looks at one of these links
    Affirmatrix    edge    show    @{THE_REFINEMENT}
    Show the output
    Exit Status Should Be    0

affirmatrix shows in which role and for which reason it was last affirmed
    [Documentation]    The role and the reason come from the last review of the link that the
    ...    case holds.
    ${reviews}=    Reviews in the case
    ${of the link}=    Evaluate
    ...    [one for one in $reviews if one['seg:from'].endswith('/WH-REQ-1') and one['seg:to'].endswith('/WH-NEED-1')]
    ${last}=    Set Variable    ${of the link}[-1]
    Should Be Equal    ${last}[seg:affirmingRole]    requirements engineer
    ${line}=    Set Variable    affirmed, as ${last}[seg:affirmingRole]: ${last}[seg:reason]
    ${lines}=    Evaluate    [line.strip() for line in $RESULT.stdout.splitlines()]
    Should Be Equal    ${lines}[1]    ${line}

Work in
    [Documentation]    The next steps of a journey are done in this workspace.
    [Arguments]    ${workspace}
    Set Test Variable    ${WORKSPACE}    ${workspace}
    Set Test Variable    ${CASE}    ${workspace}${/}case
    Set Test Variable    ${HEATER}    ${workspace}${/}water-heater

Publish
    [Arguments]    ${workspace}    ${persona}
    ${branch}=    Git    ${workspace}${/}case    ${persona}    rev-parse    --abbrev-ref    HEAD
    Git    ${workspace}${/}case    ${persona}    push    --quiet    origin    ${branch.strip()}

The history of the link
    [Arguments]    @{selection}
    ${data}=    Ask for JSON    edge    show    @{selection}
    Exit Status Should Be    0
    Length Should Be    ${data}[edges]    1
    RETURN    ${data}[edges][0][recordedInCaseHistory]
