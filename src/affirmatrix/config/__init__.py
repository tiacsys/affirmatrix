"""The configuration loader — what a case reads, and where it lies on this machine.

The configuration has two layers (ADR-0019). The **project layer** is the file
``affirmatrix.yaml`` in the case root. It holds the decisions of the project: the
namespace, the roles, the inputs by name and kind, and the locators that say
which records come from which input. The **local layer** is the file
``affirmatrix.local.yaml`` beside it. It gives the location of each input on one
machine, and nothing else. The case ignores it.

.. code-block:: yaml

   schema-version: 1
   namespace: https://example.org/water-heater/
   roles: [requirements engineer, software maintainer, test engineer]
   inputs:
     water-heater: { kind: repository }
     docs-build: { kind: docs-build, built-from: [water-heater] }
     checks: { kind: verification-run, tested: water-heater }
   records:
     - input: docs-build
       reader: sphinx-needs
       types:
         userneed: Requirement
         requirement: Requirement
         impl: Implementation
         test_case: TestSpecification
       reader-options:
         export: needs.json
         source-folder: doc
         doxygen: xml
     - input: checks
       reader: twister

An entry of ``records`` is a *locator*. Its common keys mean the same for every
reader: ``input``, ``reader``, ``types`` (what the source calls an item, and the kind of
the record that it becomes), and ``text-in`` and ``code-in`` (the repository of the
text and of the code, for a build from several repositories). ``reader-options``
belongs to the reader. One entry can give records of several kinds, and the loader
carries one locator for each kind.

A path in the project layer (``export``, ``doxygen``, ``source-folder`` and the values of
``source-map``) lies inside an input: ``export`` and ``doxygen`` inside the
documentation build, ``source-folder`` and ``source-map`` inside the repository that the
build was built from. An absolute path there, or one that leaves the input, is
refused. A path of the local layer starts at the folder of that file.

The loader opens no input. An input without a location is data and not an error
(:meth:`Config.location` gives ``None``), because not every command needs every
input. A command that needs it refuses.

No value loaded here reaches a hash preimage. The namespace is a serialization
concern (ADR-0007), and the integrity mechanics are not configurable. So a
configuration never has to be hashed into a package to make one reproducible. The
import layering keeps this structural (``commitment`` never imports ``config``,
directly or transitively); the command line's own test that mutates every
configured value and recomputes is the behavioural evidence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path, PurePosixPath
from types import MappingProxyType

import yaml

#: The project layer: its name in the case root.
PROJECT_FILE = "affirmatrix.yaml"

#: The local layer: its name in the case root.
LOCAL_FILE = "affirmatrix.local.yaml"

#: The version of the schema of both layers. A change that an older loader cannot read, or
#: would read as something else, needs the next number.
SCHEMA_VERSION = 1

#: Where the case root defaults to when the caller names none.
DEFAULT_CASE = Path("case")

#: The need field the requirements reader takes parent links from, when the file names none.
DEFAULT_PARENT_FIELD = "refines"

#: An input name is also the name of a file in a run (``<name>.sha``) and one side of
#: ``NAME=PATH`` on the command line, so it holds no separator and no space.
_INPUT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

#: An absolute IRI that a path can follow: a scheme, an authority, and no query or fragment.
_NAMESPACE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s/?#<>\"{}|\\^`][^\s?#<>\"{}|\\^`]*")


class ConfigError(Exception):
    """The configuration of a case is missing, or cannot be made sense of."""


class MissingConfiguration(ConfigError):
    """The case root holds no project layer."""


class InputKind(StrEnum):
    """What an input is. The values are the spellings of the project layer."""

    REPOSITORY = "repository"
    DOCS_BUILD = "docs-build"
    VERIFICATION_RUN = "verification-run"


#: Reserved for the case of a supplier, and refused until it can be read.
_RESERVED_KINDS = ("safety-bom",)

#: For each kind, the key that names the repository behind the input, if it has one.
_SOURCE_KEY = {
    InputKind.REPOSITORY: None,
    InputKind.DOCS_BUILD: "built-from",
    InputKind.VERIFICATION_RUN: "tested",
}


@dataclass(frozen=True, slots=True)
class Input:
    """One declared input. ``repositories`` is what a build was built from or a run tested.

    A run tested one repository. For an input of the kind ``repository`` it is the
    input's own name.
    """

    name: str
    kind: InputKind
    repositories: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RequirementsLocator:
    """Where Requirements come from: a need export inside a documentation build.

    ``types`` are the need types treated as Requirements. Exactly one of
    ``source_folder`` and ``source_map`` is set, both inside ``repository``, one that the
    build was built from: ``source_folder`` is the directory against which a need's docname and
    doctype resolve to a source file, and ``source_map`` maps a docname to its
    source file. ``parent_field`` is the need field that holds the parent links.
    """

    input: str
    repository: str
    export: str
    types: frozenset[str]
    source_folder: str | None = None
    source_map: Mapping[str, str] | None = None
    parent_field: str = DEFAULT_PARENT_FIELD

    def __post_init__(self) -> None:
        if self.source_map is not None:
            object.__setattr__(self, "source_map", MappingProxyType(dict(self.source_map)))


@dataclass(frozen=True, slots=True)
class ContentLocator:
    """Where Implementations or TestSpecifications come from: an export and Doxygen XML.

    Both lie inside one documentation build. ``repository`` holds the code.
    ``types`` are the need types read, or
    ``None`` for every need. ``doxygen_prefix`` is the text that every path of the
    Doxygen output begins with, and ``path_root`` the path inside the repository
    that goes in front of what is left; both are text, kept as written. ``need_ids``
    narrows the needs of an implementation export to those it names.
    """

    input: str
    repository: str
    export: str
    doxygen: str
    types: frozenset[str] | None = None
    doxygen_prefix: str | None = None
    path_root: str | None = None
    need_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class Locators:
    """For each kind of record, the places it comes from, in the order of the file."""

    requirements: tuple[RequirementsLocator, ...] = ()
    implementations: tuple[ContentLocator, ...] = ()
    test_specifications: tuple[ContentLocator, ...] = ()
    test_outcomes: tuple[str, ...] = ()

    def by_kind(self) -> Mapping[str, tuple[str, ...]]:
        """The input names behind each kind of record."""
        return {
            REQUIREMENT: tuple(one.input for one in self.requirements),
            IMPLEMENTATION: tuple(one.input for one in self.implementations),
            TEST_SPECIFICATION: tuple(one.input for one in self.test_specifications),
            "TestOutcome": self.test_outcomes,
        }


@dataclass(frozen=True, slots=True)
class RequirementsInputs:
    """A :class:`RequirementsLocator` with its export located on this machine.

    ``source_folder`` and ``source_map`` stay relative to the repository, because an
    anchor's path is repository-relative.
    """

    export: Path
    types: frozenset[str]
    source_folder: Path | None = None
    parent_field: str = DEFAULT_PARENT_FIELD
    source_map: Mapping[str, Path] | None = None

    def __post_init__(self) -> None:
        if self.source_map is not None:
            object.__setattr__(self, "source_map", MappingProxyType(dict(self.source_map)))


@dataclass(frozen=True, slots=True)
class SpecificationInputs:
    """A test specification's :class:`ContentLocator`, located on this machine."""

    export: Path
    doxygen: Path
    types: frozenset[str] | None = None
    doxygen_prefix: str | None = None
    path_root: str | None = None


