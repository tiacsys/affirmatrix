*** Settings ***
Documentation       CLI keywords. Each keyword runs the affirmatrix command, or git,
...                 as a subprocess, as a user does. No keyword imports the library.
Library             Process
Library             OperatingSystem
Library             String

*** Variables ***
${REPOSITORY}       ${CURDIR}${/}..${/}..${/}..
${AFFIRMATRIX}      ${REPOSITORY}${/}.venv${/}bin${/}affirmatrix
${COMMAND_LIMIT}    60 seconds

*** Keywords ***
Persona Environment
    [Documentation]    The git identity of one persona, as environment variables.
    ...    The name is the persona name in title case. The e-mail address is derived from it.
    [Arguments]    ${persona}
    ${name}=    Convert To Title Case    ${persona}
    ${local}=    Replace String    ${persona}    ${SPACE}    .
    ${email}=    Set Variable    ${local}@example.org
    &{environment}=    Create Dictionary
    ...    GIT_AUTHOR_NAME=${name}    GIT_AUTHOR_EMAIL=${email}
    ...    GIT_COMMITTER_NAME=${name}    GIT_COMMITTER_EMAIL=${email}
    ...    GIT_CONFIG_GLOBAL=/dev/null    GIT_CONFIG_SYSTEM=/dev/null
    RETURN    &{environment}

Affirmatrix
    [Documentation]    Run one affirmatrix command in the project directory.
    ...    The result stays in ${RESULT} for the keywords that follow.
    [Arguments]    @{arguments}
    ${result}=    Run Process    ${AFFIRMATRIX}    @{arguments}
    ...    cwd=${PROJECT}    timeout=${COMMAND_LIMIT}
    ...    env:GIT_CONFIG_GLOBAL=/dev/null    env:GIT_CONFIG_SYSTEM=/dev/null
    Set Test Variable    ${RESULT}    ${result}
    RETURN    ${result}

Exit Status Should Be
    [Arguments]    ${expected}
    Should Be Equal As Integers    ${RESULT.rc}    ${expected}
    ...    msg=Exit status ${RESULT.rc}, not ${expected}.\nstdout: ${RESULT.stdout}\nstderr: ${RESULT.stderr}

Output Should Contain
    [Arguments]    ${text}
    Should Contain    ${RESULT.stdout}    ${text}

Output Should Not Contain
    [Arguments]    ${text}
    Should Not Contain    ${RESULT.stdout}    ${text}

Case Init
    Affirmatrix    case    init

Case Check
    Affirmatrix    case    check

Case Sync
    Affirmatrix    case    sync

Graph Status
    Affirmatrix    graph    status

Edge Show
    [Arguments]    @{selection}
    Affirmatrix    edge    show    @{selection}

Edge Show As Json
    [Arguments]    @{selection}
    ${result}=    Affirmatrix    edge    show    --json    @{selection}
    ${data}=    Evaluate    json.loads($result.stdout)    modules=json
    RETURN    ${data}

Edge Affirm
    [Documentation]    Affirm the edges of one kind, in one act.
    [Arguments]    ${kind}    ${role}    ${reason}    @{more}
    Affirmatrix    edge    affirm    --kind    ${kind}    --role    ${role}    --reason    ${reason}    @{more}

Git
    [Documentation]    Run git in ${directory}, as ${persona}.
    [Arguments]    ${directory}    ${persona}    @{arguments}
    &{environment}=    Persona Environment    ${persona}
    ${result}=    Run Process    git    @{arguments}
    ...    cwd=${directory}    timeout=${COMMAND_LIMIT}    env=&{environment}
    Should Be Equal As Integers    ${result.rc}    0
    ...    msg=git ${arguments} failed.\n${result.stdout}\n${result.stderr}
    RETURN    ${result.stdout}

Commit All
    [Documentation]    Commit every change in ${directory}, as ${persona}.
    [Arguments]    ${directory}    ${persona}    ${message}
    Git    ${directory}    ${persona}    add    --all
    Git    ${directory}    ${persona}    commit    --quiet    --message    ${message}
