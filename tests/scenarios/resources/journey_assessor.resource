*** Settings ***
Documentation       The steps of the journey of the assessor. The assessor works in a
...                 directory of their own. At first it holds only the package.
Resource            journey.resource
Resource            journey_safety_manager.resource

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
    ...    rebuilt-evidence=not made    snapshot-id=not made    sibling-digests=passed
    ...    expected-digest=not made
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

# ---- a package that someone has changed ---------------------------------------------

a proof package, and its digest that the safety manager has sent separately
    [Documentation]    In the run, the test of the limit failed. The project has its own rules, in
    ...    which this failure is only a note. The digest is the one that affirmatrix prints.
    a case with an open test failure, which the starter rules block
    the safety manager gives the project its own rules, in which this failure is only a note
    Affirmatrix    proof    generate    @{NEED_SCOPE}
    Show the output
    Exit Status Should Be    0
    ${snapshot}=    Evaluate    re.search(r'^snapshot: (\\S+)$', $RESULT.stdout, re.M)[1]    modules=re
    ${digest}=    Evaluate    (re.findall(r'^digest: (\\S+)$', $RESULT.stdout, re.M) or [''])[0]    modules=re
    Should Match Regexp    ${digest}    ^sha256:[0-9a-f]{64}$    msg=no digest in the output
    ${desk}=    A new directory    assessor-
    Copy Directory    ${CASE}${/}proofs${/}${snapshot}    ${desk}${/}${snapshot}
    Set Test Variable    ${DIGEST}    ${digest}
    Set Test Variable    ${WORKSPACE}    ${desk}
    Set Test Variable    ${DESK}    ${desk}
    Set Test Variable    ${SNAPSHOT}    ${snapshot}
    Set Test Variable    ${PACKAGE}    ./${snapshot}

the assessor verifies the package with this digest
    ${checks}=    Proof verification    ${PACKAGE}    --expect    ${DIGEST}
    Set Test Variable    ${CHECKS}    ${checks}
    Set Test Variable    ${VERIFIED}    ${RESULT.rc}

affirmatrix confirms that it is the package of the safety manager
    Should Be Equal As Integers    ${VERIFIED}    0
    Should Be Equal    ${CHECKS}[sibling-digests][status]    passed
    Should Be Equal    ${CHECKS}[expected-digest][status]    passed

someone changes a test result and makes all documents of the package agree again
    [Documentation]    The failure becomes a pass, the report loses its note about it, and the
    ...    manifest gets the new digests of both files. Without the digest of the safety
    ...    manager, affirmatrix finds nothing.
    ${folder}=    Set Variable    ${DESK}${/}${SNAPSHOT}
    ${record}=    The document    ${folder}${/}execution_coverage_record.jsonld
    ${failed}=    Evaluate    [one for one in $record['outcomes'] if one['result'] == 'failed']
    Length Should Be    ${failed}    1
    Set To Dictionary    ${failed}[0]    result=passed
    Write the document    ${folder}${/}execution_coverage_record.jsonld    ${record}
    ${report}=    The document    ${folder}${/}coverage_report.jsonld
    Length Should Be    ${report}[diagnostics]    1
    ${none}=    Create List
    Set To Dictionary    ${report}    diagnostics=${none}
    Write the document    ${folder}${/}coverage_report.jsonld    ${report}
    ${manifest}=    The document    ${folder}${/}evidence_manifest.jsonld
    FOR    ${entry}    IN    @{manifest}[files]
        ${content}=    Get Binary File    ${folder}${/}${entry}[file]
        ${sha}=    Evaluate    hashlib.sha256($content).hexdigest()    modules=hashlib
        Set To Dictionary    ${entry}    digest=sha256:${sha}
    END
    Write the document    ${folder}${/}evidence_manifest.jsonld    ${manifest}
    ${checks}=    Proof verification    ${PACKAGE}
    Exit Status Should Be    0
    Should Be Equal    ${checks}[sibling-digests][status]    passed

the assessor verifies the changed package with the same digest
    the assessor verifies the package with this digest

affirmatrix rejects the package
    [Documentation]    Only the digest shows the change. All other checks find nothing.
    Should Be Equal As Integers    ${VERIFIED}    1
    ${failed}=    Evaluate    [name for name, check in $CHECKS.items() if check['status'] == 'failed']
    ${only}=    Create List    expected-digest
    Lists Should Be Equal    ${failed}    ${only}

The document
    [Arguments]    ${path}
    ${text}=    Get File    ${path}
    ${document}=    Evaluate    json.loads($text)    modules=json
    RETURN    ${document}

Write the document
    [Arguments]    ${path}    ${document}
    ${text}=    Evaluate    json.dumps($document, indent=2, sort_keys=True, ensure_ascii=False) + '\\n'    modules=json
    Create File    ${path}    ${text}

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