@dataclass(frozen=True, slots=True)
class ImplementationInputs:
    """An implementation's :class:`ContentLocator`, located on this machine.

    Where ``types`` and ``need_ids`` are both set, a need is read when both admit it.
    """

    export: Path
    doxygen: Path
    types: frozenset[str] | None = None
    doxygen_prefix: str | None = None
    path_root: str | None = None
    need_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class Config:
    """The configuration of one case on one machine.

    :implements: SEG-SREQ-117

    ``inputs`` holds the declared inputs by name, and ``locations`` the path of
    each input that has one. ``given`` names the inputs whose location the caller
    gave, which is how a command knows what the operator asked for. ``commits`` holds
    the commit that a repository is read at, where the caller accepted an older
    documentation build; every other repository is read from its working tree.
    ``roles`` is the closed vocabulary an affirmation's role is checked against,
    ``None`` when none is configured, and then every role is accepted.
    ``verdict_rules`` is the file with the rules of the project, or ``None`` when the
    case names none. Then nothing can judge the case.
    """

    namespace: str
    case: Path = DEFAULT_CASE
    roles: frozenset[str] | None = None
    inputs: Mapping[str, Input] = field(default_factory=dict)
    locators: Locators = Locators()
    locations: Mapping[str, Path] = field(default_factory=dict)
    given: frozenset[str] = frozenset()
    commits: Mapping[str, str] = field(default_factory=dict)
    verdict_rules: Path | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "commits", MappingProxyType(dict(self.commits)))
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(self, "locations", MappingProxyType(dict(self.locations)))

    def location(self, name: str) -> Path | None:
        """Where a declared input lies on this machine, or ``None`` when nothing says so.

        :implements: SEG-SREQ-409
        """
        return self.locations.get(name)

    def repository(self, name: str) -> Path | None:
        """The path of the repository of this name, or no repository at all.

        :implements: SEG-SREQ-121

        ``None`` for a name that no input declares, for an input that is not a
        repository, and for a repository without a location. An anchor that names
        one of these is read as having no repository behind it.
        """
        declared = self.inputs.get(name)
        if declared is None or declared.kind is not InputKind.REPOSITORY:
            return None
        return self.location(name)

    def tested(self, runs: Iterable[str]) -> tuple[str, ...]:
        """The repositories that these runs tested, each once, in name order.

        :implements: SEG-SREQ-403
        """
        return tuple(sorted({self.inputs[run].repositories[0] for run in runs}))


