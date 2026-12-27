"""Verification suite for the configuration of a case, in its two layers.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The project
layer (``affirmatrix.yaml``) holds the decisions of a project, and the local layer
(``affirmatrix.local.yaml``) holds the locations of the inputs on one machine. The
first part gives the loader both layers as files. The second part calls the
command line, as an operator would, on a workspace of the water-heater example
(``examples/water-heater``) or on an empty directory.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

import case_configuration
from affirmatrix import case as store
from affirmatrix import config
from affirmatrix.cli import main

PROJECT, LOCAL = case_configuration.PROJECT, case_configuration.LOCAL
NAMESPACE = "https://example.org/water-heater/"
_SCRIPT = Path(__file__).resolve().parents[2] / "examples" / "water-heater" / "workspace.py"
_BUILD = {"kind": "docs-build", "built-from": "code"}
_RUN = {"kind": "verification-run", "tested": "code"}
_REQUIREMENTS = {"input": "docs", "export": "needs.json", "types": ["req"], "source-folder": "doc"}
_CONTENT = {"input": "docs", "export": "needs.json", "doxygen": "xml"}


def _project(**changes: Any) -> dict[str, Any]:
    """A complete project layer; a change of None takes a key out."""
    values = {
        "schema-version": 1,
        "namespace": NAMESPACE,
        "inputs": {"code": {"kind": "repository"}, "docs": _BUILD, "run": _RUN},
        "locators": {
            "requirements": [_REQUIREMENTS],
            "implementations": [_CONTENT],
            "test-specifications": [_CONTENT],
            "test-outcomes": [{"input": "run"}],
        },
        **changes,
    }
    return {key: value for key, value in values.items() if value is not None}


def _write(root: Path, project: dict[str, Any], local: dict[str, Any] | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / PROJECT).write_text(yaml.safe_dump(project), encoding="utf-8")
    (root / LOCAL).unlink(missing_ok=True)
    if local is not None:
        (root / LOCAL).write_text(yaml.safe_dump(local), encoding="utf-8")
    return root


def _refusal(root: Path, **given: Any) -> str:
    with pytest.raises(config.ConfigError) as refused:
        config.load(root, **given)
    return str(refused.value)


def _files(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


# --- the loader --------------------------------------------------------------


def test_a_configuration_without_a_schema_version_is_refused(tmp_path: Path) -> None:
    """The message names the missing key and the version to write.

    :test-id: SEG-TS-643
    :verifies: SEG-SREQ-495
    """
    message = _refusal(_write(tmp_path, _project(**{"schema-version": None})))

    assert "'schema-version' is required" in message
    assert "schema-version: 1" in message


@pytest.mark.parametrize("version", [0, 2, "1", "two", 1.0, True, [1]])
def test_another_schema_version_is_refused(tmp_path: Path, version: Any) -> None:
    """The message names both versions, and not a key that only the other version has.

    :test-id: SEG-TS-644
    :verifies: SEG-SREQ-496
    """
    project = _project(**{"schema-version": version, "suppliers": ["a key of the future"]})

    message = _refusal(_write(tmp_path, project))

    assert f"has the schema version {version!r}" in message
    assert "reads the schema version 1" in message
    assert "suppliers" not in message


def test_a_case_without_a_project_layer_is_refused(tmp_path: Path) -> None:
    """A case without a project layer is refused, with the command that creates one.

    The case root is a directory with a local layer and no project layer. The
    loader refuses it. The message names the case root and the command
    :cmd:`case init`.

    :verifies: SEG-SREQ-400
    :test-id: SEG-TS-552
    """
    (tmp_path / LOCAL).write_text("code: .\n", encoding="utf-8")

    message = _refusal(tmp_path)

    assert str(tmp_path) in message
    assert "case init" in message


def test_a_project_layer_without_a_namespace_is_refused(tmp_path: Path) -> None:
    """A project layer without a namespace is refused, and the message names the key.

    One project layer has no key namespace, and a second one has the key with
    nothing after it. The loader refuses both, and each message names the key.

    :verifies: SEG-SREQ-401
    :test-id: SEG-TS-553
    """
    assert "namespace" in _refusal(_write(tmp_path / "absent", _project(namespace=None)))
    empty = _write(tmp_path / "empty", _project())
    text = (empty / PROJECT).read_text(encoding="utf-8")
    (empty / PROJECT).write_text(text.replace(NAMESPACE, ""), encoding="utf-8")
    assert "namespace" in _refusal(empty)


@pytest.mark.parametrize(
    "namespace",
    ["water-heater", "/case/", "https://", "https://example.org/a?b=c", "https://example.org/a#b"],
    ids=["no-scheme", "path", "no-host", "query", "fragment"],
)
def test_a_namespace_that_no_identifier_can_start_with_is_refused(
    tmp_path: Path, namespace: str
) -> None:
    """A namespace that is no absolute address, or has a query or a fragment, is refused.

    Five namespaces are given in turn: a word, a path, a scheme with no host, an
    address with a query and an address with a fragment. The loader refuses each
    one, and the message holds the namespace as given.

    :verifies: SEG-SREQ-402
    :test-id: SEG-TS-554
    """
    assert namespace in _refusal(_write(tmp_path, _project(namespace=namespace)))


def test_the_loader_carries_each_declared_input(tmp_path: Path) -> None:
    """The loader carries the name, the kind and the repository of each declared input.

    The project layer declares a repository, a documentation build of it and a run
    that tested it. The configuration holds these three names, each with its kind.
    The build and the run have the name of the repository behind them. No input has
    a location, and the loader gives the configuration all the same.

    :verifies: SEG-SREQ-403
    :verifies: SEG-SREQ-409
    :test-id: SEG-TS-555
    """
    loaded = config.load(_write(tmp_path, _project()))

    kinds = {name: (one.kind.value, one.repository) for name, one in loaded.inputs.items()}
    assert kinds["docs"] == ("docs-build", "code")
    assert kinds["run"] == ("verification-run", "code")
    assert kinds["code"][0] == "repository"
    assert len(kinds) == 3
    assert not loaded.locations


@pytest.mark.parametrize(
    ("name", "entry"),
    [
        ("bom", {"kind": "safety-bom"}),
        ("wheel", {"kind": "package"}),
        ("bare", {}),
        ("two words", {"kind": "repository"}),
        ("a/b", {"kind": "repository"}),
    ],
    ids=["reserved-kind", "unknown-kind", "no-kind", "blank-in-name", "slash-in-name"],
)
def test_an_input_that_is_not_well_formed_is_refused(
    tmp_path: Path, name: str, entry: dict[str, str]
) -> None:
    """An input with a kind that cannot be read, or with a bad name, is refused by name.

    Five inputs are added in turn to a complete project layer: one of the reserved
    kind, one of an unknown kind, one without a kind, and two repositories whose
    names hold a blank and a slash. The loader refuses each configuration, and the
    message holds the name of the input.

    :verifies: SEG-SREQ-404
    :test-id: SEG-TS-556
    """
    inputs = {**_project()["inputs"], name: entry}

    assert name in _refusal(_write(tmp_path, _project(inputs=inputs)))


@pytest.mark.parametrize("key", ["built-from", "tested"])
@pytest.mark.parametrize("repository", [None, "nowhere", "docs"])
def test_the_repository_behind_an_input_is_a_declared_repository(
    tmp_path: Path, key: str, repository: str | None
) -> None:
    """A build or a run that names no declared repository is refused by its name.

    A documentation build and a verification run, in turn, name no repository, a
    name that is not declared, and an input that is a documentation build. The
    loader refuses each of the six configurations, and the message names the input.

    :verifies: SEG-SREQ-405
    :test-id: SEG-TS-557
    """
    kind = "docs-build" if key == "built-from" else "verification-run"
    entry = {"kind": kind, **({} if repository is None else {key: repository})}
    inputs = {**_project()["inputs"], "odd-one": entry}

    assert "odd-one" in _refusal(_write(tmp_path, _project(inputs=inputs)))


@pytest.mark.parametrize("given", ["nowhere", "code", "run"])
def test_a_locator_names_a_declared_input_of_the_right_kind(tmp_path: Path, given: str) -> None:
    """A locator of requirements that names no declared documentation build is refused.

    The locator of requirements names, in turn, an input that is not declared, a
    repository and a verification run. The loader refuses each configuration. The
    message names the locator and the input.

    :verifies: SEG-SREQ-406
    :test-id: SEG-TS-558
    """
    locators = {"requirements": [{**_REQUIREMENTS, "input": given}]}

    message = _refusal(_write(tmp_path, _project(locators=locators)))

    assert "locators.requirements[1]" in message
    assert repr(given) in message


def test_a_location_for_an_input_that_is_not_declared_is_refused(tmp_path: Path) -> None:
    """A location for a name that the project layer does not declare is refused.

    The local layer gives a location for the name doc, and the project layer
    declares docs. The loader refuses the configuration. It refuses it too when the
    caller gives that location. Each message holds the name and every declared input.

    :verifies: SEG-SREQ-407
    :test-id: SEG-TS-559
    """
    by_file = _refusal(_write(tmp_path / "file", _project(), {"doc": "build"}))
    by_caller = _refusal(_write(tmp_path / "caller", _project()), given={"doc": tmp_path})

    for message in (by_file, by_caller):
        assert "'doc'" in message
        assert all(name in message for name in ("code", "docs", "run"))


def test_an_open_entry_gives_no_location_and_a_given_location_wins(tmp_path: Path) -> None:
    """An open entry of the local layer gives no location, and the caller's location wins.

    The local layer gives a relative path for the repository and for the build, and
    leaves the run open. The run has no location. The path of the repository starts at
    the case root. The caller gives another location for the build, and that one counts.

    :verifies: SEG-SREQ-408
    :verifies: SEG-SREQ-135
    :verifies: SEG-SREQ-125
    :test-id: SEG-TS-560
    """
    local = {"code": "../sources", "docs": "../build", "run": None}
    root = _write(tmp_path / "case", _project(), local)

    loaded = config.load(root, given={"docs": tmp_path / "other"})

    assert set(loaded.locations) == {"code", "docs"}
    assert loaded.locations["code"].resolve() == (tmp_path / "sources").resolve()
    assert loaded.locations["docs"] == tmp_path / "other"


@pytest.mark.parametrize(
    "path",
    ["/tmp/needs.json", "../needs.json", "html/../../needs.json"],
    ids=["absolute", "parent", "leads-out"],
)
def test_a_path_of_a_locator_stays_inside_its_input(tmp_path: Path, path: str) -> None:
    """A path of a locator that is absolute or leads out of its input is refused.

    The export of the requirements is, in turn, an absolute path, a path that starts
    with the parent directory, and a path that leaves the build after one directory.
    The loader refuses each configuration. The message names the locator and the path.

    :verifies: SEG-SREQ-410
    :test-id: SEG-TS-561
    """
    locators = {"requirements": [{**_REQUIREMENTS, "export": path}]}

    message = _refusal(_write(tmp_path, _project(locators=locators)))

    assert "locators.requirements[1]" in message
    assert path in message


# --- the command line --------------------------------------------------------


@pytest.fixture
def heater(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    """A workspace of the water-heater example in its first state, with the case synced."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    spec = importlib.util.spec_from_file_location("water_heater_workspace", _SCRIPT)
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    script.set_up(tmp_path, "1-start")
    monkeypatch.chdir(tmp_path)
    assert main(["case", "init"]) == 0
    assert main(["case", "sync"]) == 0
    capsys.readouterr()
    return tmp_path


