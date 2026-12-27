"""Verification suite for the path root and the need types of the configuration loader.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. A
specifications block or an implementations block can carry a path root: a
directory inside the repository that is put in front of each Doxygen path. A
reader block can also name need types, and the loader refuses a type that is empty
text and treats a null list of types as not given. Each test writes a
configuration file to a temporary directory and loads it with the configuration
loader, as the command line does before any verb runs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from affirmatrix import config

from . import capture_support as support
from . import locator_support as locators


def _root(locator: Any) -> Any:
    return getattr(locator, support.ATTR_PATH_ROOT)


@pytest.mark.parametrize("kind", locators.DOXYGEN_KINDS)
def test_the_loader_carries_the_path_root_of_a_doxygen_locator(kind: str, tmp_path: Path) -> None:
    """The loader carries the path root of a test-specifications and of an implementations locator.

    A file gives the key path-root as include/ in one locator, the test-specifications
    locator or the implementations locator, one at a time. The loaded inputs of that
    locator carry a path root that is the text include, with or without its
    trailing separator. The text is the one the file gives. It does not begin with
    the directory of the file, so it is not resolved against it. A file that does
    not give the key, one that gives it as the empty text and one that gives it
    as null load, and the loaded path root is then empty or none, the same in
    each of the three cases.

    :verifies: SEG-SREQ-348
    :test-id: SEG-TS-374
    """
    given = locators.load(tmp_path / "given", kind, **{support.KEY_PATH_ROOT: "include/"})
    root = _root(given)
    assert isinstance(root, str)
    assert root.rstrip("/") == "include"
    assert str(tmp_path) not in root

    absent = _root(locators.load(tmp_path / "absent", kind))
    empty = _root(locators.load(tmp_path / "empty", kind, **{support.KEY_PATH_ROOT: ""}))
    null = _root(locators.load(tmp_path / "null", kind, **{support.KEY_PATH_ROOT: None}))
    assert not absent and not empty and not null


@pytest.mark.parametrize("kind", locators.DOXYGEN_KINDS)
@pytest.mark.parametrize("value", [7, ["include"], {"dir": "include"}, True])
def test_a_path_root_that_is_not_text_is_refused_naming_the_locator(
    kind: str, value: Any, tmp_path: Path
) -> None:
    """A path root that is not text is refused, naming the locator.

    A file gives the key path-root as a number, a list, an object or a boolean in
    one locator, the test-specifications or the implementations locator, one at a
    time. Loading the file raises a configuration error that names the locator. A
    control that gives the text include/ for the same kind loads.

    :verifies: SEG-SREQ-348
    :test-id: SEG-TS-375
    """
    assert (
        locators.load(tmp_path / "control", kind, **{support.KEY_PATH_ROOT: "include/"}) is not None
    )

    with pytest.raises(config.ConfigError, match=re.escape(f"locators.{kind}[1]")):
        locators.load(tmp_path / "bad", kind, **{support.KEY_PATH_ROOT: value})


@pytest.mark.parametrize("kind", sorted(locators.LOCATORS))
@pytest.mark.parametrize("types", [[""], ["impl", ""]])
def test_a_need_type_that_is_empty_text_is_refused_naming_the_locator(
    kind: str, types: list[str], tmp_path: Path
) -> None:
    """A configuration whose need types hold an empty text is refused, naming the locator.

    A file gives the types of one locator as the list that holds only the
    empty text, or as the list impl and the empty text. This is tried for the
    requirements, the test-specifications and the implementations locator,
    one at a time. Loading each file raises a configuration error that names the
    locator. A control that gives the list impl for the same kind loads, and the
    loaded inputs carry the type impl.

    :verifies: SEG-SREQ-341
    :test-id: SEG-TS-376
    """
    control = locators.load(tmp_path / "control", kind, types=["impl"])
    assert control.types == {"impl"}

    with pytest.raises(config.ConfigError, match=re.escape(f"locators.{kind}[1]")):
        locators.load(tmp_path / "bad", kind, types=types)


@pytest.mark.parametrize("kind", locators.DOXYGEN_KINDS)
def test_null_need_types_of_a_doxygen_locator_are_not_given(kind: str, tmp_path: Path) -> None:
    """Null need types on a test-specifications or an implementations locator are not given.

    A file gives the key types of one locator, the test-specifications or the
    implementations locator, with no value, so that it is null. Loading the file
    succeeds, and the loaded inputs carry no need types: the same as the inputs
    loaded from a file that does not give the key. A control that gives the list
    impl carries the type impl.

    :verifies: SEG-SREQ-369
    :test-id: SEG-TS-377
    """
    null = locators.load(tmp_path / "null", kind, types=None)
    absent = locators.load(tmp_path / "absent", kind)
    assert null.types is None
    assert absent.types is None
    assert locators.load(tmp_path / "control", kind, types=["impl"]).types == {"impl"}


def test_null_need_types_of_the_requirements_locator_are_still_refused(tmp_path: Path) -> None:
    """Null need types on the requirements locator are refused, naming the locator.

    A file gives the key types of the requirements locator with no value, so that it
    is null. Loading the file raises a configuration error that names the locator,
    because the requirements locator needs its types. A control that gives the list
    req loads.

    :verifies: SEG-SREQ-341
    :test-id: SEG-TS-378
    """
    assert locators.load(tmp_path / "control", "requirements", types=["req"])

    with pytest.raises(config.ConfigError, match=re.escape("locators.requirements[1]")):
        locators.load(tmp_path / "null", "requirements", types=None)