#: The kinds of record that a need can become, in the spelling of the case.
REQUIREMENT, IMPLEMENTATION, TEST_SPECIFICATION = (
    "Requirement",
    "Implementation",
    "TestSpecification",
)
_NEED_KINDS = (REQUIREMENT, IMPLEMENTATION, TEST_SPECIFICATION)
_CODE_KINDS = (IMPLEMENTATION, TEST_SPECIFICATION)

_RULES_KEY = "verdict-rules"
_TOP_KEYS = ("schema-version", "namespace", "roles", "inputs", "records", _RULES_KEY)

#: The built-in readers: the kind of input each one reads, and the keys of its entry.
_SPHINX_NEEDS, _TWISTER = "sphinx-needs", "twister"
_READERS = {
    _SPHINX_NEEDS: (
        InputKind.DOCS_BUILD,
        ("input", "reader", "types", "text-in", "code-in", "reader-options"),
    ),
    _TWISTER: (InputKind.VERIFICATION_RUN, ("input", "reader")),
}

#: The options of the reader sphinx-needs, each with the kinds of record that use it.
_NEEDS_OPTIONS = {
    "export": _NEED_KINDS,
    "source-folder": (REQUIREMENT,),
    "source-map": (REQUIREMENT,),
    "parent-field": (REQUIREMENT,),
    "doxygen": _CODE_KINDS,
    "doxygen-prefix": _CODE_KINDS,
    "path-root": _CODE_KINDS,
    "need-ids": (IMPLEMENTATION,),
}


