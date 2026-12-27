"""Verification suite for the list of need identifiers of the implementations locator.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The
implementations locator of the configuration can list the identifiers of the
implementation needs that the readers use. A user who wants every need leaves
the key out. Each test writes a configuration file to a temporary directory and
loads it with the configuration loader, as the command line does before any
verb runs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from affirmatrix import config

from . import capture_support as support
from . import locator_support as locators


def _load(case: Path, kind: str = "implementations", **keys: Any) -> Any:
    """The one locator of ``kind`` with ``keys``, as the loader carries it."""
    return locators.load(case, kind, **keys)


def _need_ids(locator: Any) -> Any:
    return getattr(locator, support.ATTR_NEED_IDS)


def test_the_loader_carries_the_list_of_need_identifiers(tmp_path: Path) -> None:
    """The loader carries the list of need identifiers of the implementations locator.

    A file gives the key need-ids in the implementations locator as the list
    IMPL-ONE, IMPL-TWO. The loaded inputs of the implementations locator carry the
    identifiers IMPL-ONE and IMPL-TWO and no others. A file that gives the same
    list in another order, and one that gives an identifier twice, carry the same
    identifiers. A file that does not give the key loads, and its loaded inputs
    carry no list at all, which is not the same as an empty list.

    :verifies: SEG-SREQ-357
    :test-id: SEG-TS-415
    """
    absent = _need_ids(_load(tmp_path / "absent"))
    assert absent is None

    given = _load(tmp_path / "given", **{support.KEY_NEED_IDS: ["IMPL-ONE", "IMPL-TWO"]})
    assert set(_need_ids(given)) == {"IMPL-ONE", "IMPL-TWO"}

    for name, ids in (
        ("reversed", ["IMPL-TWO", "IMPL-ONE"]),
        ("twice", ["IMPL-ONE", "IMPL-TWO", "IMPL-ONE"]),
    ):
        other = _load(tmp_path / name, **{support.KEY_NEED_IDS: ids})
        assert set(_need_ids(other)) == {"IMPL-ONE", "IMPL-TWO"}, name


@pytest.mark.parametrize(
    "value",
    [[], [1], [""], ["IMPL-ONE", ""], ["IMPL-ONE", 2], "IMPL-ONE", {"IMPL-ONE": 1}, 7, True],
    ids=[
        "empty",
        "number",
        "empty-text",
        "text-and-empty",
        "text-and-number",
        "bare",
        "map",
        "int",
        "bool",
    ],
)
def test_need_identifiers_that_are_empty_or_not_text_are_refused_naming_the_locator(
    value: Any, tmp_path: Path
) -> None:
    """A list of need identifiers that is empty or not a list of non-empty text is refused.

    A file gives the key need-ids in the implementations locator as the empty
    list, as a list that holds a number, as a list that holds the empty text,
    as a list of one good identifier and the empty text, as a list of one good
    identifier and a number, as one text that is no list, as an object, as a
    number or as a boolean, one at a time. Loading each file raises a
    configuration error that names the locator locators.implementations[1]. A control
    that gives the list IMPL-ONE loads.

    :verifies: SEG-SREQ-362
    :test-id: SEG-TS-416
    """
    assert _load(tmp_path / "control", **{support.KEY_NEED_IDS: ["IMPL-ONE"]}) is not None

    with pytest.raises(config.ConfigError, match=re.escape("locators.implementations[1]")):
        _load(tmp_path / "bad", **{support.KEY_NEED_IDS: value})


def test_a_null_list_of_need_identifiers_is_a_list_that_is_not_given(tmp_path: Path) -> None:
    """A null list of need identifiers is the same as a list that is not given.

    A file gives the key need-ids in the implementations locator with no value, so
    that the value is null. The file loads, and its loaded inputs carry what the
    inputs of a file without the key carry. A control that gives the list
    IMPL-ONE carries that identifier. The null key does not narrow the
    needs: it is not read as an empty list, which would be refused.

    :verifies: SEG-SREQ-370
    :test-id: SEG-TS-417
    """
    absent = _need_ids(_load(tmp_path / "absent"))
    null = _need_ids(_load(tmp_path / "null", **{support.KEY_NEED_IDS: None}))
    assert null == absent
    assert null is None

    control = _load(tmp_path / "control", **{support.KEY_NEED_IDS: ["IMPL-ONE"]})
    assert _need_ids(control) is not None


@pytest.mark.parametrize("block", ["requirements", "test-specifications"])
def test_the_list_of_need_identifiers_is_refused_outside_the_implementations_block(
    block: str, tmp_path: Path
) -> None:
    """The key need-ids is refused in the requirements and in the test-specifications locator.

    A file gives the key need-ids with the list IMPL-ONE in the requirements
    locator, or in the test-specifications locator, one at a time. The key is known only
    in the implementations locator, so loading each file raises a configuration
    error that names the locator that holds the key and names the key need-ids. A
    control that gives the same list in the implementations locator loads.

    :verifies: SEG-SREQ-376
    :test-id: SEG-TS-418
    """
    assert _load(tmp_path / "control", **{support.KEY_NEED_IDS: ["IMPL-ONE"]}) is not None

    with pytest.raises(config.ConfigError) as refused:
        _load(tmp_path / "bad", block, **{support.KEY_NEED_IDS: ["IMPL-ONE"]})
    assert f"locators.{block}[1]" in str(refused.value)
    assert support.KEY_NEED_IDS in str(refused.value)
