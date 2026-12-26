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