def load(case: Path = DEFAULT_CASE, *, given: Mapping[str, Path] | None = None) -> Config:
    """Read both layers of the configuration of a case.

    :implements: SEG-SREQ-118
    :implements: SEG-SREQ-120
    :implements: SEG-SREQ-125
    :implements: SEG-SREQ-400
    :implements: SEG-SREQ-407

    ``case`` is the case root. ``given`` holds the locations the caller gives, by
    input name; each one wins over the local layer, and a relative one starts at
    the working directory. Raises :class:`MissingConfiguration` when the case root
    holds no project layer, and :class:`ConfigError` when a layer cannot be made
    sense of or a location is given for a name the project layer does not declare.
    """
    given = dict(given or {})
    project = case / PROJECT_FILE
    if not project.is_file():
        raise MissingConfiguration(
            f"{case} holds no {PROJECT_FILE}, so it is no case that affirmatrix can use; "
            "'affirmatrix case init --namespace IRI' creates one"
        )
    values = _read_file(project)
    # First, because a file of another version can hold keys that this one does not know.
    _check_schema_version(values, project)
    _refuse_unknown(values, "the top of the file", _TOP_KEYS)
    inputs = _inputs(values)
    local = case / LOCAL_FILE
    located = _local_locations(local, inputs)
    _refuse_undeclared(given, inputs, "a location is given")
    return Config(
        case=case,
        namespace=_namespace(values),
        roles=_roles(values),
        inputs=inputs,
        locators=_locators(values, inputs),
        locations={**located, **given},
        given=frozenset(given),
        verdict_rules=_verdict_rules(values, case),
    )


def _read_file(path: Path) -> Mapping[str, object]:
    """The mapping a file holds; empty when the file holds nothing."""
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ConfigError(f"{path} is not readable as YAML: {error}") from error
    if loaded is None:
        return {}
    if not isinstance(loaded, Mapping):
        raise ConfigError(f"{path} does not describe a mapping at its top level")
    return loaded


def _check_schema_version(values: Mapping[str, object], path: Path) -> None:
    """Refuse a configuration that does not have the schema of this loader.

    :implements: SEG-SREQ-495
    :implements: SEG-SREQ-496
    """
    value = values.get("schema-version")
    if value is None:
        raise ConfigError(
            f"'schema-version' is required in {path}: this affirmatrix reads "
            f"'schema-version: {SCHEMA_VERSION}'"
        )
    if type(value) is not int or value != SCHEMA_VERSION:
        raise ConfigError(
            f"{path} has the schema version {value!r}, and this affirmatrix reads the "
            f"schema version {SCHEMA_VERSION}"
        )


def _namespace(values: Mapping[str, object]) -> str:
    """The base of every identifier in the case.

    :implements: SEG-SREQ-401
    """
    value = values.get("namespace")
    if value is None:
        raise ConfigError("'namespace' is required: the identifiers of the case start with it")
    return checked_namespace(value)


def checked_namespace(value: object) -> str:
    """The namespace as given, or a refusal when no identifier can start with it.

    :implements: SEG-SREQ-402
    """
    if not isinstance(value, str) or not _NAMESPACE.fullmatch(value):
        raise ConfigError(
            f"the namespace {value!r} must be an absolute address without '?' and '#', "
            "such as https://example.org/water-heater/"
        )
    return value


def _roles(values: Mapping[str, object]) -> frozenset[str] | None:
    """The closed set of roles, or ``None`` when the file names none.

    :implements: SEG-SREQ-124
    """
    roles = values.get("roles")
    if roles is None:
        return None
    if not isinstance(roles, list) or not all(isinstance(role, str) for role in roles):
        raise ConfigError("'roles' must be a list of strings")
    return frozenset(roles)


def _verdict_rules(values: Mapping[str, object], case: Path) -> Path | None:
    """The file with the rules of the project, or ``None`` when the file names none.

    :implements: SEG-SREQ-508
    :implements: SEG-SREQ-509

    The file lies inside the case, also after every symbolic link is resolved. So everybody
    who has the case has the rules that judge it.
    """
    if _RULES_KEY not in values:
        return None
    name = values[_RULES_KEY]
    if not isinstance(name, str) or not name:
        raise ConfigError(f"'{_RULES_KEY}' must be the path of a file in the case, not {name!r}")
    try:
        file = (case / name).resolve(strict=True)
        inside = file.is_file() and file.is_relative_to(case.resolve())
    except (OSError, RuntimeError, ValueError):
        inside = False
    if not inside:
        raise ConfigError(f"'{_RULES_KEY}' names {name!r}, which is not a file in the case {case}")
    return case / name