def _run(capsys, *argv: str) -> tuple[int, str]:
    capsys.readouterr()
    status = main(list(argv))
    captured = capsys.readouterr()
    return status, captured.out + captured.err


def test_every_identifier_of_a_case_starts_with_its_namespace(heater: Path, capsys) -> None:
    """Every identifier that the tool writes into a case starts with the case's namespace.

    The case of the example has the namespace https://example.org/water-heater/. After
    a sync and one affirmation, the identifier of each node, of each edge and of
    the review event starts with it, and so do the two ends of each edge.

    :verifies: SEG-SREQ-411
    :test-id: SEG-TS-562
    """
    link = ["--kind", "Refines", "--from", "WH-REQ-1", "--to", "WH-NEED-1"]
    role = ["--role", "requirements engineer", "--reason", "ok"]
    assert _run(capsys, "edge", "affirm", *link, *role)[0] == 0

    seen = 0
    for document in (*heater.glob("case/nodes/*"), *heater.glob("case/edges/*")):
        for entry in json.loads(document.read_text(encoding="utf-8"))["@graph"]:
            ends = [entry[key] for key in ("seg:from", "seg:to") if key in entry]
            assert all(one.startswith(NAMESPACE) for one in (entry["id"], *ends)), entry["id"]
            seen += 1
    events = (heater / "case/events/review_events.jsonld").read_text(encoding="utf-8")
    (event,) = json.loads(events)["@graph"]
    assert event["id"].startswith(NAMESPACE)
    assert seen == 10 + 9


