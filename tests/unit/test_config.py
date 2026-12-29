"""The configuration loader: the two layers of a case (SEG-SREQ-117 and what refines it).

The project layer names inputs and records, and the local layer locates the
inputs. Each refusal names the key, the block or the input that is wrong. That no
value of the configuration reaches a hash is shown at the command line, in
``test_cli_proof.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from affirmatrix import config

PROJECT = """\
schema-version: 1
namespace: https://example.org/water-heater/
roles: [requirements engineer, test engineer]
inputs:
  water-heater: { kind: repository }
  docs: { kind: docs-build, built-from: [water-heater] }
  checks: { kind: verification-run, tested: water-heater }
records:
  - input: docs
    reader: sphinx-needs
    types: { userneed: Requirement, requirement: Requirement, impl: Implementation }
    reader-options: { export: needs.json, source-folder: doc, doxygen: xml }
  - input: docs
    reader: sphinx-needs
    types: TestSpecification
    reader-options: { export: tests/needs.json, doxygen: xml/tests }
  - { input: checks, reader: twister }
"""
VERSION = "schema-version: 1\n"
NAMESPACE = VERSION + "namespace: https://example.org/x\n"
INPUTS = NAMESPACE + (
    "inputs:\n  code: {kind: repository}\n  docs: {kind: docs-build, built-from: [code]}\n"
)


def make(tmp_path: Path, project: str = PROJECT, local: str | None = None) -> Path:
    case = tmp_path / "case"
    case.mkdir()
    (case / config.PROJECT_FILE).write_text(project, encoding="utf-8")
    if local is not None:
        (case / config.LOCAL_FILE).write_text(local, encoding="utf-8")
    return case


def refusal(tmp_path: Path, project: str, local: str | None = None) -> str:
    with pytest.raises(config.ConfigError) as caught:
        config.load(make(tmp_path, project, local))
    return str(caught.value)


# ── The two layers ─────────────────────────────────────────────────────────


def test_both_layers_are_read_from_the_case_root(tmp_path: Path) -> None:
    """SEG-SREQ-118, SEG-SREQ-403."""
    loaded = config.load(make(tmp_path, local="docs: /builds/docs\n"))
    assert loaded.namespace == "https://example.org/water-heater/"
    assert loaded.roles == frozenset({"requirements engineer", "test engineer"})
    assert {name: (one.kind, one.repositories) for name, one in loaded.inputs.items()} == {
        "water-heater": ("repository", ("water-heater",)),
        "docs": ("docs-build", ("water-heater",)),
        "checks": ("verification-run", ("water-heater",)),
    }
    assert loaded.location("docs") == Path("/builds/docs")


def test_the_case_root_defaults_to_dot_case(tmp_path: Path, monkeypatch) -> None:
    """SEG-SREQ-120."""
    make(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert config.load().case == Path("case")


def test_a_case_without_a_project_layer_is_refused_with_the_way_out(tmp_path: Path) -> None:
    """SEG-SREQ-400."""
    with pytest.raises(config.MissingConfiguration) as caught:
        config.load(tmp_path / "no-case")
    assert "no-case" in str(caught.value) and "case init --namespace" in str(caught.value)


def test_an_input_without_a_location_is_no_error(tmp_path: Path) -> None:
    """SEG-SREQ-409."""
    assert config.load(make(tmp_path)).location("docs") is None


def test_an_open_entry_gives_no_location(tmp_path: Path) -> None:
    """SEG-SREQ-408."""
    assert config.load(make(tmp_path, local="docs:\n")).location("docs") is None


def test_a_relative_location_starts_at_the_case_root(tmp_path: Path, monkeypatch) -> None:
    """SEG-SREQ-135."""
    case = make(tmp_path, local="docs: ../build\nchecks: /runs/one\n")
    monkeypatch.chdir(tmp_path)
    loaded = config.load(case)
    assert loaded.location("docs") == case / ".." / "build"
    assert loaded.location("checks") == Path("/runs/one")


def test_a_given_location_wins_and_stays_as_given(tmp_path: Path) -> None:
    """SEG-SREQ-125."""
    case = make(tmp_path, local="docs: ../build\n")
    loaded = config.load(case, given={"docs": Path("other")})
    assert loaded.location("docs") == Path("other")
    assert loaded.given == frozenset({"docs"})


@pytest.mark.parametrize("given", [None, {"stray": Path("x")}])
def test_a_location_for_an_undeclared_name_is_refused(tmp_path: Path, given) -> None:
    """SEG-SREQ-407."""
    case = make(tmp_path, local=None if given else "stray: x\n")
    with pytest.raises(config.ConfigError) as caught:
        config.load(case, given=given)
    assert "'stray'" in str(caught.value) and "water-heater, docs, checks" in str(caught.value)


@pytest.mark.parametrize("value", ["3", "[a]", "''"])
def test_a_location_that_is_no_path_is_refused(tmp_path: Path, value: str) -> None:
    """SEG-SREQ-407."""
    assert "'docs'" in refusal(tmp_path, PROJECT, f"docs: {value}\n")


# ── The repositories ───────────────────────────────────────────────────────


def test_only_a_located_repository_resolves(tmp_path: Path) -> None:
    """SEG-SREQ-121."""
    loaded = config.load(make(tmp_path, local="water-heater: /src\ndocs: /build\n"))
    assert loaded.repository("water-heater") == Path("/src")
    assert loaded.repository("docs") is None
    assert loaded.repository("no-such-name") is None


def test_a_repository_without_a_location_resolves_to_none(tmp_path: Path) -> None:
    """SEG-SREQ-121."""
    assert config.load(make(tmp_path)).repository("water-heater") is None


def test_the_repository_that_the_runs_tested_is_carried(tmp_path: Path) -> None:
    """SEG-SREQ-403."""
    assert config.load(make(tmp_path)).tested(["checks", "checks"]) == ("water-heater",)


# ── Namespace and roles ────────────────────────────────────────────────────


def test_a_missing_namespace_is_refused(tmp_path: Path) -> None:
    """SEG-SREQ-401."""
    assert "'namespace' is required" in refusal(tmp_path, VERSION)


@pytest.mark.parametrize(
    "value",
    ["water-heater", "example.org/x", "https://", "https://e.org/x?q", "https://e.org/#x", "a b"],
)
def test_a_namespace_that_no_identifier_can_start_with_is_refused(
    tmp_path: Path, value: str
) -> None:
    """SEG-SREQ-402."""
    assert repr(value) in refusal(tmp_path, f"{VERSION}namespace: '{value}'\n")


def test_a_namespace_that_is_not_text_is_refused(tmp_path: Path) -> None:
    """SEG-SREQ-402."""
    assert "namespace" in refusal(tmp_path, f"{VERSION}namespace: [a]\n")


def test_no_role_vocabulary_is_carried_as_none(tmp_path: Path) -> None:
    """SEG-SREQ-124."""
    assert config.load(make(tmp_path, NAMESPACE)).roles is None


# ── The inputs ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("entry", "named"),
    [
        ("x: {}", "'inputs.x.kind' is required"),
        ("x: {kind: folder}", "'folder' is not a kind of input"),
        ("x: {kind: safety-bom}", "reserved"),
        ("x: text", "'inputs.x' must be a mapping"),
        ("a/b: {kind: repository}", "'a/b'"),
        ("-x: {kind: repository}", "'-x'"),
        ("a=b: {kind: repository}", "'a=b'"),
        ("3: {kind: repository}", "3"),
        ("x: {kind: repository, path: /a}", "'path'"),
    ],
)
def test_an_input_that_is_not_well_formed_is_refused(
    tmp_path: Path, entry: str, named: str
) -> None:
    """SEG-SREQ-404, SEG-SREQ-376."""
    assert named in refusal(tmp_path, f"{NAMESPACE}inputs:\n  {entry}\n")


@pytest.mark.parametrize(
    ("entry", "key"),
    [
        ("{kind: docs-build}", "built-from"),
        ("{kind: verification-run}", "tested"),
        ("{kind: docs-build, built-from: [absent]}", "built-from"),
        ("{kind: docs-build, built-from: [x]}", "built-from"),
    ],
)
def test_the_repository_behind_an_input_must_be_declared(
    tmp_path: Path, entry: str, key: str
) -> None:
    """SEG-SREQ-405."""
    assert f"'inputs.x.{key}'" in refusal(tmp_path, f"{NAMESPACE}inputs:\n  x: {entry}\n")


# ── The locators ───────────────────────────────────────────────────────────


def test_the_locators_are_carried(tmp_path: Path) -> None:
    """SEG-SREQ-191, SEG-SREQ-193, SEG-SREQ-194, SEG-SREQ-195, SEG-SREQ-196, SEG-SREQ-198."""
    locators = config.load(make(tmp_path)).locators
    assert locators.requirements == (
        config.RequirementsLocator(
            input="docs",
            repository="water-heater",
            export="needs.json",
            types=frozenset({"userneed", "requirement"}),
            source_folder="doc",
        ),
    )
    assert locators.implementations == (
        config.ContentLocator(
            input="docs",
            repository="water-heater",
            export="needs.json",
            doxygen="xml",
            types=frozenset({"impl"}),
        ),
    )
    assert locators.test_specifications == (
        config.ContentLocator(
            input="docs",
            repository="water-heater",
            export="tests/needs.json",
            doxygen="xml/tests",
        ),
    )
    assert locators.test_outcomes == ("checks",)


def test_a_configuration_without_locators_carries_none(tmp_path: Path) -> None:
    """SEG-SREQ-191."""
    assert config.load(make(tmp_path, INPUTS)).locators == config.Locators()


def test_several_locators_of_one_kind_keep_their_order(tmp_path: Path) -> None:
    """SEG-SREQ-191."""
    text = INPUTS + (
        "records:\n"
        "  - {input: docs, reader: sphinx-needs, types: Implementation,"
        " reader-options: {export: b.json, doxygen: x}}\n"
        "  - {input: docs, reader: sphinx-needs, types: Implementation,"
        " reader-options: {export: a.json, doxygen: x}}\n"
    )
    loaded = config.load(make(tmp_path, text))
    assert [one.export for one in loaded.locators.implementations] == ["b.json", "a.json"]


_NEEDS = "input: docs, reader: sphinx-needs"
_REQ = "types: {t: Requirement}"


@pytest.mark.parametrize(
    ("entry", "named"),
    [
        ("{input: absent, reader: sphinx-needs}", "'absent'"),
        ("{input: code, reader: sphinx-needs}", "kind 'repository'"),
        ("{input: docs, reader: twister}", "kind 'docs-build'"),
        ("{reader: sphinx-needs}", "records[1].input"),
        ("{input: docs}", "records[1].reader"),
        ("{input: docs, reader: strictdoc}", "'strictdoc'"),
        ("text", "records[1]"),
        (f"{{{_NEEDS}, {_REQ}}}", "records[1].reader-options"),
        (f"{{{_NEEDS}, {_REQ}, reader-options: {{export: a}}}}", "source-folder"),
        (f"{{{_NEEDS}, {_REQ}, reader-options: {{source-folder: d}}}}", "reader-options.export"),
        (f"{{{_NEEDS}, types: {{1: Requirement}}, reader-options: {{export: a}}}}", "[1].types"),
        (f"{{{_NEEDS}, types: {{t: requirement}}}}", "'requirement'"),
        (f"{{{_NEEDS}, types: {{t: TestOutcome}}}}", "'TestOutcome'"),
        (f"{{{_NEEDS}, types: Requirement}}", "[1].types"),
        (f"{{{_NEEDS}, reader-options: {{export: a}}}}", "[1].types"),
        (f"{{{_NEEDS}, types: Implementation, reader-options: {{export: a}}}}", "doxygen"),
        (f"{{{_NEEDS}, types: Implementation, repository: code}}", "'repository'"),
    ],
)
def test_an_entry_that_is_not_well_formed_is_refused(
    tmp_path: Path, entry: str, named: str
) -> None:
    """SEG-SREQ-341, SEG-SREQ-406, SEG-SREQ-446: the error names the place or the value
    that is wrong."""
    assert named in refusal(tmp_path, f"{INPUTS}records:\n  - {entry}\n")


@pytest.mark.parametrize("value", ["{}", "[]", "text"])
def test_records_takes_a_list_with_an_entry(tmp_path: Path, value: str) -> None:
    assert "'records'" in refusal(tmp_path, f"{INPUTS}records: {value}\n")


def test_a_run_named_twice_is_refused(tmp_path: Path) -> None:
    text = PROJECT + "  - { input: checks, reader: twister }\n"
    assert "a second time" in refusal(tmp_path, text)


@pytest.mark.parametrize("path", ["/abs/x", "../x", "a/../../x"])
@pytest.mark.parametrize("key", ["export", "source-folder", "source-map"])
def test_a_path_that_leaves_its_input_is_refused(tmp_path: Path, path: str, key: str) -> None:
    """SEG-SREQ-410."""
    keys = {"export": "needs.json", "source-folder": "doc", key: path}
    if key == "source-map":
        del keys["source-folder"]
        keys[key] = f"{{index: {path}}}"
    entry = ", ".join(f"{name}: {value}" for name, value in keys.items())
    text = f"{INPUTS}records:\n  - {{{_NEEDS}, {_REQ}, reader-options: {{{entry}}}}}\n"
    message = refusal(tmp_path, text)
    assert path in message and f"records[1].reader-options.{key}" in message


# ── A file that cannot be made sense of ────────────────────────────────────


@pytest.mark.parametrize("text", ["- a\n- list\n", "namespace: [unterminated\n", "text\n"])
def test_a_file_that_is_no_mapping_is_refused(tmp_path: Path, text: str) -> None:
    assert config.PROJECT_FILE in refusal(tmp_path, text)


@pytest.mark.parametrize("key", ["roles", "inputs", "records"])
def test_a_top_level_value_of_the_wrong_type_is_refused(tmp_path: Path, key: str) -> None:
    assert f"'{key}'" in refusal(tmp_path, f"{NAMESPACE}{key}: text\n")


@pytest.mark.parametrize("key", ["case", "producer", "repositories", "implementation", "locators"])
def test_a_key_of_the_former_configuration_is_refused(tmp_path: Path, key: str) -> None:
    """SEG-SREQ-376."""
    assert f"'{key}'" in refusal(tmp_path, f"{NAMESPACE}{key}: x\n")