def named_rules(case: Path, content: bytes) -> Path | None:
    """The file of rules that the text of a project layer names, or ``None``.

    For the project layer of an earlier commit. The function reads only this one key and
    does not check the file. A text that is no project layer names no file.
    """
    try:
        values = yaml.safe_load(content.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError):
        return None
    name = values.get(_RULES_KEY) if isinstance(values, Mapping) else None
    return case / name if isinstance(name, str) and name else None


def _inputs(values: Mapping[str, object]) -> dict[str, Input]:
    """The declared inputs, each checked on its own and then against the others.

    :implements: SEG-SREQ-403
    :implements: SEG-SREQ-404
    :implements: SEG-SREQ-405
    """
    block = values.get("inputs")
    if block is None:
        return {}
    if not isinstance(block, Mapping):
        raise ConfigError("'inputs' must be a mapping of a name to an input")
    inputs = {}
    for name, entry in block.items():
        if not isinstance(name, str) or not _INPUT_NAME.fullmatch(name):
            raise ConfigError(
                f"'inputs' holds the name {name!r}; a name is made of letters, digits, "
                "'.', '_' and '-', and starts with a letter or a digit"
            )
        inputs[name] = _input(name, entry)
    for one in inputs.values():
        for repository in one.repositories:
            behind = inputs.get(repository)
            if behind is None or behind.kind is not InputKind.REPOSITORY:
                raise ConfigError(
                    f"'inputs.{one.name}.{_SOURCE_KEY[one.kind]}' names {repository!r}, "
                    "which is not a declared input of the kind 'repository'"
                )
    return inputs


def _input(name: str, entry: object) -> Input:
    where = f"inputs.{name}"
    if not isinstance(entry, Mapping):
        raise ConfigError(f"'{where}' must be a mapping with a 'kind'")
    spelled = _required_text(entry, where, "kind")
    if spelled in _RESERVED_KINDS:
        raise ConfigError(f"'{where}.kind' {spelled!r} is reserved and cannot be read yet")
    try:
        kind = InputKind(spelled)
    except ValueError:
        raise ConfigError(
            f"'{where}.kind' {spelled!r} is not a kind of input (known: {', '.join(InputKind)})"
        ) from None
    source_key = _SOURCE_KEY[kind]
    _refuse_unknown(entry, f"'{where}'", ("kind", source_key) if source_key else ("kind",))
    if source_key is None:
        repositories = (name,)
    elif kind is InputKind.DOCS_BUILD:
        repositories = _built_from(entry, where)
    else:
        repositories = (_required_text(entry, where, source_key),)
    return Input(name=name, kind=kind, repositories=repositories)


def _built_from(entry: Mapping[str, object], where: str) -> tuple[str, ...]:
    """The repositories that a documentation build was built from: one or more, each once.

    :implements: SEG-SREQ-445
    """
    value = entry.get("built-from")
    if value is None:
        raise ConfigError(f"'{where}.built-from' is required")
    if not isinstance(value, list) or not value or not all(isinstance(i, str) and i for i in value):
        raise ConfigError(
            f"'{where}.built-from' must be a list of the repositories that the build was made "
            f"from, not {value!r}"
        )
    if len(set(value)) != len(value):
        raise ConfigError(f"'{where}.built-from' names a repository a second time: {value!r}")
    return tuple(value)


