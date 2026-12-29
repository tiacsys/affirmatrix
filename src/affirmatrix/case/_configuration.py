"""The text of the configuration files that a case begins with.

The configuration loader reads these files and writes none. The affirmation store
is the only component that writes into a case (ADR-0008), so their first text
stands here.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

import yaml

from affirmatrix.case._errors import AffirmationStoreError
from affirmatrix.config import LOCAL_FILE, SCHEMA_VERSION

#: The file that tells git what the repository of the case ignores.
IGNORE_FILE = ".gitignore"

#: What the ignore file gets: the local layer is true on one machine only.
IGNORED = f"# The locations of the inputs on this machine\n/{LOCAL_FILE}\n"

_PROJECT = """\
# What this case reads. Commit a change here like any other act on the case.
# The reference of the configuration in the manual explains every key.

# The version of the schema of this file and of affirmatrix.local.yaml.
schema-version: {version}

# The identifiers of this case start with this address.
namespace: {namespace}
"""

#: Where a new case has its rules. The project can move the file.
RULES_FILE = "rules/verdict.lp"

#: The entry of the project layer that names the rules of the case.
RULES_ENTRY = f"verdict-rules: {RULES_FILE}"

_RULES = f"""
# The rules that decide what is satisfied and what blocks a proof. They belong to this
# project: read them, and change them where the project decides something else.
{RULES_ENTRY}
"""

_LOCAL = """\
# Where the inputs of this case lie on this machine. Do not commit this file.
# A relative path starts at the folder of this file.
"""


def project_layer(namespace: str, *, rules: bool = False) -> bytes:
    """The project layer of a new case: its schema version, its namespace, and no input yet.

    :implements: SEG-SREQ-497

    With ``rules`` it also names :data:`RULES_FILE` as the rules of the case.
    """
    text = _PROJECT.format(version=SCHEMA_VERSION, namespace=_scalar(namespace))
    return (text + _RULES if rules else text).encode("utf-8")


def names_in(text: str, path: Path) -> frozenset[str]:
    """The input names that the text of a local layer holds, located or open."""
    try:
        held = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise AffirmationStoreError(f"{path} is not readable as YAML: {error}") from error
    if held is None:
        return frozenset()
    if not isinstance(held, dict):
        raise AffirmationStoreError(f"{path} does not describe a mapping of names to paths")
    return frozenset(str(name) for name in held)


def with_open_entries(held: str, names: Iterable[str]) -> bytes:
    """The text of a local layer with one open entry more for each name."""
    text = held or _LOCAL
    if not text.endswith("\n"):
        text += "\n"
    return (text + "".join(f"{_scalar(name)}:\n" for name in names)).encode("utf-8")


def _scalar(value: str) -> str:
    """The text as a YAML scalar, quoted only when YAML reads the bare text as something else."""
    try:
        plain = yaml.safe_load(value) == value
    except yaml.YAMLError:
        plain = False
    return value if plain else json.dumps(value)
