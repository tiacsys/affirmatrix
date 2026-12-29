"""Verification suite for the key ``verdict-rules`` in the configuration of a case.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. The tests
write the two layers of a configuration as files and give them to the loader.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import case_configuration
from affirmatrix import config

from .project_rules_support import KEY, LENIENT, RULES_FILE, name_rules, write_rules

not_carried = pytest.mark.xfail(
    strict=True, raises=config.ConfigError, reason="the loader does not know the key verdict-rules"
)


def _case(tmp_path: Path) -> Path:
    """A case with a configuration, which names no rules."""
    source = tmp_path / "source"
    source.mkdir()
    case_configuration.write(tmp_path / "case", repositories={"source": source})
    return tmp_path / "case"


@not_carried
def test_the_loader_carries_the_file_of_rules_that_the_project_layer_names(tmp_path: Path) -> None:
    """The loader carries the file that the project layer names as the rules of the case.

    A case holds a file of rules in a folder of its own. While the project layer does not
    name the file, the loader carries no rules. Then the project layer names it with a path
    from the root of the case. The loader carries this file. It also accepts a symbolic link
    in the case that leads to a file in the same case.

    :verifies: SEG-SREQ-508
    :test-id: SEG-TS-695
    """
    case = _case(tmp_path)
    path = write_rules(case, LENIENT)
    assert getattr(config.load(case), "verdict_rules", None) is None

    name_rules(case, RULES_FILE)
    assert config.load(case).verdict_rules.samefile(path)

    (case / "linked.lp").symlink_to(path)
    name_rules(case, "linked.lp")
    assert config.load(case).verdict_rules.samefile(path)


@not_carried
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("rules/absent.lp", id="absent-file"),
        pytest.param("rules", id="folder"),
        pytest.param("../outside/project.lp", id="parent-folder"),
        pytest.param("{outside}/project.lp", id="absolute-path-outside"),
        pytest.param("leaves.lp", id="link-to-a-file-outside"),
        pytest.param("leaving/project.lp", id="folder-that-is-a-link-outside"),
        pytest.param("chain.lp", id="link-to-a-link-outside"),
        pytest.param("dangling.lp", id="link-to-nothing"),
        pytest.param("", id="empty-text"),
        pytest.param(None, id="no-value"),
        pytest.param(7, id="number"),
        pytest.param([RULES_FILE], id="list"),
    ],
)
def test_rules_that_are_no_file_in_the_case_are_refused(tmp_path: Path, name: object) -> None:
    """The loader refuses a configuration whose rules are not an existing file in the case.

    A folder beside the case holds a file of rules, and some symbolic links in the case
    lead to it. The loader accepts a file in the case. Then the key names one of these: an
    absent file, a folder, the file outside with a relative or with an absolute path, a link
    to this file, a file in a linked folder, a link to such a link, a link to nothing, an
    empty text, no value, a number or a list. The loader refuses each configuration. The
    message holds the key and the path that the key gives.

    :verifies: SEG-SREQ-509
    :test-id: SEG-TS-696
    """
    case = _case(tmp_path)
    write_rules(case, LENIENT)
    outside = tmp_path / "outside"
    write_rules(outside, LENIENT, "project.lp")
    (case / "leaves.lp").symlink_to(outside / "project.lp")
    (case / "chain.lp").symlink_to(case / "leaves.lp")
    (case / "leaving").symlink_to(outside)
    (case / "dangling.lp").symlink_to(case / "nothing.lp")
    if isinstance(name, str):
        name = name.format(outside=outside)
    name_rules(case, RULES_FILE)
    config.load(case)
    name_rules(case, name)

    with pytest.raises(config.ConfigError) as refused:
        config.load(case)

    message = str(refused.value)
    assert KEY in message
    if isinstance(name, str) and name:
        assert name in message


def test_the_local_layer_cannot_name_rules(tmp_path: Path) -> None:
    """The loader refuses a local layer that names rules.

    A case holds a file of rules. The project layer does not name it, and the local layer
    does. The loader refuses the configuration, and the message holds the key.

    :verifies: SEG-SREQ-407
    :test-id: SEG-TS-697
    """
    case = _case(tmp_path)
    write_rules(case, LENIENT)
    config.load(case)
    case_configuration.edit(case, lambda _, local: local.update({KEY: RULES_FILE}))

    with pytest.raises(config.ConfigError, match=KEY):
        config.load(case)