def _locators(values: Mapping[str, object], inputs: Mapping[str, Input]) -> Locators:
    """The places of every kind of record, from the entries of ``records``.

    :implements: SEG-SREQ-191
    """
    block = values.get("records")
    if block is None:
        return Locators()
    if not isinstance(block, list) or not block:
        raise ConfigError("'records' must be a non-empty list")
    requirements: list[RequirementsLocator] = []
    code: dict[str, list[ContentLocator]] = {kind: [] for kind in _CODE_KINDS}
    outcomes: list[str] = []
    for position, entry in enumerate(block, start=1):
        where = f"records[{position}]"
        if not isinstance(entry, Mapping):
            raise ConfigError(f"'{where}' must be a mapping with an 'input' and a 'reader'")
        reader = _reader(entry, where)
        kind, known = _READERS[reader]
        _refuse_unknown(entry, f"'{where}'", known)
        name = _located_in(entry, where, inputs, kind)
        if reader == _TWISTER:
            if name in outcomes:
                raise ConfigError(f"'{where}' names the input {name!r} a second time")
            outcomes.append(name)
            continue
        types = _types(entry, where)
        options = _needs_options(entry, where, types)
        inside = f"{where}.reader-options"
        text_in = _one_repository(entry, where, "text-in", inputs[name], REQUIREMENT in types)
        code_in = _one_repository(
            entry, where, "code-in", inputs[name], any(kind in types for kind in _CODE_KINDS)
        )
        for record, admitted in types.items():
            if record == REQUIREMENT:
                assert admitted is not None and text_in is not None
                requirements.append(_requirements_locator(name, text_in, admitted, options, inside))
            else:
                assert code_in is not None
                code[record].append(
                    _content_locator(name, code_in, record, admitted, options, inside)
                )
    return Locators(
        requirements=tuple(requirements),
        implementations=tuple(code[IMPLEMENTATION]),
        test_specifications=tuple(code[TEST_SPECIFICATION]),
        test_outcomes=tuple(outcomes),
    )


def _reader(entry: Mapping[str, object], where: str) -> str:
    """The reader an entry names, which must be a built-in one.

    :implements: SEG-SREQ-446
    """
    name = _required_text(entry, where, "reader")
    if name not in _READERS:
        raise ConfigError(
            f"'{where}.reader' {name!r} is not a reader (known: {', '.join(_READERS)})"
        )
    return name


def _located_in(
    entry: Mapping[str, object], where: str, inputs: Mapping[str, Input], kind: InputKind
) -> str:
    """The input a locator names, which must be declared and of the kind its reader reads.

    :implements: SEG-SREQ-406
    """
    name = _required_text(entry, where, "input")
    declared = inputs.get(name)
    if declared is None:
        raise ConfigError(f"'{where}.input' names {name!r}, which 'inputs' does not declare")
    if declared.kind is not kind:
        raise ConfigError(
            f"'{where}.input' names {name!r}, which is of the kind '{declared.kind}'; "
            f"it must be of the kind '{kind}'"
        )
    return name


def _types(entry: Mapping[str, object], where: str) -> dict[str, frozenset[str] | None]:
    """For each kind of record an entry gives, the need types that become it.

    ``None`` stands for every need of the export: the entry then names one kind and no
    type. Requirements always need the types, because every other need of the export
    would become one too.

    :implements: SEG-SREQ-194
    :implements: SEG-SREQ-285
    :implements: SEG-SREQ-341
    """
    value = entry.get("types")
    if value is None:
        raise ConfigError(f"'{where}.types' is required")
    if isinstance(value, str) and value in _CODE_KINDS:
        return {value: None}
    if not isinstance(value, Mapping) or not value:
        raise ConfigError(
            f"'{where}.types' must be a map from a need type to a kind of record, or "
            f"{' or '.join(_CODE_KINDS)} alone for every need of the export, not {value!r}"
        )
    kinds: dict[str, set[str]] = {}
    for name, kind in value.items():
        if not isinstance(name, str) or not name:
            raise ConfigError(f"'{where}.types' holds the need type {name!r}, which is no text")
        if kind not in _NEED_KINDS:
            raise ConfigError(
                f"'{where}.types.{name}' {kind!r} is not a kind of record that a need can "
                f"become (known: {', '.join(_NEED_KINDS)})"
            )
        kinds.setdefault(kind, set()).add(name)
    return {kind: frozenset(names) for kind, names in kinds.items()}


def _needs_options(
    entry: Mapping[str, object], where: str, kinds: Iterable[str]
) -> Mapping[str, object]:
    """The options of the reader sphinx-needs; one that no kind of the entry uses is refused.

    :implements: SEG-SREQ-447
    """
    options = entry.get("reader-options")
    if not isinstance(options, Mapping):
        raise ConfigError(f"'{where}.reader-options' must be a map with an 'export'")
    where = f"'{where}.reader-options'"
    _refuse_unknown(options, where, tuple(_NEEDS_OPTIONS))
    kinds = tuple(kinds)
    for key, value in options.items():
        users = _NEEDS_OPTIONS[key]
        if value is not None and not any(kind in users for kind in kinds):
            raise ConfigError(
                f"{where} holds {key!r}, which is only for {' and '.join(users)}, "
                "and 'types' names no such kind"
            )
    return options


