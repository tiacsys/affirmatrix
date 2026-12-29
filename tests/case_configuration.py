"""Write the configuration of a case for a test.

Not a specification. A test describes its inputs with the absolute paths of its
own files, because that is what a fixture has. This module turns such a
description into the two layers that a case holds: the project layer with names
and paths inside an input, and the local layer with the location of each input.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

from affirmatrix import config, satisfaction

PROJECT = "affirmatrix.yaml"
LOCAL = "affirmatrix.local.yaml"
NAMESPACE = "https://affirmatrix.dev/case"
#: Where the case of a test has its rules, as after ``case init``.
RULES = "rules/verdict.lp"

#: The kind of record that each block of a test describes.
KINDS = {
    "requirements": "Requirement",
    "specifications": "TestSpecification",
    "test-specifications": "TestSpecification",
    "implementations": "Implementation",
}

#: The keys of an entry that mean the same for every reader. The others are its options.
_COMMON = ("input", "text-in", "code-in")


def entry(block: str, keys: Mapping[str, Any]) -> dict[str, Any]:
    """The entry of ``records`` for one kind of record that comes from sphinx-needs.

    ``types`` is a list of need types here, and all of them become the one kind.
    Without it, every need of the export does. A value that is no such list goes into
    the entry as it is, for the tests of a refusal.
    """
    kind = KINDS[block]
    types = keys.get("types", kind)
    if isinstance(types, list) and types:
        types = dict.fromkeys(types, kind)
    result = {"reader": "sphinx-needs", "types": types}
    result.update({key: value for key, value in keys.items() if key in _COMMON})
    result["reader-options"] = {
        key: value for key, value in keys.items() if key not in (*_COMMON, "types")
    }
    return result


def entries_of(project: Mapping[str, Any], block: str) -> list[dict[str, Any]]:
    """The entries of a project layer that give only records of this block's kind."""
    kind = KINDS[block]
    found = []
    for one in project["records"]:
        types = one.get("types")
        kinds = set(types.values()) if isinstance(types, Mapping) else {types}
        if kinds == {kind}:
            found.append(one)
    return found


def write(
    case: Path,
    *,
    repositories: Mapping[str, Path | str | None] | None = None,
    requirements: Mapping[str, Any] | None = None,
    specifications: Mapping[str, Any] | None = None,
    implementations: Mapping[str, Any] | None = None,
    repository: str | None = None,
    runs: Mapping[str, Path | str | None] | None = None,
    tested: str | None = None,
    roles: Iterable[str] | None = None,
    namespace: str = NAMESPACE,
    rules: bool = True,
) -> Path:
    """Write both layers into ``case`` and return the path of the project layer.

    A block holds ``export``, ``doxygen`` and the other keys of its entry (see :func:`entry`). Its
    paths are absolute. Its own ``repository``, or the default one, is the
    repository that its documentation build was built from. The build is named
    ``<block>-docs``. ``runs`` maps the name of a run to its location, and
    ``tested`` names the repository of every run. A location of ``None`` is left
    out of the local layer. The case gets the starter rules, unless ``rules`` is false.
    """
    inputs: dict[str, Any] = {name: {"kind": "repository"} for name in repositories or {}}
    locations: dict[str, Path | str | None] = dict(repositories or {})
    records: list[dict[str, Any]] = []
    for key, block in (
        ("requirements", requirements),
        ("specifications", specifications),
        ("implementations", implementations),
    ):
        if block is None:
            continue
        keys = dict(block)
        source = keys.pop("repository", repository)
        build = f"{key}-docs"
        inputs[build] = {"kind": "docs-build", "built-from": [source]}
        base = _common([keys[name] for name in ("export", "doxygen") if name in keys])
        if base is not None:
            locations[build] = base
        keys = _inside(keys, base, locations.get(source))
        records.append(entry(key, {"input": build, **keys}))
    project: dict[str, Any] = {"schema-version": 1, "namespace": namespace, "inputs": inputs}
    if records:
        project["records"] = records
    if roles is not None:
        project["roles"] = list(roles)
    case.mkdir(parents=True, exist_ok=True)
    if rules:
        project["verdict-rules"] = RULES
        (case / RULES).parent.mkdir(exist_ok=True)
        (case / RULES).write_bytes(satisfaction.starter_rules().content)
    _dump(case / PROJECT, project)
    _dump(case / LOCAL, {name: str(path) for name, path in locations.items() if path is not None})
    if runs:
        assert tested is not None
        declare_runs(case, runs, tested=tested)
    return case / PROJECT


def repositories(*, tested: str | None = None, **paths: Path) -> config.Config:
    """A configuration in memory of these repositories, and of one run that ``tested`` one."""
    inputs = {name: config.Input(name, config.InputKind.REPOSITORY, (name,)) for name in paths}
    if tested is not None:
        inputs["run"] = config.Input("run", config.InputKind.VERIFICATION_RUN, (tested,))
    return config.Config(
        namespace=NAMESPACE,
        inputs=inputs,
        locations=paths,
        locators=config.Locators(test_outcomes=() if tested is None else ("run",)),
    )


def declare_runs(case: Path, runs: Mapping[str, Path | str | None], *, tested: str) -> None:
    """Make the case declare exactly these runs, each with its location if it has one."""

    def change(project: dict[str, Any], local: dict[str, Any]) -> None:
        inputs = project["inputs"]
        for name in [name for name, one in inputs.items() if one["kind"] == "verification-run"]:
            del inputs[name]
            local.pop(name, None)
        for name, path in runs.items():
            inputs[name] = {"kind": "verification-run", "tested": tested}
            if path is not None:
                local[name] = str(path)
        records = [one for one in project.get("records", []) if one["reader"] != "twister"]
        records += [{"input": name, "reader": "twister"} for name in runs]
        project.pop("records", None)
        if records:
            project["records"] = records

    edit(case, change)


def edit(case: Path, change: Callable[[dict[str, Any], dict[str, Any]], None]) -> None:
    """Load both layers, let ``change`` edit them in place, and write them again."""
    project = yaml.safe_load((case / PROJECT).read_text(encoding="utf-8"))
    local = {}
    if (case / LOCAL).exists():
        local = yaml.safe_load((case / LOCAL).read_text(encoding="utf-8")) or {}
    change(project, local)
    _dump(case / PROJECT, project)
    _dump(case / LOCAL, local)


def _dump(path: Path, values: Mapping[str, Any]) -> None:
    path.write_text(yaml.safe_dump(dict(values), sort_keys=False), encoding="utf-8")


def _common(paths: list[Any]) -> str | None:
    """The directory that holds every one of these paths, or ``None`` for no absolute path."""
    if not paths or not all(isinstance(path, str) and os.path.isabs(path) for path in paths):
        return None
    return os.path.commonpath([os.path.dirname(path) for path in paths])


def _inside(entry: dict[str, Any], base: str | None, root: Path | str | None) -> dict[str, Any]:
    """The entry with each absolute path made relative to the input that holds it."""
    for key in ("export", "doxygen"):
        if base is not None and key in entry:
            entry[key] = os.path.relpath(entry[key], base)
    if root is not None:
        if isinstance(entry.get("source-folder"), str):
            entry["source-folder"] = _below(entry["source-folder"], root)
        if isinstance(entry.get("source-map"), Mapping):
            entry["source-map"] = {
                name: _below(path, root) for name, path in entry["source-map"].items()
            }
    return entry


def _below(path: Any, root: Path | str) -> Any:
    if not isinstance(path, str) or not os.path.isabs(path):
        return path
    return os.path.relpath(path, root)
