*** Settings ***
Documentation       What the journeys share: the workspace, the acts that bring the case
...                 to the state where a journey starts, and the ways to read what
...                 affirmatrix answers. The workspace is the water-heater example, set up
...                 by its own script. The case is a git repository, so affirmatrix can
...                 show who committed an act and what a text was before. The steps of one
...                 persona are in the resource of that persona.
Library             Collections
Resource            cli.resource

*** Variables ***
${EXAMPLE_SCRIPT}       ${REPOSITORY}${/}examples${/}water-heater${/}workspace.py
${SCRATCH}              ${OUTPUT DIR}${/}scratch

# Links, each as: from, kind, to.
${REFINEMENT}           WH-REQ-1 Refines WH-NEED-1
${LINK_FROM_CODE}       IMPL-heater_is_on Implements WH-REQ-1
${LINK_TO_WARMING}      IMPL-heater_is_on Implements WH-REQ-3
${LINK_FROM_TEST}       TC_OFF_ABOVE_LIMIT Verifies WH-REQ-1
@{ALL_LINKS}            ${REFINEMENT}
...                     WH-REQ-2 Refines WH-NEED-1
...                     WH-REQ-3 Refines WH-NEED-2
...                     ${LINK_FROM_CODE}
...                     ${LINK_TO_WARMING}
...                     IMPL-temperature_is_valid Implements WH-REQ-2
...                     ${LINK_FROM_TEST}
...                     TC_OFF_WITHOUT_TEMPERATURE Verifies WH-REQ-2
...                     TC_ON_WHEN_COLD Verifies WH-REQ-3
&{REVIEWER_OF}          Refines=requirements engineer
...                     Implements=software maintainer
...                     Verifies=test engineer

*** Keywords ***
# ---- the workspace -----------------------------------------------------------------

A new directory
    [Arguments]    ${prefix}
    Create Directory    ${SCRATCH}
    ${directory}=    Evaluate    tempfile.mkdtemp(prefix=$prefix, dir=$SCRATCH)    modules=tempfile
    RETURN    ${directory}

A new workspace in state ${state}
    ${workspace}=    A new directory    journey-
    Set Test Variable    ${WORKSPACE}    ${workspace}
    Set Test Variable    ${CASE}    ${workspace}${/}case
    Set Test Variable    ${HEATER}    ${workspace}${/}water-heater
    Bring the example to state ${state}

Bring the example to state ${state}
    ${result}=    Run Process    ${{sys.executable}}    ${EXAMPLE_SCRIPT}    ${WORKSPACE}    ${state}
    ...    timeout=${COMMAND_LIMIT}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}

Remove the scratch directories
    Remove Directory    ${SCRATCH}    recursive=True

# ---- acts on the case --------------------------------------------------------------

Start the case
    [Documentation]    The safety manager lays out the case and reads the project into it.
    Create Directory    ${CASE}
    Git    ${CASE}    safety manager    init    --quiet
    Affirmatrix    case    init
    Append To File    ${CASE}${/}affirmatrix.yaml    \nverdict-rules: rules/verdict.lp\n
    Exit Status Should Be    0
    Commit All    ${CASE}    safety manager    Start the case
    Read the project into the case    safety manager

Read the project into the case
    [Arguments]    ${persona}
    Affirmatrix    case    sync
    Show the output
    Exit Status Should Be    0
    Commit All    ${CASE}    ${persona}    Read the project into the case

Affirm and commit
    [Documentation]    One act of one persona: affirm the selected links and commit.
    [Arguments]    ${persona}    ${reason}    @{selection}
    Affirmatrix    edge    affirm    @{selection}    --role    ${persona}    --reason    ${reason}
    Show the output
    Exit Status Should Be    0
    Commit All    ${CASE}    ${persona}    Affirm as ${persona}

Each reviewer affirms the links of their kind
    FOR    ${kind}    IN    Refines    Implements    Verifies
        Affirm and commit    ${REVIEWER_OF}[${kind}]    Reviewed.    --kind    ${kind}
    END

The case of the first state, with every link affirmed
    A new workspace in state 1-start
    Start the case
    Each reviewer affirms the links of their kind
    No link should wait for a review
    ${states}=    Link states
    Length Should Be    ${states}    9
    FOR    ${state}    IN    @{states.values()}
        Should Be Equal    ${state}    active
    END

The case after the limit was lowered in the documentation
    [Documentation]    The requirement says 85 °C. The requirements engineer has affirmed
    ...    the refinement. The links from the code and from the test wait.
    The case of the first state, with every link affirmed
    Bring the example to state 2-limit-lowered
    Read the project into the case    requirements engineer
    Affirm and commit    requirements engineer    The need is still met.
    ...    --kind    Refines    --from    WH-REQ-1    --to    WH-NEED-1

The case after the code followed
    [Documentation]    The code and its test say 85 °C too, and the case has the change.
    The case after the limit was lowered in the documentation
    Bring the example to state 3-code-follows
    Read the project into the case    software engineer

