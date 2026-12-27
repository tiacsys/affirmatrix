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
    with pytest.raises(config.ConfigError, match=re.escape(f"locators.{kind}[1]")):
        locators.load(tmp_path / re.sub(r"\W", "_", repr(types)), kind, types=types)


@pytest.mark.parametrize("kind", sorted(locators.LOCATORS))
def test_an_empty_list_of_need_types_is_refused_naming_the_locator(
    kind: str, tmp_path: Path
) -> None:
    """A configuration that names an empty list of need types is refused, naming the locator.

    A file gives the types of one locator as an empty list. This is tried for
    the requirements, the test specifications and the implementations, one
    at a time. Loading the file raises a configuration error that names
    the locator. A control that gives the list [kind] for the same kind loads, and
    the loaded inputs carry the type kind.

    :verifies: SEG-SREQ-341
    :test-id: SEG-TS-325
    """
    assert locators.load(tmp_path / "control", kind, types=["kind"]).types == {"kind"}

    _refused(tmp_path, kind, [])


@pytest.mark.parametrize("kind", sorted(locators.LOCATORS))
def test_need_types_that_are_not_a_list_of_text_are_refused_naming_the_locator(
    kind: str, tmp_path: Path
) -> None:
    """A configuration whose need types are not a list of text is refused, naming the locator.

    A file gives the types of one locator as a list that holds a number, [1],
    or as a text that is no list, test_case. This is tried for the requirements,
    the test specifications and the implementations, one at a time.
    Loading each file raises a configuration error that names the locator. A
    control that gives the list [kind] for the same kind loads.

    :verifies: SEG-SREQ-341
    :test-id: SEG-TS-326
    """
    assert locators.load(tmp_path / "control", kind, types=["kind"]).types == {"kind"}

    _refused(tmp_path, kind, [1])
    _refused(tmp_path, kind, "test_case")
