"""Verification suite for the need types that a configuration names.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. A
locator of the configuration can name the need types of its export. A user
who wants every need leaves the key out. Each test writes a configuration file
to a temporary directory and loads it with the configuration loader, as the
command line does before any verb runs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from affirmatrix import config

from . import locator_support as locators


def _refused(tmp_path: Path, kind: str, types: Any) -> None:
    """Loading is refused with an error that names the locator."""
    with pytest.raises(config.ConfigError, match=re.escape("records[1]")):
        locators.load(tmp_path / re.sub(r"\W", "_", repr(types)), kind, types=types)


@pytest.mark.parametrize("kind", sorted(locators.LOCATORS))
def test_no_need_type_at_all_is_refused_naming_the_locator(kind: str, tmp_path: Path) -> None:
    """An entry with no need type at all is refused, naming the entry.

    A file gives the types of one entry as an empty map, and as an empty list. This is tried for
    the requirements, the test specifications and the implementations, one
    at a time. Loading the file raises a configuration error that names
    the entry. A control that maps the need type kind to the same kind of record loads, and
    the loaded inputs carry the type kind.

    :verifies: SEG-SREQ-341
    :test-id: SEG-TS-325
    """
    assert locators.load(tmp_path / "control", kind, types=["kind"]).types == {"kind"}

    _refused(tmp_path, kind, {})
    _refused(tmp_path, kind, [])


@pytest.mark.parametrize("kind", sorted(locators.LOCATORS))
def test_need_types_that_are_no_map_to_a_kind_are_refused_naming_the_locator(
    kind: str, tmp_path: Path
) -> None:
    """Need types that are no map from text to a kind of record are refused, naming the entry.

    A file gives the types of one entry as a map from a number, as a map to a word
    that is no kind of record, or as the text test_case. This is tried for the requirements,
    the test specifications and the implementations, one at a time.
    Loading each file raises a configuration error that names the locator. A
    control that maps the need type kind to the same kind of record loads.

    :verifies: SEG-SREQ-341
    :test-id: SEG-TS-326
    """
    assert locators.load(tmp_path / "control", kind, types=["kind"]).types == {"kind"}

    _refused(tmp_path, kind, {1: "Implementation"})
    _refused(tmp_path, kind, {"req": "requirement"})
    _refused(tmp_path, kind, "test_case")