# ---- what affirmatrix answers ------------------------------------------------------

Show the output
    [Documentation]    Put what the person sees into the log.
    Log    ${RESULT.stdout}${RESULT.stderr}

Ask for JSON
    [Documentation]    Run one command with --json and read the answer. The exit status
    ...    stays in ${RESULT}.
    [Arguments]    @{arguments}
    Affirmatrix    @{arguments}    --json
    Show the output
    ${data}=    Evaluate    json.loads($RESULT.stdout)    modules=json
    RETURN    ${data}

Named links
    [Documentation]    The links of a JSON answer, each as: from, kind, to.
    [Arguments]    ${edges}
    ${links}=    Evaluate    [f"{edge['from']} {edge['kind']} {edge['to']}" for edge in $edges]
    RETURN    ${links}

Links that wait for a review
    [Arguments]    @{selection}
    ${data}=    Ask for JSON    edge    show    --needs-affirmation    @{selection}
    Exit Status Should Be    0
    ${links}=    Named links    ${data}[edges]
    RETURN    ${links}

No link should wait for a review
    ${waiting}=    Links that wait for a review
    Should Be Empty    ${waiting}

The links that wait should be
    [Arguments]    @{expected}
    ${waiting}=    Links that wait for a review
    Lists Should Be Equal    ${waiting}    ${expected}    ignore_order=True

Link states
    ${data}=    Ask for JSON    graph    status
    ${states}=    Evaluate
    ...    {f"{edge['from']} {edge['kind']} {edge['to']}": edge['state'] for edge in $data['edges']}
    RETURN    ${states}

Changed lines of code or text
    [Documentation]    The removed and added lines that a verbose report shows for one end
    ...    of its links, "from" or "to". A difference is indented by four blanks.
    [Arguments]    ${report}    ${end}
    ${parts}=    Evaluate
    ...    re.findall(r'(?ms)^ {2}' + $end + r':.*?(?=^ {2}\\S|^\\S|\\Z)', $report)    modules=re
    Should Not Be Empty    ${parts}
    ${changed}=    Evaluate
    ...    re.findall(r'(?m)^ {4}([-+](?![-+]{2} ).*)$', ''.join($parts))    modules=re
    RETURN    ${changed}

Files below
    [Documentation]    Every file below a directory with its content, git data included.
    [Arguments]    ${directory}
    ${files}=    Evaluate
    ...    {str(p.relative_to($directory)): p.read_bytes() for p in pathlib.Path($directory).rglob('*') if p.is_file()}
    ...    modules=pathlib
    Should Not Be Empty    ${files}
    RETURN    ${files}

Files should be the same
    [Arguments]    ${before}    ${after}
    ${differing}=    Evaluate
    ...    sorted({name for name, _ in set($before.items()) ^ set($after.items())})
    Should Be Empty    ${differing}    msg=These files differ: ${differing}

Reviews in the case
    [Documentation]    Every review of the case, in the order of the chain of acts. Each one
    ...    also has the name, the role and the reason of its act. The files are read without
    ...    affirmatrix.
    ${acts}=    Evaluate
    ...    {act.get('seg:previousAct'): {'act': p.stem, **act} for p in pathlib.Path($CASE, 'acts').glob('*.jsonld') for act in [json.loads(p.read_text(encoding='utf-8'))]}
    ...    modules=json, pathlib
    ${reviews}=    Create List
    ${last}=    Set Variable    ${None}
    WHILE    $last in $acts    limit=1000
        ${act}=    Set Variable    ${acts}[${last}]
        ${reviews}=    Evaluate    $reviews + [{**act, **one} for act in [$act] for one in act.get('seg:affirmations', [])]
        ${last}=    Set Variable    ${act}[act]
    END
    RETURN    ${reviews}

Proof verification
    [Documentation]    Verify a package. Gives the status and the detail of each check.
    [Arguments]    @{arguments}
    ${data}=    Ask for JSON    proof    verify    @{arguments}
    ${checks}=    Evaluate    {check['name']: check for check in $data['checks']}
    RETURN    ${checks}

The statuses of the checks should be
    [Arguments]    ${checks}    &{expected}
    ${statuses}=    Evaluate    {name: check['status'] for name, check in $checks.items()}
    Dictionaries Should Be Equal    ${statuses}    ${expected}

# ---- steps that two journeys share -------------------------------------------------

affirmatrix states that the proof does not cover the whole project
    [Documentation]    Verification does not say this. The report of the package does.
    ${report}=    Ask for JSON    proof    show    ${PACKAGE}
    Exit Status Should Be    0
    Should Be Equal    ${report}[total]    ${False}
    ${scope}=    Create List    WH-NEED-1
    Lists Should Be Equal    ${report}[requestedScope]    ${scope}
    Affirmatrix    proof    show    ${PACKAGE}
    Show the output
    Should Match Regexp    ${RESULT.stdout}    (?m)^total: no$
