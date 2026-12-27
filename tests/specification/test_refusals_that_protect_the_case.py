"""Verification suite for commands that must not harm a case, or call a damaged case healthy.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The tests work in
a workspace of the water-heater example (see ``heater_support``), with the case synced.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from . import heater_support as support

pytestmark = pytest.mark.build_records

REVIEWER = ["--role", "software maintainer", "--reason", "ok"]


@pytest.fixture
def heater(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    """A workspace of the example in its first state, with the case synced."""
    return support.open_case(tmp_path, monkeypatch, capsys)


@pytest.mark.parametrize(
    "command",
    [["edge", "affirm", *REVIEWER], ["edge", "withdraw", *REVIEWER], ["case", "remove"]],
    ids=["edge affirm", "edge withdraw", "case remove"],
)
def test_a_verb_that_changes_links_needs_a_selector(
    command: list[str], heater: Path, capsys
) -> None:
    """A verb that changes links does nothing when no link is selected.

    The case of the example holds links, and the links of one need are affirmed.
    :cmd:`edge affirm`, :cmd:`edge withdraw` and :cmd:`case remove` run with no selector.
    Each exits with status 2, and the output says that a selector is needed. Every file
    of the case is as before.

    :verifies: SEG-SREQ-104
    :verifies: SEG-SREQ-075
    :test-id: SEG-TS-646
    """
    assert support.run(capsys, "edge", "affirm", "--below", "WH-NEED-1", *REVIEWER)[0] == 0
    before = support.files(heater / "case")
    assert any(name.startswith("edges/") for name in before)

    status, text = support.run(capsys, *command)

    assert status == 2
    assert "selector" in text
    assert support.files(heater / "case") == before


def test_case_check_reports_records_that_it_cannot_read(heater: Path, capsys) -> None:
    """case check says that a record cannot be read, and does not count the case as empty.

    :cmd:`case check` on the case of the example exits with status 0 and counts its
    records. Then one node record gets a value that its schema does not allow.
    :cmd:`case check` exits with status 1. The text names the file and the record, and
    has no line with record counts. The machine-readable form gives the same reason
    and no counts. :cmd:`graph check` exits with status 2 and gives the same reason.

    :verifies: SEG-SREQ-466
    :verifies: SEG-SREQ-211
    :test-id: SEG-TS-647
    """
    status, text = support.run(capsys, "case", "check")
    assert status == 0
    assert "record counts: nodes" in text
    path = heater / "case" / "nodes" / "requirements.jsonld"
    document = json.loads(path.read_text(encoding="utf-8"))
    damaged = document["@graph"][0]
    damaged["seg:contentHash"] = "no hash"
    path.write_text(json.dumps(document), encoding="utf-8")

    status, text = support.run(capsys, "case", "check")
    assert status == 1
    assert path.name in text and damaged["id"] in text
    assert "record counts" not in text

    status, text = support.run(capsys, "case", "check", "--json")
    report = json.loads(text)
    assert status == 1
    assert report["recordCounts"] is None
    assert damaged["id"] in report["recordsReason"]

    status, text = support.run(capsys, "graph", "check")
    assert status == 2
    assert report["recordsReason"] in text


def test_a_refused_sync_from_a_build_with_uncommitted_changes_leaves_no_mark(
    heater: Path, capsys
) -> None:
    """A sync that is refused changes nothing, also when its build had uncommitted changes.

    The build of the example says that one file had an uncommitted change, and the
    schema of the case allows no requirement record that the sync writes. :cmd:`case sync`
    exits with status 2. Every file of the case is as before, so the case does not hold
    the mark of such a build.

    :verifies: SEG-SREQ-212
    :verifies: SEG-SREQ-432
    :test-id: SEG-TS-648
    """
    root = heater / "case"
    for kind in ("nodes", "edges"):
        for path in (root / kind).glob("*.jsonld"):
            path.unlink()
    schema = root / "schema" / "requirement.schema.json"
    document = json.loads(schema.read_text(encoding="utf-8"))
    document["maxProperties"] = 1
    schema.write_text(json.dumps(document), encoding="utf-8")
    dirty = heater / "generated" / "water-heater.dirty"
    dirty.write_text(" M doc/index.rst\n", encoding="utf-8")
    before = support.files(root)

    status, text = support.run(capsys, "case", "sync")

    assert status == 2
    assert "requirement.schema.json" in text
    assert support.files(root) == before
