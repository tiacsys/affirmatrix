"""Verification suite for requirements that stand in more than one document.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The tests work in
a workspace of the water-heater example (see ``heater_support``). Its export holds
two needs and three requirements. The tests divide it into one export for the needs
and one for the requirements, as two documents write them.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

import case_configuration

from . import heater_support as support

pytestmark = pytest.mark.build_records

NEEDS = ("WH-NEED-1", "WH-NEED-2")
REQUIREMENTS = ("WH-REQ-1", "WH-REQ-2", "WH-REQ-3")
LINKS = {
    ("WH-REQ-1", "WH-NEED-1"),
    ("WH-REQ-2", "WH-NEED-1"),
    ("WH-REQ-3", "WH-NEED-2"),
}


@pytest.fixture
def heater(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    """A workspace of the example in its first state, with the case synced."""
    return support.open_case(tmp_path, monkeypatch, capsys)


def _export(
    root: Path, name: str, keep: Callable[[str], bool], external: tuple[str, ...] = ()
) -> None:
    """Write ``generated/<name>``: the needs to keep, with the external ones marked."""
    export = json.loads((root / "generated" / "needs.json").read_text(encoding="utf-8"))
    (version,) = export["versions"].values()
    version["needs"] = {key: need for key, need in version["needs"].items() if keep(key)}
    for key in external:
        # What sphinx-needs writes for a need of another document.
        version["needs"][key].update(is_external=True, docname=None, external_url="../needs")
    (root / "generated" / name).write_text(json.dumps(export), encoding="utf-8")


def _locators(root: Path, *entries: tuple[str, list[str]]) -> None:
    """Read the requirements from these exports, each with its need types."""

    def change(project: dict, local: dict) -> None:
        rest = []
        for entry in project["records"]:
            kinds = entry.get("types", {})
            if set(kinds.values()) != {"Requirement"}:
                rest.append(entry)
            if "Implementation" in kinds.values():
                entry["types"] = {k: v for k, v in kinds.items() if v != "Requirement"}
                entry["reader-options"].pop("source-folder", None)
        documents = [
            {
                "input": "docs-build",
                "reader": "sphinx-needs",
                "types": dict.fromkeys(types, "Requirement"),
                "reader-options": {"export": export, "source-folder": "doc"},
            }
            for export, types in entries
        ]
        project["records"] = [*documents, *rest]

    case_configuration.edit(root / "case", change)


def _refinements(capsys) -> dict[tuple[str, str], str]:
    report = json.loads(support.run(capsys, "graph", "status", "--json")[1])
    return {
        (edge["from"], edge["to"]): edge["state"]
        for edge in report["edges"]
        if edge["kind"] == "Refines"
    }


def test_a_need_of_another_document_supplies_no_requirement(heater: Path, capsys) -> None:
    """An external need in an export of requirements is passed over.

    The export of the requirements also holds the two needs, marked as external and
    without a document, as sphinx-needs writes them. Alone, it gives a case with the
    three requirements and without the needs. Together with the export of the needs, it
    gives all five, each one time, and :cmd:`case sync` exits with status 0 both times.

    :verifies: SEG-SREQ-441
    :test-id: SEG-TS-585
    """
    _export(heater, "needs-only.json", lambda key: key in NEEDS)
    _export(heater, "all.json", lambda key: key in NEEDS + REQUIREMENTS, external=NEEDS)
    types = ["userneed", "requirement"]

    def requirements() -> list[str]:
        status, text = support.run(capsys, "case", "sync")
        assert status == 0, text
        document = heater / "case" / "nodes" / "requirements.jsonld"
        text = document.read_text(encoding="utf-8")
        return [key for key in NEEDS + REQUIREMENTS if f'"{key}"' in text or f"/{key}" in text]

    _locators(heater, ("all.json", types))
    assert requirements() == [*REQUIREMENTS]
    _locators(heater, ("needs-only.json", types), ("all.json", types))
    assert requirements() == [*NEEDS, *REQUIREMENTS]


def test_an_implementation_of_another_document_supplies_no_record(heater: Path, capsys) -> None:
    """An external need in an export of implementations is passed over.

    The export marks one of the two implementations as external. :cmd:`graph check`
    counts one implementation, and only the links from that one.

    :verifies: SEG-SREQ-442
    :test-id: SEG-TS-586
    """
    _export(heater, "needs.json", lambda key: True, external=("IMPL-temperature_is_valid",))

    status, text = support.run(capsys, "case", "sync")
    assert status == 0, text
    report = json.loads(support.run(capsys, "graph", "check", "--json")[1])
    assert report["nodesByKind"]["Implementation"] == 1
    assert report["edgesByKind"]["Implements"] == 2


def test_a_requirement_from_two_exports_is_refused(heater: Path, capsys) -> None:
    """A requirement that two exports supply is refused, with its name and both exports.

    The export of the requirements also holds copies of the two needs, which are not
    marked as external. :cmd:`case sync` exits with status 2. The output names both
    needs and both exports, and no requirement that stands in one export only. No
    file of the case changes. When the entry of the requirements leaves out the type
    of the copies, :cmd:`case sync` exits with status 0.

    :verifies: SEG-SREQ-443
    :test-id: SEG-TS-587
    """
    _export(heater, "needs-only.json", lambda key: key in NEEDS)
    _export(heater, "all.json", lambda key: key in NEEDS + REQUIREMENTS)
    _locators(heater, ("needs-only.json", ["userneed"]), ("all.json", ["userneed", "requirement"]))
    before = support.files(heater / "case")

    status, text = support.run(capsys, "case", "sync")

    assert status == 2
    assert all(part in text for part in (*NEEDS, "needs-only.json", "all.json"))
    assert not any(key in text for key in REQUIREMENTS)
    assert support.files(heater / "case") == before
    _locators(heater, ("needs-only.json", ["userneed"]), ("all.json", ["requirement"]))
    assert support.run(capsys, "case", "sync")[0] == 0


def test_a_link_to_a_requirement_of_another_document_is_not_broken(heater: Path, capsys) -> None:
    """A link from one document to a requirement of another one resolves.

    The needs and the requirements stand in two exports, and the export of the
    requirements does not hold the needs. With both exports in the configuration, the
    three refinements are pending. With only the export of the requirements, the same
    three are broken.

    :verifies: SEG-SREQ-444
    :test-id: SEG-TS-588
    """
    _export(heater, "needs-only.json", lambda key: key in NEEDS)
    _export(heater, "requirements-only.json", lambda key: key in REQUIREMENTS)

    _locators(
        heater, ("needs-only.json", ["userneed"]), ("requirements-only.json", ["requirement"])
    )
    assert _refinements(capsys) == dict.fromkeys(LINKS, "pending")

    _locators(heater, ("requirements-only.json", ["requirement"]))
    assert _refinements(capsys) == dict.fromkeys(LINKS, "broken")


def test_two_documents_can_come_from_two_repositories(heater: Path, capsys) -> None:
    """Documents from two repositories go into one case, each with its own revision.

    The needs stand in a second repository, with a documentation build of their own.
    :cmd:`case sync` exits with status 0. :cmd:`node show` gives, for a need and for
    a requirement, the current commit of the repository that each one comes from.

    :verifies: SEG-SREQ-444
    :verifies: SEG-SREQ-429
    :test-id: SEG-TS-589
    """
    heater_commit = (heater / "generated" / "water-heater.sha").read_text().strip()
    product = heater / "product"
    (product / "doc").mkdir(parents=True)
    source = heater / "water-heater" / "doc" / "requirements.rst"
    (product / "doc" / "requirements.rst").write_bytes(source.read_bytes())
    support.git(product, "init", "--quiet")
    support.git(product, "add", "--all")
    support.git(product, "commit", "--quiet", "--message", "Write the needs")
    product_commit = support.git(product, "rev-parse", "HEAD")
    assert product_commit != heater_commit
    _export(heater, "needs-only.json", lambda key: key in NEEDS)
    build = heater / "product-build"
    build.mkdir()
    (heater / "generated" / "needs-only.json").rename(build / "needs.json")
    (build / "product.sha").write_text(f"{product_commit}\n", encoding="utf-8")
    (build / "product.dirty").write_text("", encoding="utf-8")
    _locators(heater, ("needs.json", ["userneed"]), ("needs.json", ["requirement"]))

    def change(project: dict, local: dict) -> None:
        project["inputs"]["product"] = {"kind": "repository"}
        project["inputs"]["product-docs"] = {"kind": "docs-build", "built-from": ["product"]}
        project["records"][0]["input"] = "product-docs"
        local.update({"product": str(product), "product-docs": str(build)})

    case_configuration.edit(heater / "case", change)

    status, text = support.run(capsys, "case", "sync")
    assert status == 0, text
    for identifier, commit in (("WH-NEED-1", product_commit), ("WH-REQ-1", heater_commit)):
        shown = json.loads(support.run(capsys, "node", "show", identifier, "--json")[1])
        (one,) = shown["hashes"]
        assert one["recordedRevision"] == commit
