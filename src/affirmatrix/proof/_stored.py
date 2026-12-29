"""A package read back from a directory, and what it says about itself.

:func:`read_package` reads the four documents and the rules of an evidence package from any
directory, with or without a case, and :func:`summarize` states what they
record. Neither judges anything. The verifier (:mod:`affirmatrix.proof._verify`)
and ``proof show`` both start here, so they read a package the same way.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from affirmatrix import case, drift, satisfaction
from affirmatrix.records import LinkState
from affirmatrix.satisfaction import RulesSource

#: The files of rules that a package holds. An older package holds none of them.
_RULE_FILES = (drift.RULES_FILE, satisfaction.RULES_FILE)


@dataclass(frozen=True, slots=True)
class StoredPackage:
    """The four documents of one evidence package, as written, valid against the schemas.

    Each document is the plain mapping the file holds, without its ``@context``. ``rules``
    holds the bytes of each file of rules, by name, and nothing for a package of an earlier
    version.
    """

    design: Mapping[str, object]
    record: Mapping[str, object]
    report: Mapping[str, object]
    manifest: Mapping[str, object]
    rules: Mapping[str, bytes] = field(default_factory=dict)


def read_package(directory: Path) -> StoredPackage:
    """Read the four documents and the rules of the package in ``directory``.

    :implements: SEG-SREQ-254
    :implements: SEG-SREQ-270
    :implements: SEG-SREQ-531

    Needs no case and no configuration: the documents are checked against the
    schemas the tool carries. Raises :class:`~affirmatrix.case.AffirmationStoreError`
    for a directory that holds no package, a document that is missing, is not
    JSON or is not valid, and for a file of rules that the manifest names and the package
    does not hold. Writes nothing.
    """
    documents = case.read_package_directory(directory)
    return StoredPackage(
        design=documents["design_consistency_proof"],
        record=documents["execution_coverage_record"],
        report=documents["coverage_report"],
        manifest=documents["evidence_manifest"],
        rules=_read_rules(directory, documents["evidence_manifest"]),
    )


def _read_rules(directory: Path, manifest: Mapping[str, object]) -> Mapping[str, bytes]:
    """The files of rules that the manifest names, which are both files or none.

    The names in the manifest are compared and never used as a path. So a manifest cannot
    make this function read a file outside the package.
    """
    named = [entry["file"] for entry in manifest.get("rules", ())]
    if "rules" not in manifest:
        return {}
    for name in named:
        if name not in _RULE_FILES:
            raise case.AffirmationStoreError(
                f"the package in {directory} names the file of rules {name!r}, and a package "
                f"holds only {' and '.join(_RULE_FILES)}"
            )
    if sorted(named) != sorted(_RULE_FILES):
        raise case.AffirmationStoreError(
            f"the package in {directory} must name {' and '.join(_RULE_FILES)} one time each as "
            f"its files of rules, and it names {', '.join(named) or 'none'}"
        )
    if any(
        entry["file"] == drift.RULES_FILE and entry["source"] != RulesSource.AFFIRMATRIX
        for entry in manifest["rules"]
    ):
        raise case.AffirmationStoreError(
            f"the package in {directory} names {drift.RULES_FILE} as rules of the case, and these "
            "rules always come from affirmatrix"
        )
    held = {}
    for name in _RULE_FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise case.AffirmationStoreError(
                f"the package in {directory} names the file of rules {name}, and it does not hold "
                "this file"
            )
        try:
            held[name] = path.read_bytes()
        except OSError as error:
            raise case.AffirmationStoreError(f"{path} cannot be read: {error}") from error
    return held


@dataclass(frozen=True, slots=True)
class RequirementEntry:
    """What a package records for one requirement of its scope."""

    identifier: str
    refined_by: tuple[str, ...]
    specifications: tuple[str, ...]
    implementations: tuple[str, ...]
    outcomes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class Summary:
    """What a package records about itself. It holds no judgement of the package."""

    snapshot_id: str
    requested_scope: tuple[str, ...]
    member_scope: tuple[str, ...]
    revision: str
    total: bool
    design_root: str
    run_bundles: tuple[str, ...] | None
    documentation_builds: tuple[str, ...] | None
    last_act: str | None
    rules: tuple[Mapping[str, str], ...] | None
    inactive_design_edges: tuple[Mapping[str, str], ...] | None
    findings: tuple[Mapping[str, object], ...]
    requirements: tuple[RequirementEntry, ...]

    def as_document(self) -> Mapping[str, object]:
        """The summary as the machine-readable report of ``proof show``.

        ``runBundles`` is ``None`` for a package that records no digest list.
        ``rules`` and ``inactiveDesignEdges`` are ``None`` for a package of an earlier version,
        which records neither rules nor states.
        """
        return {
            "snapshotId": self.snapshot_id,
            "requestedScope": list(self.requested_scope),
            "memberScope": list(self.member_scope),
            "revision": self.revision,
            "total": self.total,
            "designRoot": self.design_root,
            "runBundles": None if self.run_bundles is None else list(self.run_bundles),
            "documentationBuilds": (
                None if self.documentation_builds is None else list(self.documentation_builds)
            ),
            "lastAct": self.last_act,
            "rules": None if self.rules is None else [dict(entry) for entry in self.rules],
            "inactiveDesignEdges": (
                None
                if self.inactive_design_edges is None
                else [dict(edge) for edge in self.inactive_design_edges]
            ),
            "findings": [dict(finding) for finding in self.findings],
            "requirements": [
                {
                    "id": entry.identifier,
                    "refinedBy": list(entry.refined_by),
                    "specifications": list(entry.specifications),
                    "implementations": list(entry.implementations),
                    "outcomes": [{"id": name, "result": result} for name, result in entry.outcomes],
                }
                for entry in self.requirements
            ],
        }


def summarize(stored: StoredPackage) -> Summary:
    """State what a package records, for each requirement of its scope and for the whole.

    :implements: SEG-SREQ-250
    :implements: SEG-SREQ-251
    :implements: SEG-SREQ-475
    :implements: SEG-SREQ-529
    :implements: SEG-SREQ-558

    Reads the four documents and nothing else: no run bundle, no current
    stream, no case. It states what is recorded and does not judge it, so a
    package with a wrong root or a blocked scope is summarized like any other.
    """
    manifest, design, record = stored.manifest, stored.design, stored.record
    edges = design["designEdges"]

    def sources(kind: str, target: str) -> tuple[str, ...]:
        return tuple(sorted(e["from"] for e in edges if e["kind"] == kind and e["to"] == target))

    entries = []
    for node in sorted(design["nodeManifest"], key=lambda item: item["id"]):
        if node["kind"] != "Requirement":
            continue
        identifier = node["id"]
        specifications = sources("Verifies", identifier)
        entries.append(
            RequirementEntry(
                identifier=identifier,
                refined_by=sources("Refines", identifier),
                specifications=specifications,
                implementations=sources("Implements", identifier),
                outcomes=tuple(
                    sorted(
                        (outcome["id"], outcome["result"])
                        for outcome in record["outcomes"]
                        if outcome["confirms"] in specifications
                    )
                ),
            )
        )
    bundles = manifest.get("runBundles")
    builds = manifest.get("documentationBuilds")
    states = manifest.get("designEdgeStates")
    rules = manifest.get("rules")
    return Summary(
        snapshot_id=manifest["snapshotId"],
        requested_scope=tuple(manifest["requestedScope"]),
        member_scope=tuple(manifest["memberScope"]),
        revision=manifest["revision"],
        total=manifest["total"],
        design_root=design["root"],
        run_bundles=None if bundles is None else tuple(bundles),
        documentation_builds=None if builds is None else tuple(builds),
        last_act=manifest.get("lastAct"),
        rules=None if rules is None else tuple(rules),
        inactive_design_edges=None
        if states is None
        else tuple(edge for edge in states if edge["state"] != LinkState.ACTIVE),
        findings=tuple(stored.report["diagnostics"]),
        requirements=tuple(entries),
    )


__all__ = ["RequirementEntry", "StoredPackage", "Summary", "read_package", "summarize"]
