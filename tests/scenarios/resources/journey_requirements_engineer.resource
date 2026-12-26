*** Settings ***
Documentation       The steps of the journey of the requirements engineer. The workspace
...                 is the water-heater example, set up by its own script. The case is a
...                 git repository, so the tool can show what a text was before.
Library             Collections
Resource            cli.resource

*** Variables ***
${EXAMPLE_SCRIPT}       ${REPOSITORY}${/}examples${/}water-heater${/}workspace.py
${SCRATCH}              ${OUTPUT DIR}${/}scratch
${REASON}               A heater that is off above 85 °C still meets the need.

# The links of the change, each as: from, kind, to.
${REFINEMENT}           WH-REQ-1 Refines WH-NEED-1
${LINK_FROM_CODE}       IMPL-heater_is_on Implements WH-REQ-1
${LINK_FROM_TEST}       TC_OFF_ABOVE_LIMIT Verifies WH-REQ-1
@{THE_REFINEMENT}       --kind    Refines    --from    WH-REQ-1    --to    WH-NEED-1

*** Keywords ***
# ---- given ------------------------------------------------------------------------

the case of the water heater, with every link affirmed
    [Documentation]    The example in its first state. Each persona affirms the links of
    ...    its own kind and commits the case as itself.
    Create Directory    ${SCRATCH}
    ${workspace}=    Evaluate    tempfile.mkdtemp(prefix='journey-', dir=$SCRATCH)    modules=tempfile
    Set Test Variable    ${PROJECT}    ${workspace}
    Set Test Variable    ${CASE}    ${workspace}${/}case
    Bring the example to state 1-start
    Create Directory    ${CASE}
    Git    ${CASE}    safety manager    init    --quiet
    Case Init
    Exit Status Should Be    0
    Case Sync
    Exit Status Should Be    0
    Commit All    ${CASE}    safety manager    Read the project into the case
    Affirm all links of one kind    Refines    requirements engineer
    Affirm all links of one kind    Implements    software maintainer
    Affirm all links of one kind    Verifies    test engineer
    ${waiting}=    Links that wait for a review
    Should Be Empty    ${waiting}
    ${all}=    Edge Show As Json
    Length Should Be    ${all}[edges]    9
    FOR    ${link}    IN    @{all}[edges]
        Should Be Equal    ${link}[state]    active
    END

# ---- when -------------------------------------------------------------------------

the requirements engineer lowers the limit from ${old} to ${new} in the documentation
    [Documentation]    The second state of the example is this change. The step checks that
    ...    the requirements document is the only file of the project that differs.
    Set Test Variable    ${OLD LIMIT}    ${old}
    Set Test Variable    ${NEW LIMIT}    ${new}
    Bring the example to state 2-limit-lowered
    ${changed}=    Git    ${PROJECT}${/}water-heater    requirements engineer
    ...    diff    --name-only    HEAD~1    HEAD
    Should Be Equal    ${changed.strip()}    doc/requirements.rst

brings the change into the case
    Case Sync
    Show the output
    Exit Status Should Be    0
    Commit All    ${CASE}    requirements engineer    Read the changed requirement

the requirements engineer looks at that refinement
    Affirmatrix    edge    show    @{THE_REFINEMENT}    --verbose
    Show the output
    Exit Status Should Be    0
    Set Test Variable    ${SEEN}    ${RESULT.stdout}

the requirements engineer affirms that the refinement still holds, with a reason
    [Documentation]    Keeps the hashes of the two texts as they are before the act, and
    ...    the reviews the case holds before it. The act ends with a commit of the case.
    # Only the verbose report gives each hash in full.
    ${shown}=    Edge Show As Json    @{THE_REFINEMENT}    --verbose
    Set Test Variable    ${TEXTS BEFORE}    ${shown}[edges][0][comparison]
    ${reviews}=    Reviews in the case
    Set Test Variable    ${REVIEWS BEFORE}    ${reviews}
    Affirmatrix    edge    affirm    @{THE_REFINEMENT}
    ...    --role    requirements engineer    --reason    ${REASON}
    Show the output
    Exit Status Should Be    0
    Commit All    ${CASE}    requirements engineer    Affirm the refinement of the lowered limit

# ---- then -------------------------------------------------------------------------

