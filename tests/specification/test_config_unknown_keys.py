"""Verification suite for the keys that the configuration loader does not know.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker. A key
that is mistyped, or that belongs to another block, must stop the run. A
dropped key would give a full run that the user did not ask for. Each test
writes a configuration file to a temporary directory and loads it with the
configuration loader, as the command line does before any verb runs. The test
for the command line runs the verb ``case check``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from affirmatrix import config
from affirmatrix.cli import main

from . import capture_support as support
from . import locator_support as locators

#: Every key that a locator of each kind knows, with a value that loads.
KNOWN: dict[str, dict[str, Any]] = {
    "requirements": {**locators.LOCATORS["requirements"], "parent-field": "trace"},
    "test-specifications": {
        **locators.LOCATORS["test-specifications"],
        "types": ["test_case"],
        "doxygen-prefix": "vendor/",
        "path-root": "tests/",
    },
    "implementations": {
        **locators.LOCATORS["implementations"],
        "types": ["impl"],
        "doxygen-prefix": "vendor/",
        "path-root": "include/",
        "need-ids": ["IMPL-ONE"],
    },
    "test-outcomes": {"input": "checks"},
}


def _refused_for(case: Path, key: str, block: str | None = None) -> None:
    """Loading the case raises a configuration error that names the key, and the block if given.

    The key is found as a whole word, so ``need-id`` is not found in a message
    that names ``need-ids``, and ``implementation`` is not found in
    ``test-implementation``. How the message quotes the key is not read.
    """
    with pytest.raises(config.ConfigError) as refused:
        config.load(case)
    message = str(refused.value)
    assert re.search(rf"(?<![\w.-]){re.escape(key)}(?![\w-])", message), (key, message)
    if block is not None:
        assert block in message, (block, message)


@pytest.mark.parametrize("key", ["role", "Inputs", "requirements", "case", "producer"])
def test_a_key_at_the_top_of_the_file_that_is_not_known_is_refused(
    key: str, tmp_path: Path
) -> None:
    """A key at the top of the project layer that the loader does not know is refused.

    A project layer holds the known top-level keys namespace, inputs and
    locators, and one more key at the top: role, Inputs, requirements, case or
    producer, one at a time. Of these, requirements is known only inside locators,
    Inputs differs from inputs by its capital letter, and case and producer are
    keys of the former configuration. Loading each file raises a configuration
    error that names the key. A control without the extra key loads.

    :verifies: SEG-SREQ-376
    :test-id: SEG-TS-419
    """
    assert config.load(locators.write(tmp_path / "control", locators.document()))

    bad = locators.write(tmp_path / "bad", {**locators.document(), key: "x"})
    _refused_for(bad, key)


@pytest.mark.parametrize(
    ("name", "key"), [("code", "path"), ("docs", "tested"), ("checks", "built-from")]
)
def test_a_key_of_an_input_that_is_not_known_is_refused(
    name: str, key: str, tmp_path: Path
) -> None:
    """A key of an input that the loader does not know is refused, naming the input and the key.

    One input gets one more key: a repository the key path, a documentation build
    the key tested and a verification run the key built-from, one at a time. The
    last two are keys that only the other kind knows. Loading each file raises a
    configuration error that names the input and the key. A control without the
    extra key loads.

    :verifies: SEG-SREQ-376
    :test-id: SEG-TS-420
    """
    assert config.load(locators.write(tmp_path / "control", locators.document()))

    project = locators.document()
    project["inputs"][name][key] = "code"
    _refused_for(locators.write(tmp_path / "bad", project), key, f"inputs.{name}")


#: A mistyped key of each kind of locator, and a key that another kind knows.
MISTYPED = {
    "requirements": ["source_map", "parent_field", "doxygen-prefix", "path-root", "need-ids"],
    "test-specifications": [
        "doxygen_prefix",
        "path_root",
        "need-ids",
        "source-folder",
        "parent-field",
    ],
    "implementations": ["doxygen_prefix", "path_root", "need_ids", "need-id", "source-map"],
    "test-outcomes": ["export", "repository"],
}


@pytest.mark.parametrize(
    ("kind", "key"),
    [(kind, key) for kind, keys in MISTYPED.items() for key in keys],
)
def test_a_key_of_a_locator_that_is_not_known_is_refused(
    kind: str, key: str, tmp_path: Path
) -> None:
    """A key of a locator that the loader does not know is refused, naming locator and key.

    A project layer holds one locator with the keys that it needs to load and one
    more key. The extra key is either a mistyped name, such as doxygen_prefix or
    need_ids, or the name of a key that only another kind of locator knows, such
    as need-ids for test specifications or doxygen-prefix for requirements.
    Loading each file raises a configuration error that names the locator by its
    kind and its position, and the key. A control without the extra key loads.

    :verifies: SEG-SREQ-376
    :test-id: SEG-TS-421
    """
    needed = locators.LOCATORS.get(kind, KNOWN["test-outcomes"])
    control = locators.document(**{kind: [needed]})
    assert config.load(locators.write(tmp_path / "control", control))

    bad = locators.document(**{kind: [{**needed, key: "x"}]})
    _refused_for(locators.write(tmp_path / "bad", bad), key, f"locators.{kind}[1]")


def test_a_file_that_holds_only_known_keys_loads(tmp_path: Path) -> None:
    """A project layer that holds only known keys loads, whatever locators it holds.

    A project layer holds every key that the loader knows: at the top, namespace,
    roles, inputs and locators; an input of each kind; and a locator of each kind
    of record with every key of that kind, with source-folder in the requirements
    locator. The file loads. A second file that holds source-map in place of
    source-folder loads too. Neither load raises a configuration error.

    :verifies: SEG-SREQ-376
    :test-id: SEG-TS-422
    """
    requirements = {k: v for k, v in KNOWN["requirements"].items() if k != "source-folder"}
    requirements["source-map"] = {"reqs/alpha": "docs/alpha.sdoc"}
    for name, own in (("source", KNOWN["requirements"]), ("map", requirements)):
        entries = {kind: [entry] for kind, entry in {**KNOWN, "requirements": own}.items()}
        project = {**locators.document(**entries), "roles": ["reviewer"]}
        assert config.load(locators.write(tmp_path / name, project)).locators.requirements


def test_a_mistyped_key_stops_the_command_line_with_exit_status_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A mistyped key stops a verb of the command line with exit status 2, naming the key.

    A configuration holds an implementations block over the fixture, with the
    types {impl}, the prefix of its Doxygen output and the list of need
    identifiers I-LIB-MAX. Running the verb :cmd:`case sync` with that file,
    with the list spelled need-ids, exits with status 0. The same file with the
    key spelled need_ids exits with status 2 and prints a message that names the
    key need_ids. The case holds no record after the second run.

    :verifies: SEG-SREQ-376
    :test-id: SEG-TS-424
    """

    def sync(key: str) -> tuple[int, str, Path]:
        directory = tmp_path / key
        directory.mkdir()
        export = support.export_of(
            directory,
            [
                n
                for n in support.needs_of(
                    support.document_of(support.IMPLEMENTATIONS_EXPORT)
                ).values()
                if n["type"] == "impl"
            ],
            "impls",
        )
        block = support.implementations_block(
            "prefixed-impl",
            export=str(export),
            **{support.KEY_TYPES: ["impl"], support.KEY_PREFIX: "lib-src/", key: ["I-LIB-MAX"]},
        )
        support.configuration(directory, implementations=block, default_repository="lib")
        case = directory / "case"
        main(["case", "init", "--case", str(case)])
        capsys.readouterr()
        status = main(["case", "sync", "--case", str(case)])
        captured = capsys.readouterr()
        return status, captured.out + captured.err, case

    status, text, _ = sync(support.KEY_NEED_IDS)
    assert status == 0, text

    status, text, case = sync("need_ids")
    assert status == 2, text
    assert "need_ids" in text
    assert not (case / "nodes").exists()
