*** Settings ***
Documentation       The steps of the journey of the assessor. The assessor works in a
...                 directory of their own. At first it holds only the package.
Resource            journey.resource

*** Variables ***
@{NEEDS_MORE}       affirmations    build-digests    bundle-digests    design-guard    rebuilt-evidence    snapshot-id

*** Keywords ***
a proof package that the safety manager has sent
    The case of the first state, with every link affirmed
    Affirmatrix    proof    generate    --scope    WH-NEED-1    --input    test-run=runs/1-start
    Show the output
    Exit Status Should Be    0
    ${snapshot}=    Evaluate    re.search(r'^snapshot: (\\S+)', $RESULT.stdout, re.M)[1]    modules=re
    Set Test Variable    ${SENDER}    ${WORKSPACE}
    ${desk}=    A new directory    assessor-
    Copy Directory    ${SENDER}${/}case${/}proofs${/}${snapshot}    ${desk}${/}${snapshot}
    Set Test Variable    ${DESK}    ${desk}
    Set Test Variable    ${SNAPSHOT}    ${snapshot}
    Set Test Variable    ${WORKSPACE}    ${desk}
    Set Test Variable    ${PACKAGE}    ./${snapshot}

the assessor verifies the package with only the package and the tool
    ${entries}=    Evaluate    os.listdir($DESK)    modules=os
    ${only}=    Create List    ${SNAPSHOT}
    Lists Should Be Equal    ${entries}    ${only}
    ${checks}=    Proof verification    ${PACKAGE}
    Set Test Variable    ${CHECKS}    ${checks}
    Set Test Variable    ${VERIFIED}    ${RESULT.rc}

affirmatrix confirms the package, and names the checks that need more than the package
    Should Be Equal As Integers    ${VERIFIED}    0
    The statuses of the checks should be    ${CHECKS}
    ...    root=passed    identity=passed    agreement=passed    unblocked=passed
    ...    affirmations=not made    build-digests=not made    bundle-digests=not made    design-guard=not made
    ...    rebuilt-evidence=not made    snapshot-id=not made    sibling-digests=not made
    ${needing}=    Evaluate    [n for n, c in $CHECKS.items() if c['detail'].startswith('the check needs')]
    Lists Should Be Equal    ${needing}    ${NEEDS_MORE}    ignore_order=True

the assessor also gets the project, the test runs and the case, and verifies again
    [Documentation]    The check of the design also needs the configuration and the files
    ...    generated from the project.
    ${received}=    Set Variable    ${DESK}${/}received
    Copy Directory    ${SENDER}    ${received}
    Set Test Variable    ${WORKSPACE}    ${received}
    Set Test Variable    ${PACKAGE}    ${DESK}${/}${SNAPSHOT}
    ${checks}=    Proof verification    ${PACKAGE}    --input    test-run=runs/1-start
    ...    --input    docs-build=generated    --affirmations
    Set Test Variable    ${CHECKS}    ${checks}
    Set Test Variable    ${VERIFIED}    ${RESULT.rc}

affirmatrix confirms that every result comes from a recorded test run
    Should Be Equal As Integers    ${VERIFIED}    0
    Should Be Equal    ${CHECKS}[bundle-digests][status]    passed
    Should Be Equal    ${CHECKS}[bundle-digests][detail]    all 1 listed run bundles are given
    Should Be Equal    ${CHECKS}[rebuilt-evidence][status]    passed
    Should Be Equal    ${CHECKS}[build-digests][status]    passed

affirmatrix confirms that a person affirmed every link in the package
    Should Be Equal    ${CHECKS}[affirmations][status]    passed
    Should Be Equal    ${CHECKS}[affirmations][detail]
    ...    6 of 6 design edges are bound by a review event of the case

the assessor verifies with a test run in which someone has changed a result
    ${changed}=    Set Variable    ${DESK}${/}changed${/}1-start
    Copy Directory    ${WORKSPACE}${/}runs${/}1-start    ${changed}
    ${run}=    Get File    ${changed}${/}twister.json
    ${altered}=    Replace String    ${run}    "passed"    "failed"    count=1
    Should Not Be Equal    ${altered}    ${run}
    Create File    ${changed}${/}twister.json    ${altered}
    Set Test Variable    ${CHANGED RUN}    ${changed}
    ${checks}=    Proof verification    ${PACKAGE}    --input    test-run=${changed}    --affirmations
    Set Test Variable    ${CHECKS}    ${checks}
    Set Test Variable    ${VERIFIED}    ${RESULT.rc}

affirmatrix rejects the verification and names that test run
    Should Be Equal As Integers    ${VERIFIED}    1
    Should Be Equal    ${CHECKS}[bundle-digests][status]    failed
    Should Contain    ${CHECKS}[bundle-digests][detail]    ${CHANGED RUN}

# ---- a hash without affirmatrix ----------------------------------------------------

an affirmed link from the function that switches the heater
    The case of the first state, with every link affirmed

the assessor takes the lines that the record names from git, without affirmatrix
    [Documentation]    The assessor reads the affirmation from the last commit of the case. It
    ...    names a revision, a file, and the first and the last line of the function.
    ${names}=    Git    ${CASE}    assessor    ls-tree    -r    --name-only    HEAD    acts
    @{reviews}=    Create List
    FOR    ${name}    IN    @{names.split()}
        ${act}=    Git    ${CASE}    assessor    show    HEAD:${name}
        ${reviews}=    Evaluate    [*$reviews, *json.loads($act)['seg:affirmations']]    modules=json
    END
    ${function}    ${kind}    ${requirement}=    Split String    ${LINK_FROM_CODE}
    ${record}=    Evaluate
    ...    [e for e in $reviews if e['seg:from'].endswith('/' + $function) and e['seg:to'].endswith('/' + $requirement)]
    Length Should Be    ${record}    1
    ${anchors}=    Set Variable    ${record}[0][seg:fromContentAnchors]
    ${place}=    Set Variable    ${anchors}[seg:bodyHashSource]
    ${file}=    Set Variable    ${record}[0][seg:affirmedAt][seg:fromRevision]:${place}[seg:sourcePath]
    ${lines}=    Set Variable    ${place}[seg:sourceFirstLine],${place}[seg:sourceLastLine]p
    ${result}=    Run Process    git show "${file}" | sed -n '${lines}' | sha256sum
    ...    shell=True    cwd=${WORKSPACE}${/}${place}[seg:sourceRepo]    timeout=${COMMAND_LIMIT}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}
    Set Test Variable    ${CALCULATED}    ${result.stdout.split()}[0]
    Set Test Variable    ${AFFIRMED}    ${anchors}[seg:bodyHash]

the hash of these lines is the hash that was affirmed
    Should Be Equal    ${CALCULATED}    ${AFFIRMED}
