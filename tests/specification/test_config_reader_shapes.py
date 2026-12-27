"""Verification suite for the configuration of locators that differ from the first fixture.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. Each
test writes the project layer of a case to a temporary directory and loads it.
The names of the keys and of the loaded attributes are held in one module,
``capture_support``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from affirmatrix import config

from . import capture_support as support
from . import locator_support as locators


def test_the_parent_field_is_carried(tmp_path: Path) -> None:
    """The name of the parent-link field is carried.

    A requirements locator that names the parent field trace is loaded with the
    name trace.

    :verifies: SEG-SREQ-284
    :test-id: SEG-TS-174
    """
    locator = locators.load(tmp_path, "requirements", **{support.KEY_PARENT: "trace"})
    assert support.attribute(locator, support.ATTR_PARENT) == "trace"


def test_the_types_of_test_cases_and_implementations_are_carried(tmp_path: Path) -> None:
    """The need types of the test-case and implementation exports are carried.

    A test-specifications locator names the types test_case and test_manual. An
    implementations locator names the type impl. The loaded locators carry each of
    those sets of types and no other type.

    :verifies: SEG-SREQ-285
    :test-id: SEG-TS-175
    """
    for kind, types in (
        ("test-specifications", ["test_case", "test_manual"]),
        ("implementations", ["impl"]),
    ):
        locator = locators.load(tmp_path / kind, kind, **{support.KEY_TYPES: types})
        assert set(support.attribute(locator, support.ATTR_TYPES)) == set(types)


def test_the_doxygen_prefix_is_carried_for_each_output(tmp_path: Path) -> None:
    """The Doxygen path prefix is carried for each Doxygen output, as written.

    A test-specifications locator gives the prefix tree-root/ and an
    implementations locator gives the prefix lib-src/. The loaded locators carry
    each prefix as the text written, without the directory of the file.

    :verifies: SEG-SREQ-287
    :test-id: SEG-TS-177
    """
    for kind, prefix in (("test-specifications", "tree-root/"), ("implementations", "lib-src/")):
        locator = locators.load(tmp_path / kind, kind, **{support.KEY_PREFIX: prefix})
        assert support.attribute(locator, support.ATTR_PREFIX) == prefix


def test_the_source_map_is_carried(tmp_path: Path) -> None:
    """The map from need docnames to source files is carried.

    A requirements locator maps two docnames, docs/alpha and docs/beta, to the
    files reqs/alpha.sdoc and reqs/beta.sdoc of the repository. The loaded locator
    carries the same two docnames with the same two paths.

    :verifies: SEG-SREQ-288
    :test-id: SEG-TS-178
    """
    mapped = {"docs/alpha": "reqs/alpha.sdoc", "docs/beta": "reqs/beta.sdoc"}
    locator = locators.load(
        tmp_path, "requirements", without=("source-folder",), **{support.KEY_MAP: mapped}
    )
    assert dict(support.attribute(locator, support.ATTR_MAP)) == mapped


def test_a_source_directory_and_a_source_map_exclude_each_other(tmp_path: Path) -> None:
    """A source directory and a source map exclude each other.

    Loading a requirements locator that names a source directory and a source map
    raises the configuration error. So does loading one that names neither. A
    locator that names the source directory only loads, and so does one that
    names the source map only.

    :verifies: SEG-SREQ-289
    :test-id: SEG-TS-179
    """
    mapped = {support.KEY_MAP: {"docs/alpha": "reqs/alpha.sdoc"}}
    assert locators.load(tmp_path / "directory", "requirements")
    assert locators.load(tmp_path / "map", "requirements", without=("source-folder",), **mapped)
    with pytest.raises(config.ConfigError):
        locators.load(tmp_path / "both", "requirements", **mapped)
    with pytest.raises(config.ConfigError):
        locators.load(tmp_path / "neither", "requirements", without=("source-folder",))