def test_a_record_of_another_namespace_is_refused(heater: Path) -> None:
    """A case that holds records of another namespace is refused when it is read.

    The namespace in the project layer of a synced case is changed. The store refuses
    to read the nodes and refuses to read the edges. Each message names the
    identifier of a record and the namespace of the case.

    :verifies: SEG-SREQ-424
    :test-id: SEG-TS-563
    """
    other = "https://example.org/kettle"
    opened = store.AffirmationStore(root=heater / "case", namespace=other)

    for read in (opened.nodes, opened.edges):
        with pytest.raises(store.AffirmationStoreError) as refused:
            list(read())
        assert NAMESPACE in str(refused.value)
        assert other in str(refused.value)


def test_case_init_needs_a_namespace_only_for_a_new_case(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case init writes the given namespace into a new case and refuses to guess one.

    In an empty directory, :cmd:`case init` without a namespace exits with
    status 2 and creates nothing. With a namespace it creates the case, and the
    project layer states that namespace. After that, :cmd:`case init` without a
    namespace, and with the same one, exits with status 0 and changes no file.
    With another namespace it exits with status 2 and changes no file.

    :verifies: SEG-SREQ-412
    :verifies: SEG-SREQ-414
    :test-id: SEG-TS-564
    """
    monkeypatch.chdir(tmp_path)

    status, text = _run(capsys, "case", "init")
    assert status == 2 and "--namespace" in text
    assert not _files(tmp_path)

    assert _run(capsys, "case", "init", "--namespace", NAMESPACE)[0] == 0
    before = _files(tmp_path)
    assert yaml.safe_load(before[f"case/{PROJECT}"])["namespace"] == NAMESPACE

    for arguments, expected in (
        ([], 0),
        (["--namespace", NAMESPACE], 0),
        (["--namespace", "https://example.org/kettle/"], 2),
    ):
        assert _run(capsys, "case", "init", *arguments)[0] == expected, arguments
        assert _files(tmp_path) == before


def test_case_init_writes_the_schema_version(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The project layer of a new case states version 1, and the loader reads it.

    :test-id: SEG-TS-645
    :verifies: SEG-SREQ-497
    """
    monkeypatch.chdir(tmp_path)

    assert _run(capsys, "case", "init", "--namespace", NAMESPACE)[0] == 0

    layer = yaml.safe_load((tmp_path / "case" / PROJECT).read_text(encoding="utf-8"))
    assert layer == {"schema-version": 1, "namespace": NAMESPACE}
    assert config.load(tmp_path / "case").namespace == NAMESPACE


@pytest.mark.parametrize("held", [None, "*.swp\n/build/"], ids=["no-file", "other-rules"])
def test_git_ignores_the_local_layer_of_a_case(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch, held: str | None
) -> None:
    """Git ignores the local layer after case init, and other ignore rules stay.

    The case directory is a git repository, once without an ignore file and once with
    an ignore file of two rules, the last one with no line end. After
    :cmd:`case init`, git reports the local layer as ignored and the project layer as
    not ignored. The two rules are still in the file, and git still applies them.
    :cmd:`config locate`, after the ignore file is deleted, brings the rule back.

    :verifies: SEG-SREQ-415
    :test-id: SEG-TS-565
    """
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "case"
    subprocess.run(["git", "init", "--quiet", str(root)], check=True)
    if held is not None:
        (root / ".gitignore").write_text(held, encoding="utf-8")

    def ignored(name: str) -> bool:
        done = subprocess.run(["git", "-C", str(root), "check-ignore", "--quiet", name])
        return done.returncode == 0

    assert _run(capsys, "case", "init", "--namespace", NAMESPACE)[0] == 0
    assert ignored(LOCAL) and not ignored(PROJECT)
    if held is not None:
        assert ignored("a.swp") and ignored("build/a")

    (root / ".gitignore").unlink()
    assert _run(capsys, "config", "locate")[0] == 0
    assert ignored(LOCAL)


def test_config_locate_adds_the_missing_entries_and_keeps_the_rest(heater: Path, capsys) -> None:
    """Config locate writes one open entry for each input that the local layer lacks.

    With no local layer, :cmd:`config locate` writes a file with the three
    declared inputs, each one open, and names the three. Then the operator
    replaces the file by a comment and the location of one input.
    :cmd:`config locate` adds the other two, names these two only, and the lines
    of the operator are still the first lines of the file. A third call changes
    nothing.

    :verifies: SEG-SREQ-416
    :verifies: SEG-SREQ-417
    :test-id: SEG-TS-566
    """
    path = heater / "case" / LOCAL
    path.unlink()

    status, text = _run(capsys, "config", "locate")
    assert status == 0
    names = {"water-heater", "docs-build", "test-run"}
    assert yaml.safe_load(path.read_text(encoding="utf-8")) == dict.fromkeys(names)
    assert all(f"{name} (" in text for name in names)

    mine = "# my machine\ndocs-build: ../generated   # the build of today\n"
    path.write_text(mine, encoding="utf-8")
    status, text = _run(capsys, "config", "locate")
    assert status == 0
    written = path.read_text(encoding="utf-8")
    assert written.startswith(mine)
    expected = {"docs-build": "../generated", "water-heater": None, "test-run": None}
    assert yaml.safe_load(written) == expected
    assert "test-run (" in text and "docs-build (" not in text

    assert _run(capsys, "config", "locate")[0] == 0
    assert path.read_text(encoding="utf-8") == written


def test_the_input_option_locates_an_input_for_one_invocation(heater: Path, capsys) -> None:
    """The option --input gives a location for one invocation and refuses a bad entry.

    The local layer locates the documentation build at a directory that does not
    exist, so :cmd:`graph status` exits with status 2. With the true location given
    by name, :cmd:`graph status` exits with status 0, and the local layer does not
    change. An entry without a path, one without a name, one without an equals sign
    and a name given twice each end with status 2, and the output names the option
    or the entry.

    :verifies: SEG-SREQ-413
    :test-id: SEG-TS-567
    """
    path = heater / "case" / LOCAL
    path.write_text("water-heater: ../water-heater\ndocs-build: ../gone\n", encoding="utf-8")
    assert _run(capsys, "graph", "status")[0] == 2

    assert _run(capsys, "graph", "status", "--input", "docs-build=generated")[0] == 0
    assert "../gone" in path.read_text(encoding="utf-8")

    twice = ("docs-build=generated", "docs-build=other")
    for entries in (("docs-build=",), ("=generated",), ("docs-build",), twice):
        options = [word for entry in entries for word in ("--input", entry)]
        try:
            status, text = _run(capsys, "graph", "status", *options)
        except SystemExit as stopped:
            status, text = stopped.code, capsys.readouterr().err
        assert status == 2, entries
        assert "--input" in text or "docs-build" in text, entries


def test_an_input_that_is_needed_and_has_no_location_is_named(heater: Path, capsys) -> None:
    """A verb that needs an input without a location exits with status 2 and says what to do.

    The local layer leaves the documentation build open. :cmd:`case sync`,
    :cmd:`graph status` and :cmd:`edge show` exit with status 2. Each output names
    the input, the local layer and the option --input. :cmd:`graph check` over the
    case alone needs no input and exits with status 0.

    :verifies: SEG-SREQ-418
    :test-id: SEG-TS-568
    """
    path = heater / "case" / LOCAL
    path.write_text("water-heater: ../water-heater\ndocs-build:\n", encoding="utf-8")

    for command in (["case", "sync"], ["graph", "status"], ["edge", "show"]):
        status, text = _run(capsys, *command)
        assert status == 2, command
        assert all(part in text for part in ("'docs-build'", LOCAL, "--input")), text
    assert _run(capsys, "graph", "check")[0] == 0


def test_a_run_without_a_location_is_named_and_stops_a_proof(heater: Path, capsys) -> None:
    """Graph status names a run that has no location, and the proof verbs refuse.

    The example leaves the location of its run open. :cmd:`graph status` exits
    with status 0 and names the run, in the text and in the JSON form.
    :cmd:`proof check` and :cmd:`proof generate` exit with status 2 and name the
    run, and no proof exists after that. With the location given,
    :cmd:`graph status` names no run.

    :verifies: SEG-SREQ-419
    :verifies: SEG-SREQ-422
    :test-id: SEG-TS-569
    """
    status, text = _run(capsys, "graph", "status")
    assert status == 0
    assert "test-run" in text
    document = json.loads(_run(capsys, "graph", "status", "--json")[1])
    assert document["runsWithoutLocation"] == ["test-run"]

    for verb in ("check", "generate"):
        status, text = _run(capsys, "proof", verb, "--scope", "WH-NEED-1")
        assert status == 2, verb
        assert "test-run" in text
    assert not list((heater / "case" / "proofs").iterdir())

    located = ["--input", "test-run=runs/1-start"]
    document = json.loads(_run(capsys, "graph", "status", "--json", *located)[1])
    assert document["runsWithoutLocation"] == []


def test_the_records_name_the_repository_that_the_build_was_built_from(heater: Path) -> None:
    """The records of a documentation build name the repository of its sources.

    The example has one documentation build, built from the repository water-heater.
    Every content anchor of every node in the case names that repository, and every
    anchored path is a file in it.

    :verifies: SEG-SREQ-420
    :test-id: SEG-TS-570
    """
    anchors = [
        anchor
        for document in heater.glob("case/nodes/*")
        for entry in json.loads(document.read_text(encoding="utf-8"))["@graph"]
        for anchor in _anchors(entry)
    ]

    assert len(anchors) >= 10
    for anchor in anchors:
        assert anchor["seg:sourceRepo"] == "water-heater"
        assert (heater / "water-heater" / anchor["seg:sourcePath"]).is_file()


def _anchors(value: Any) -> list[dict[str, Any]]:
    """Every mapping inside ``value`` that names a source repository."""
    if isinstance(value, list):
        return [anchor for one in value for anchor in _anchors(one)]
    if not isinstance(value, dict):
        return []
    here = [value] if "seg:sourceRepo" in value else []
    return here + [anchor for one in value.values() for anchor in _anchors(one)]


def test_runs_of_two_repositories_are_refused(heater: Path, capsys) -> None:
    """Runs that tested two repositories are refused, and both repositories are named.

    The project layer declares a second repository and a run that tested it, next
    to the run of the example. Both runs have a location. :cmd:`graph status` and
    :cmd:`proof check` exit with status 2. Each output names both repositories.

    :verifies: SEG-SREQ-421
    :test-id: SEG-TS-571
    """

    def change(project: dict[str, Any], local: dict[str, Any]) -> None:
        project["inputs"]["pump"] = {"kind": "repository"}
        project["inputs"]["pump-run"] = {"kind": "verification-run", "tested": "pump"}
        project["locators"]["test-outcomes"].append({"input": "pump-run"})
        local.update({"test-run": "../runs/1-start", "pump-run": "../runs/1-start"})

    case_configuration.edit(heater / "case", change)

    for command in (["graph", "status"], ["proof", "check", "--scope", "WH-NEED-1"]):
        status, text = _run(capsys, *command)
        assert status == 2, command
        assert "water-heater" in text and "pump" in text


def test_config_show_reports_the_configuration(heater: Path, capsys) -> None:
    """Config show reports the namespace, the roles, the inputs and the use of each input.

    The JSON form of :cmd:`config show` over the example holds the namespace and the
    three roles. It has each declared input with its kind, the repository behind it,
    and its location, which is null for the run. It gives the input of each kind of
    record. The text form holds the namespace, the name of each input and the words no
    location.

    :verifies: SEG-SREQ-423
    :test-id: SEG-TS-572
    """
    status, text = _run(capsys, "config", "show", "--json")
    assert status == 0
    document = json.loads(text)

    assert document["namespace"] == NAMESPACE
    assert document["roles"] == ["requirements engineer", "software maintainer", "test engineer"]
    inputs = document["inputs"]
    assert {name: one["kind"] for name, one in inputs.items()} == {
        "water-heater": "repository",
        "docs-build": "docs-build",
        "test-run": "verification-run",
    }
    assert inputs["docs-build"]["repository"] == inputs["test-run"]["repository"] == "water-heater"
    assert inputs["test-run"]["location"] is None
    assert Path(inputs["docs-build"]["location"]).resolve() == (heater / "generated").resolve()
    records = document["records"]
    assert records["requirements"] == records["implementations"] == ["docs-build"]
    assert records["test-outcomes"] == ["test-run"]

    status, text = _run(capsys, "config", "show")
    assert status == 0
    assert all(part in text for part in (NAMESPACE, *inputs, "no location"))
