"""Shared helpers of the verification suites for the configuration of a case.

Not a specification. A test describes one locator by its keys, and this module
writes a case whose project layer holds that locator and the inputs it needs.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

import case_configuration
from affirmatrix import config

NAMESPACE = "https://example.org/case/"

#: The three kinds of record that come from a documentation build, with the keys
#: that a locator of each kind needs to load.
LOCATORS: dict[str, dict[str, Any]] = {
    "requirements": {
        "input": "docs",
        "export": "needs/requirements.json",
        "types": ["req"],
        "source-folder": "reqs",
    },
    "test-specifications": {
        "input": "docs",
        "export": "needs/test-cases.json",
        "doxygen": "xml/tests",
    },
    "implementations": {
        "input": "docs",
        "export": "needs/implementations.json",
        "doxygen": "xml/impl",
    },
}
DOXYGEN_KINDS = ("test-specifications", "implementations")

#: The attribute of the loaded locators for each kind of record.
ATTRIBUTES = {
    "requirements": "requirements",
    "test-specifications": "test_specifications",
    "implementations": "implementations",
}


def document(**blocks: list[Any]) -> dict[str, Any]:
    """A project layer with one repository, a build of it, a run over it and these entries.

    A block is a kind of :data:`LOCATORS`, or ``test-outcomes``, with its entries. An
    entry that is no mapping goes into the file as it is.
    """
    records = []
    for block, entries in blocks.items():
        for one in entries:
            if not isinstance(one, dict):
                records.append(one)
            elif block == "test-outcomes":
                records.append({"reader": "twister", **one})
            else:
                records.append(case_configuration.entry(block, one))
    project = {
        "schema-version": 1,
        "namespace": NAMESPACE,
        "inputs": {
            "code": {"kind": "repository"},
            "docs": {"kind": "docs-build", "built-from": ["code"]},
            "checks": {"kind": "verification-run", "tested": "code"},
        },
    }
    if records:
        project["records"] = records
    return project


def write(case: Path, project: dict[str, Any], local: dict[str, Any] | None = None) -> Path:
    """Write the layers of a case, as they are, and return the case root."""
    case.mkdir(parents=True, exist_ok=True)
    (case / "affirmatrix.yaml").write_text(yaml.safe_dump(project), encoding="utf-8")
    if local is not None:
        (case / "affirmatrix.local.yaml").write_text(yaml.safe_dump(local), encoding="utf-8")
    return case


def load(case: Path, kind: str, *, without: tuple[str, ...] = (), **keys: Any) -> Any:
    """The one locator of ``kind`` that the loader carries, with ``keys`` over the needed ones."""
    entry = {**LOCATORS[kind], **keys}
    entry = {key: value for key, value in entry.items() if key not in without}
    loaded = config.load(write(case, document(**{kind: [entry]})))
    (locator,) = getattr(loaded.locators, ATTRIBUTES[kind])
    return locator
