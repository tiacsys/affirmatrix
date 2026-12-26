*** Settings ***
Documentation       The steps of the journey of the software maintainer.
Resource            journey.resource

*** Variables ***
@{THE_FUNCTION}     --kind    Implements    --from    IMPL-heater_is_on

*** Keywords ***
the code follows the lowered limit, and the change is in the case
    The case after the code followed

the software maintainer asks which links from the code need a review
    ${waiting}=    Links that wait for a review    --kind    Implements
    Set Test Variable    ${FROM CODE}    ${waiting}

affirmatrix names two links, both from the function that switches the heater
    ${expected}=    Create List    ${LINK_FROM_CODE}    ${LINK_TO_WARMING}
    Lists Should Be Equal    ${FROM CODE}    ${expected}    ignore_order=True

the software maintainer looks at the function
    Affirmatrix    edge    show    @{THE_FUNCTION}    --verbose
    Show the output
    Exit Status Should Be    0
    Set Test Variable    ${SEEN}    ${RESULT.stdout}

affirmatrix shows the old limit and the new limit, and no other change in the code
    [Documentation]    The report shows the difference of the code once, for both links.
    ${changed}=    Changed lines of code or text    ${SEEN}    from
    ${expected}=    Create List    -\tconst int limit \= 90;    +\tconst int limit \= 85;
    Lists Should Be Equal    ${changed}    ${expected}
    Should Contain    ${SEEN}    --- src/heater.c

the software maintainer affirms both links in one act
    ${reviews}=    Reviews in the case
    Set Test Variable    ${REVIEWS BEFORE}    ${reviews}
    Affirm and commit    software maintainer    The code follows the limit.    @{THE_FUNCTION}

affirmatrix records the exact revision of the code that was reviewed
    ${revision}=    Git    ${HEATER}    software maintainer    rev-parse    HEAD
    ${reviews}=    Reviews in the case
    ${new}=    Evaluate    [review for review in $reviews if review not in $REVIEWS_BEFORE]
    ${reviewed}=    Evaluate
    ...    sorted(review['seg:from'].rsplit('/', 1)[1] + ' Implements ' + review['seg:to'].rsplit('/', 1)[1] for review in $new)
    ${expected}=    Create List    ${LINK_FROM_CODE}    ${LINK_TO_WARMING}
    Lists Should Be Equal    ${reviewed}    ${expected}
    FOR    ${review}    IN    @{new}
        Should Be Equal    ${review}[seg:affirmingRole]    software maintainer
        Should Be Equal    ${review}[seg:affirmedAt][seg:fromRevision]    ${revision.strip()}
    END

affirmatrix asks for no more review of a link from the code
    ${waiting}=    Links that wait for a review    --kind    Implements
    Should Be Empty    ${waiting}