def _one_repository(
    entry: Mapping[str, object], where: str, key: str, build: Input, used: bool
) -> str | None:
    """The repository that holds the text or the code of an entry.

    The entry has to name it only when the build was built from several.

    :implements: SEG-SREQ-448
    """
    name = _optional_text(entry, where, key)
    if name is None:
        if used and len(build.repositories) > 1:
            raise ConfigError(
                f"'{where}.{key}' is required: the build {build.name!r} was built from "
                f"{', '.join(build.repositories)}"
            )
        return build.repositories[0]
    if not used:
        raise ConfigError(f"'{where}.{key}' has no use, because 'types' names no kind for it")
    if name not in build.repositories:
        raise ConfigError(
            f"'{where}.{key}' names {name!r}, but the build {build.name!r} was built from "
            f"{', '.join(build.repositories)}"
        )
    return name


def _requirements_locator(
    name: str,
    repository: str,
    types: frozenset[str],
    options: Mapping[str, object],
    where: str,
) -> RequirementsLocator:
    """Where one set of Requirements comes from.

    :implements: SEG-SREQ-193
    :implements: SEG-SREQ-198
    :implements: SEG-SREQ-284
    :implements: SEG-SREQ-288
    :implements: SEG-SREQ-289

    The options name the source folder or the source map, never both and never
    neither: with both, two rules could place one need, and with neither, none could.
    """
    has_source = options.get("source-folder") is not None
    has_map = options.get("source-map") is not None
    if has_source == has_map:
        raise ConfigError(
            f"exactly one of '{where}.source-folder' and '{where}.source-map' is required"
        )
    return RequirementsLocator(
        input=name,
        repository=repository,
        export=_inner_path(options, where, "export"),
        types=types,
        source_folder=_inner_path(options, where, "source-folder") if has_source else None,
        source_map=_source_map(options, where) if has_map else None,
        parent_field=_parent_field(options, where),
    )


def _content_locator(
    name: str,
    repository: str,
    kind: str,
    types: frozenset[str] | None,
    options: Mapping[str, object],
    where: str,
) -> ContentLocator:
    """Where one set of Implementations or TestSpecifications comes from.

    :implements: SEG-SREQ-195
    :implements: SEG-SREQ-196
    :implements: SEG-SREQ-287
    :implements: SEG-SREQ-348
    """
    return ContentLocator(
        input=name,
        repository=repository,
        export=_inner_path(options, where, "export"),
        doxygen=_inner_path(options, where, "doxygen"),
        types=types,
        doxygen_prefix=_optional_text(options, where, "doxygen-prefix"),
        path_root=_optional_text(options, where, "path-root"),
        need_ids=_need_ids(options, where) if kind == IMPLEMENTATION else None,
    )


def _local_locations(path: Path, inputs: Mapping[str, Input]) -> dict[str, Path]:
    """The locations of the local layer; an entry left open gives none.

    :implements: SEG-SREQ-135
    :implements: SEG-SREQ-407
    :implements: SEG-SREQ-408
    """
    if not path.exists():
        return {}
    values = _read_file(path)
    _refuse_undeclared(values, inputs, f"{path} gives a location")
    result = {}
    for name, value in values.items():
        if value is None:
            continue
        if not isinstance(value, str) or not value:
            raise ConfigError(f"{path}: the location of {name!r} must be a path, not {value!r}")
        result[name] = path.parent / value
    return result


def _refuse_undeclared(names: Iterable[object], inputs: Mapping[str, Input], what: str) -> None:
    """Refuse every name that no input declares, naming the ones that are declared."""
    unknown = [repr(name) for name in names if name not in inputs]
    if unknown:
        raise ConfigError(
            f"{what} for {', '.join(unknown)}, which {PROJECT_FILE} does not declare "
            f"(declared: {', '.join(inputs) or 'none'})"
        )