the case asks for a review of three links
    ${waiting}=    Links that wait for a review
    ${expected}=    Create List    ${REFINEMENT}    ${LINK_FROM_CODE}    ${LINK_FROM_TEST}
    Lists Should Be Equal    ${waiting}    ${expected}    ignore_order=True

one of them is a refinement, which the requirements engineer has to review
    ${waiting}=    Links that wait for a review
    ${refinements}=    Evaluate    [link for link in $waiting if link.split()[1] == 'Refines']
    ${expected}=    Create List    ${REFINEMENT}
    Lists Should Be Equal    ${refinements}    ${expected}

they see the old limit and the new limit, and no other change
    [Documentation]    Reads the text that the engineer sees. The lines of a difference are
    ...    indented by four blanks. A removed line starts with - and an added one with +.
    ${changed}=    Evaluate
    ...    [line[4:] for line in $SEEN.splitlines() if line.startswith(('${SPACE * 4}-', '${SPACE * 4}+')) and not line.startswith(('${SPACE * 4}---', '${SPACE * 4}+++'))]
    Length Should Be    ${changed}    2    msg=The changed lines are not two: ${changed}
    Should Start With    ${changed}[0]    -
    Should Contain    ${changed}[0]    ${OLD LIMIT}
    Should Start With    ${changed}[1]    +
    Should Contain    ${changed}[1]    ${NEW LIMIT}
    # The other end of the link, the need, is as it was.
    Should Match Regexp    ${SEEN}    (?m)^\\s+to: unchanged since revision

the case holds who affirmed it, in which role, and why
    [Documentation]    The name comes from the commit of the case. The role, the reason and
    ...    the two texts, each as its hash, come from the review that the case holds.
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
    FOR    ${text}    IN    @{TEXTS BEFORE}
        Should Be Equal    ${review}[seg:${text}[endpoint]ContentAnchors][seg:contentHash]
        ...    ${text}[current]
    END
    Length Should Be    ${TEXTS BEFORE}    2
    ${shown}=    Edge Show As Json    @{THE_REFINEMENT}
    ${recorded}=    Set Variable    ${shown}[edges][0][recordedInCaseHistory]
    Should Be Equal    ${recorded}[status]    found
    Should Be Equal    ${recorded}[committer][name]    Requirements Engineer
    ${head}=    Git    ${CASE}    requirements engineer    rev-parse    HEAD
    Should Be Equal    ${recorded}[commit]    ${head.strip()}

the refinement needs no more review
    [Documentation]    It is not among the links that wait, and it cannot be affirmed again.
    ...    Its state stays transitivelySuspect while the links below it wait.
    ${waiting}=    Links that wait for a review
    List Should Not Contain Value    ${waiting}    ${REFINEMENT}
    ${shown}=    Edge Show As Json    @{THE_REFINEMENT}
    Should Contain Any    ${shown}[edges][0][state]    active    transitivelySuspect

the links from the code and from the test still wait for their own reviewers
    ${waiting}=    Links that wait for a review
    ${expected}=    Create List    ${LINK_FROM_CODE}    ${LINK_FROM_TEST}
    Lists Should Be Equal    ${waiting}    ${expected}    ignore_order=True

# ---- helpers ----------------------------------------------------------------------

Bring the example to state ${state}
    ${result}=    Run Process    ${{sys.executable}}    ${EXAMPLE_SCRIPT}    ${PROJECT}    ${state}
    ...    timeout=${COMMAND_LIMIT}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}

Affirm all links of one kind
    [Arguments]    ${kind}    ${persona}
    Edge Affirm    ${kind}    ${persona}    Reviewed for the first state
    Exit Status Should Be    0
    Commit All    ${CASE}    ${persona}    Affirm the ${kind} links

Show the output
    [Documentation]    Put what the person sees into the log.
    Log    ${RESULT.stdout}${RESULT.stderr}

Links that wait for a review
    ${data}=    Edge Show As Json    --needs-affirmation
    ${links}=    Evaluate    [f"{edge['from']} {edge['kind']} {edge['to']}" for edge in $data['edges']]
    RETURN    ${links}

Reviews in the case
    ${text}=    Get File    ${CASE}${/}events${/}review_events.jsonld
    ${reviews}=    Evaluate    json.loads($text)['@graph']    modules=json
    RETURN    ${reviews}

Remove the workspace
    Remove Directory    ${PROJECT}    recursive=True