def _refuse_unknown(block: Mapping[str, object], where: str, known: tuple[str, ...]) -> None:
    """Refuse every key of ``block`` that is not in ``known``, naming each one.

    :implements: SEG-SREQ-376

    ``where`` says where the block stands: ``the top of the file`` or the quoted
    dotted name of a block. The known keys of the block are named too, so the
    reader sees what the loader accepts.
    """
    unknown = [repr(key) for key in block if key not in known]
    if unknown:
        raise ConfigError(
            f"{where} holds the key {', '.join(unknown)}, which the loader does not know "
            f"(known: {', '.join(known)})"
        )


def _required_text(block: Mapping[str, object], where: str, key: str) -> str:
    value = _optional_text(block, where, key)
    if not value:
        raise ConfigError(f"'{where}.{key}' is required")
    return value


def _optional_text(block: Mapping[str, object], where: str, key: str) -> str | None:
    """A string the block may give, ``None`` when it does not; kept exactly as written."""
    value = block.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigError(f"'{where}.{key}' must be a string, not {value!r}")
    return value


def _inner_path(block: Mapping[str, object], where: str, key: str) -> str:
    """A path inside an input; one that is absolute or leads out of the input is refused.

    :implements: SEG-SREQ-410
    """
    return _checked_inner(_required_text(block, where, key), f"'{where}.{key}'")


def _checked_inner(value: str, what: str) -> str:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise ConfigError(
            f"{what} {value!r} must be a relative path that stays inside its input; "
            f"{LOCAL_FILE} says where the input lies"
        )
    return value


def _parent_field(block: Mapping[str, object], where: str) -> str:
    """The need field that holds parent links: the one named, else ``refines``."""
    name = _optional_text(block, where, "parent-field")
    if name is None:
        return DEFAULT_PARENT_FIELD
    if not name:
        raise ConfigError(f"'{where}.parent-field' must not be empty")
    return name


def _source_map(block: Mapping[str, object], where: str) -> dict[str, str]:
    """The map from a need's docname to its source file inside the repository."""
    value = block["source-map"]
    if not isinstance(value, Mapping):
        raise ConfigError(f"'{where}.source-map' must be a mapping of docname to path")
    result: dict[str, str] = {}
    for docname, path in value.items():
        if not isinstance(docname, str) or not isinstance(path, str) or not path:
            raise ConfigError(
                f"'{where}.source-map' entry {docname!r}: {path!r} must be a string docname "
                "and a string path"
            )
        result[docname] = _checked_inner(path, f"'{where}.source-map' entry {docname!r}:")
    return result


def _need_ids(block: Mapping[str, object], where: str) -> frozenset[str] | None:
    """The need identifiers the block lists, ``None`` when it lists none.

    A value that is not a non-empty list of non-empty text is refused, naming
    the block. A null value means the block lists none.

    :implements: SEG-SREQ-357
    :implements: SEG-SREQ-362
    :implements: SEG-SREQ-370
    """
    value = block.get("need-ids")
    if value is None:
        return None
    if not isinstance(value, list) or not value or not all(isinstance(i, str) and i for i in value):
        raise ConfigError(f"'{where}.need-ids' must be a non-empty list of non-empty strings")
    return frozenset(value)


__all__ = [
    "Config",
    "ConfigError",
    "ContentLocator",
    "DEFAULT_CASE",
    "DEFAULT_PARENT_FIELD",
    "IMPLEMENTATION",
    "ImplementationInputs",
    "Input",
    "InputKind",
    "LOCAL_FILE",
    "Locators",
    "MissingConfiguration",
    "PROJECT_FILE",
    "REQUIREMENT",
    "RequirementsInputs",
    "RequirementsLocator",
    "SpecificationInputs",
    "TEST_SPECIFICATION",
    "SCHEMA_VERSION",
    "checked_namespace",
    "load",
]
