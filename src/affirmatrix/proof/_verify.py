"""The proof verifier — an evidence package, checked.

The design root seals the design, and the manifest lists the digest of every other
file. Somebody who changes a package can calculate both again. A package that an
assessor gets comes without its case, its run bundles and the readers that made it.
So the verifier makes a fixed list of
named checks (:data:`CHECK_NAMES`), and each one reports one of four statuses.

* ``passed`` and ``failed`` are verdicts.
* ``not judged`` means the operator asked for the check and the verifier could
  not reach a verdict, because an input it needs is missing or does not match.
* ``not made`` means the operator did not ask, so nothing was tried.

Four groups of checks, by what they need:

* **The digest that the operator expects:** ``expected-digest``. Only this check finds a
  change by somebody who also calculated the list in the manifest again.
* **The package alone:** ``sibling-digests``, ``root``, ``identity``, ``agreement``, ``unblocked``.
  They are always made, with no configuration, no case and no run bundle.
* **The case:** ``affirmations``, made when a case is given.
* **The run bundles:** ``bundle-digests``, ``design-guard``, ``rebuilt-evidence``
  and ``snapshot-id``, made when run bundles are given. The evidence is rebuilt
  only when the bundles are the ones the package lists and the readers of the
  configuration supply the design the package records. Without both, the
  rebuild does not run, and the two checks that need it are ``not judged``. The
  rebuild takes the design edges of the package as affirmed, because the
  affirmations are the case's to show. The ``affirmations`` check shows them.

``sibling-digests`` is ``not made`` for a package of an earlier version, whose manifest
lists no files. A digest that is wrong stops no other check, so a person sees what the
change was (SEG-SREQ-543).

**The rules of the package** judge the rebuilt evidence (SEG-SREQ-524), with the states of
the design edges that the package records. The rules pass the same check as the rules of a
case. A package of an earlier version holds no rules and no states. The starter rules
judged it, as part of affirmatrix, and all its design edges were active.

Some checks hold only for the starter rules, for example that no design edge is
unready. The verifier leaves them out only if the package says that the rules of a case
judged it, and if the rules in the package also differ from the starter rules of this
affirmatrix. So a wrong statement in a package with the starter rules switches no check off.
``core.lp`` is compared and never evaluated.

The verifier judges a package at the revision the package records. It reads no
repository, takes no current revision, and writes nothing.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from affirmatrix import commitment, drift, gates, graph, records, satisfaction
from affirmatrix.case import AffirmationStore
from affirmatrix.config import Config
from affirmatrix.diagnostics import Severity
from affirmatrix.proof import _package
from affirmatrix.proof._scope import ScopeError, collect_scope
from affirmatrix.proof._stored import MANIFEST_FILE, StoredPackage, read_package
from affirmatrix.proof._versions import running_versions
from affirmatrix.records import EdgeRecord, LinkState, RecordSource
from affirmatrix.satisfaction import Rules, RulesError, RulesSource
from affirmatrix.sources import composed
from affirmatrix.sources.outcomes import bundle_digest

#: Every check the verifier reports, in the order it reports them.
CHECK_NAMES = (
    "sibling-digests",
    "expected-digest",
    "root",
    "identity",
    "agreement",
    "unblocked",
    "affirmations",
    "build-digests",
    "bundle-digests",
    "design-guard",
    "rebuilt-evidence",
    "snapshot-id",
)

_BUNDLE_CHECKS = ("bundle-digests", "design-guard", "rebuilt-evidence", "snapshot-id")
_LISTED_LIMIT = 5
#: The subject of a finding on everything that was judged. It is the name of no item.
_WHOLE_SCOPE = gates.Finding(gates.Condition.EMPTY_DESIGN_SET).subject
_EDGE_SUBJECT = re.compile(r"^(?P<from>.+) -> (?P<to>.+) \((?P<kind>[A-Za-z]+)\)$")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_TIMESTAMP_FORMAT = "%Y%m%dT%H%M%SZ"


def is_digest(text: str) -> bool:
    """Whether a text has the form of a digest of a package."""
    return _DIGEST.fullmatch(text) is not None


class CheckStatus(StrEnum):
    """What one check found. The values are the words the reports print."""

    PASSED = "passed"
    FAILED = "failed"
    NOT_JUDGED = "not judged"
    NOT_MADE = "not made"


@dataclass(frozen=True, slots=True)
class Check:
    """One named check, its status, and the detail that names the subject."""

    name: str
    status: CheckStatus
    detail: str = ""


@dataclass(frozen=True, slots=True)
class RulesStatement:
    """One file of rules of a package, and the known rules that have the same bytes.

    ``equals`` holds the rules that this affirmatrix ships, those of the given case, both or none.
    """

    file: str
    equals: tuple[RulesSource, ...]


@dataclass(frozen=True, slots=True)
class VersionDifference:
    """A program that had another version when the package was made."""

    program: str
    recorded: str
    running: str


@dataclass(frozen=True, slots=True)
class Verification:
    """All checks of one package, in the order of :data:`CHECK_NAMES`, and its rules.

    ``rules`` is information and fails no check (SEG-SREQ-528). It is empty for a package
    that holds no rules. ``versions`` is information too (SEG-SREQ-544).
    """

    snapshot_id: str
    checks: tuple[Check, ...]
    rules: tuple[RulesStatement, ...] = ()
    versions: tuple[VersionDifference, ...] = ()

    def status_of(self, name: str) -> CheckStatus:
        """The status of the check with this name."""
        return next(check.status for check in self.checks if check.name == name)

    @property
    def failed(self) -> bool:
        """Whether any check failed."""
        return any(check.status is CheckStatus.FAILED for check in self.checks)

    @property
    def unjudged(self) -> bool:
        """Whether any check was asked for and could not be judged."""
        return any(check.status is CheckStatus.NOT_JUDGED for check in self.checks)

    def as_document(self) -> Mapping[str, object]:
        """The report as the machine-readable output of ``proof verify``."""
        return {
            "snapshotId": self.snapshot_id,
            "checks": [
                {"name": check.name, "status": str(check.status), "detail": check.detail}
                for check in self.checks
            ],
            "rules": [
                {"file": one.file, "equals": [str(source) for source in one.equals]}
                for one in self.rules
            ],
            "versions": [
                {"program": one.program, "recorded": one.recorded, "running": one.running}
                for one in self.versions
            ],
        }


def verify(
    package: Path,
    *,
    config: Config | None = None,
    runs: Sequence[str] = (),
    builds: Sequence[str] = (),
    case: AffirmationStore | None = None,
    expected_digest: str | None = None,
) -> Verification:
    """Check the evidence package in a directory, and report every check by name.

    :implements: SEG-SREQ-236
    :implements: SEG-SREQ-543

    ``package`` is the directory of a package. ``runs`` are the names of the
    verification runs the operator gives, located by ``config``; without any, the
    four bundle checks are not made. ``builds`` are the names of the documentation
    builds the operator gives; without any, their digests are not checked.
    ``config`` supplies the readers for the design guard and the rebuild, and the rules of
    the case for the statement about the rules of the package, and
    ``case`` supplies the review events for the affirmations check; a check
    that needs a missing one is not made, or not judged when it was asked for.
    ``expected_digest`` is the digest that the package has to have. It came to the operator
    on another way than the package.

    A package that reads but fails a check is a report, never an exception.
    Raises :class:`~affirmatrix.case.AffirmationStoreError` for a package that
    cannot be read, and the source adapters' own errors for a run bundle or a
    reader that cannot be read. Raises
    :class:`~affirmatrix.satisfaction.RulesError` if the rules of the case cannot be read.
    """
    stored = read_package(package)
    siblings = _check_siblings(stored)
    results = {
        "sibling-digests": siblings,
        "expected-digest": _check_expected(stored, siblings, expected_digest),
        "root": _check_root(stored),
        "identity": _check_identity(stored, package),
        "agreement": _check_agreement(stored),
        "unblocked": _check_unblocked(stored),
        "affirmations": _check_affirmations(stored, case),
        "build-digests": _build_digests(stored, config, builds),
        **_bundle_checks(stored, config, runs),
    }
    return Verification(
        snapshot_id=str(stored.design["snapshotId"]),
        checks=tuple(results[name] for name in CHECK_NAMES),
        rules=_rules_statements(stored, config),
        versions=_other_versions(stored),
    )


def _check_siblings(stored: StoredPackage) -> Check:
    """The files beside the manifest are exactly the listed ones, with the listed digests.

    :implements: SEG-SREQ-537
    :implements: SEG-SREQ-538

    A listed file that is absent does not come here, because such a package cannot be read.
    """
    name = "sibling-digests"
    if "files" not in stored.manifest:
        return Check(
            name,
            CheckStatus.NOT_MADE,
            "the manifest lists no files, so nothing shows whether they changed",
        )
    listed = {entry["file"]: entry["digest"] for entry in stored.manifest["files"]}
    held = {file: digest for file, digest in stored.digests.items() if file != MANIFEST_FILE}
    changed = [file for file in sorted(held) if file in listed and held[file] != listed[file]]
    additional = [file for file in sorted(held) if file not in listed]
    problems = [
        f"{what}: {', '.join(_printable(file) for file in files)}"
        for what, files in (
            ("files with another digest than the manifest lists", changed),
            ("files that the manifest does not list", additional),
        )
        if files
    ]
    if problems:
        return Check(name, CheckStatus.FAILED, _joined(problems))
    return Check(
        name, CheckStatus.PASSED, f"the {len(held)} other files are the ones the manifest lists"
    )


def _check_expected(stored: StoredPackage, siblings: Check, expected: str | None) -> Check:
    """The package is the one whose digest the operator expects.

    :implements: SEG-SREQ-541
    :implements: SEG-SREQ-542
    :implements: SEG-SREQ-549

    The digest is that of the manifest. So it says something about the other files only if
    they are the ones that the manifest lists.
    """
    name = "expected-digest"
    if expected is None:
        return Check(
            name,
            CheckStatus.NOT_MADE,
            "no digest was given, so nothing shows whether the package is the one that was sent",
        )
    if stored.digest != expected:
        return Check(
            name,
            CheckStatus.FAILED,
            f"the package has the digest {stored.digest}, and {expected} was expected",
        )
    if siblings.status is CheckStatus.NOT_MADE:
        return Check(
            name,
            CheckStatus.NOT_JUDGED,
            "the manifest has the expected digest and lists no files, so the digest covers only "
            "the manifest",
        )
    if siblings.status is not CheckStatus.PASSED:
        return Check(
            name,
            CheckStatus.FAILED,
            "the manifest has the expected digest, but the other files are not the ones it lists",
        )
    return Check(name, CheckStatus.PASSED, "the package has the expected digest")


def _other_versions(stored: StoredPackage) -> tuple[VersionDifference, ...]:
    """The programs whose running version is not the one that the package records.

    :implements: SEG-SREQ-544
    """
    recorded = stored.manifest.get("versions")
    if recorded is None:
        return ()
    return tuple(
        VersionDifference(program, recorded[program], version)
        for program, version in running_versions().items()
        if recorded[program] != version
    )


def _rules_statements(stored: StoredPackage, config: Config | None) -> tuple[RulesStatement, ...]:
    """What the files of rules in the package equal, whatever the package says about them.

    :implements: SEG-SREQ-528
    """
    known = {
        (drift.RULES_FILE, RulesSource.AFFIRMATRIX): drift.core_rules(),
        (satisfaction.RULES_FILE, RulesSource.AFFIRMATRIX): satisfaction.starter_rules().content,
    }
    if config is not None and config.verdict_rules is not None:
        of_the_case = satisfaction.rules_for(config.verdict_rules)
        known[satisfaction.RULES_FILE, RulesSource.CASE] = of_the_case.content
    return tuple(
        RulesStatement(
            file, tuple(source for source in RulesSource if known.get((file, source)) == content)
        )
        for file, content in stored.rules.items()
    )


def _judged_by_affirmatrix(stored: StoredPackage) -> bool:
    """Whether the checks for the starter rules hold for this package.

    The package itself says whose rules it holds, and nothing in the package proves it. So the
    checks are left out only if the statement can be true: the rules differ from those of
    this affirmatrix.
    """
    if not stored.rules:
        return True
    if stored.rules[satisfaction.RULES_FILE] == satisfaction.starter_rules().content:
        return True
    source = {entry["file"]: entry["source"] for entry in stored.manifest["rules"]}
    return source[satisfaction.RULES_FILE] != RulesSource.CASE


def _recorded_states(stored: StoredPackage) -> dict[tuple[str, str, str], LinkState]:
    """The state of each design edge that the package records, by its two ends and its kind."""
    return {
        (edge["from"], edge["to"], edge["kind"]): LinkState(edge["state"])
        for edge in stored.manifest.get("designEdgeStates", ())
    }


def _not_active(stored: StoredPackage) -> list[str]:
    """Each design edge that the package records in another state than active, and the state."""
    return [
        f"{from_id} -> {to_id} ({kind}): {state}"
        for (from_id, to_id, kind), state in _recorded_states(stored).items()
        if state is not LinkState.ACTIVE
    ]


def _check_root(stored: StoredPackage) -> Check:
    """Recompute the design root from the design consistency proof alone.

    :implements: SEG-SREQ-237
    """
    design = stored.design
    recomputed = records.hex_digest(
        _package.sealed_root(
            requested_ids=design["scope"],
            revision=design["revision"],
            node_hashes=(records.digest_from_hex(node["hash"]) for node in design["nodeManifest"]),
            edges=((edge["from"], edge["to"], edge["kind"]) for edge in design["designEdges"]),
        )
    )
    if recomputed == design["root"]:
        return Check("root", CheckStatus.PASSED, f"the recorded root is {recomputed}")
    return Check(
        "root",
        CheckStatus.FAILED,
        f"the design recomputes to {recomputed}, and the package records {design['root']}",
    )


def _check_identity(stored: StoredPackage, directory: Path) -> Check:
    """The documents, and the directory, name one package.

    :implements: SEG-SREQ-238
    :implements: SEG-SREQ-264
    """
    design, manifest = stored.design, stored.manifest
    problems = []
    if design["snapshotId"] != manifest["snapshotId"]:
        problems.append(
            f"the snapshot is {design['snapshotId']} in the design consistency proof "
            f"and {manifest['snapshotId']} in the evidence manifest"
        )
    if sorted(design["scope"]) != sorted(manifest["requestedScope"]):
        problems.append("the requested scope differs between the two documents")
    if design["revision"] != manifest["revision"]:
        problems.append(
            f"the revision is {design['revision']} in the design consistency proof "
            f"and {manifest['revision']} in the evidence manifest"
        )
    name = directory.resolve().name
    if name != design["snapshotId"]:
        problems.append(
            f"the snapshot identifier is {design['snapshotId']} and the directory is named {name}"
        )
    if problems:
        return Check("identity", CheckStatus.FAILED, _joined(problems))
    return Check(
        "identity",
        CheckStatus.PASSED,
        f"the documents and the directory name the snapshot {name}",
    )


def _check_agreement(stored: StoredPackage) -> Check:
    """The documents agree on the evidence: members, set-aside outcomes, freshness.

    :implements: SEG-SREQ-239
    :implements: SEG-SREQ-265
    :implements: SEG-SREQ-266
    :implements: SEG-SREQ-267
    :implements: SEG-SREQ-557
    """
    design, record, report = stored.design, stored.record, stored.report
    member = frozenset(stored.manifest["memberScope"])
    held = {outcome["id"]: outcome for outcome in record["outcomes"]}
    waivers = {outcome["waiver"]["id"] for outcome in held.values() if "waiver" in outcome}
    named_outcomes = set(held) | _reported_outcomes(report)
    problems = _problems_of_the_states(stored)
    by_affirmatrix = _judged_by_affirmatrix(stored)

    names = [
        *named_outcomes,
        *(outcome["confirms"] for outcome in held.values()),
        *waivers,
        *report["coverageGaps"],
        *(end for edge in report["unreadyEdges"] for end in (edge["from"], edge["to"])),
        *(name for finding in report["diagnostics"] for name in _subject_names(finding["subject"])),
    ]
    strangers = sorted(set(names) - member)
    if strangers:
        problems.append(f"names that are no member of the scope: {_listed(strangers)}")

    skipped = {name for name, outcome in held.items() if outcome["result"] == "skipped"}
    excused = {name for name, outcome in held.items() if "waiver" in outcome}
    # A package sealed before the report listed skips carries no such list: no skip is judged.
    judged_skips = by_affirmatrix and "skippedOutcomes" in report
    if judged_skips and skipped != set(report["skippedOutcomes"]):
        problems.append(
            "the record and the report differ on the skipped outcomes: "
            f"{_listed(sorted(skipped ^ set(report['skippedOutcomes'])))}"
        )
    if excused != set(report["excusedOutcomes"]):
        problems.append(
            "the record and the report differ on the excused outcomes: "
            f"{_listed(sorted(excused ^ set(report['excusedOutcomes'])))}"
        )
    set_aside = sorted(set(held) & set(report["staleOutcomes"]))
    if set_aside:
        problems.append(
            f"outcomes that the record holds and the report sets aside: {_listed(set_aside)}"
        )
    other = sorted(
        name for name, outcome in held.items() if outcome["revision"] != design["revision"]
    )
    if by_affirmatrix and other:
        problems.append(f"outcomes of another revision than the package: {_listed(other)}")

    expected = {node["id"] for node in design["nodeManifest"]} | named_outcomes | waivers
    if by_affirmatrix and member != expected:
        too_much, too_little = sorted(member - expected), sorted(expected - member)
        problems.append(
            "the member scope is not what the documents name; "
            f"too much: {_listed(too_much)}; too little: {_listed(too_little)}"
        )
    if problems:
        return Check("agreement", CheckStatus.FAILED, _joined(problems))
    return Check(
        "agreement", CheckStatus.PASSED, "the documents agree on the members and the evidence"
    )


def _problems_of_the_states(stored: StoredPackage) -> list[str]:
    """How the recorded states differ from one state for each design edge.

    A package of an earlier version holds no rules and no states.
    """
    if not stored.rules and "designEdgeStates" not in stored.manifest:
        return []
    design = Counter(
        (edge["from"], edge["to"], edge["kind"]) for edge in stored.design["designEdges"]
    )
    states = Counter(
        (edge["from"], edge["to"], edge["kind"])
        for edge in stored.manifest.get("designEdgeStates", ())
    )
    found = {
        "design edges without a recorded state": design.keys() - states.keys(),
        "recorded states of edges that are no design edges": states.keys() - design.keys(),
        "edges with several recorded states": {edge for edge, times in states.items() if times > 1},
    }
    return [
        f"{what}: {_listed([f'{start} -> {end} ({kind})' for start, end, kind in sorted(edges)])}"
        for what, edges in found.items()
        if edges
    ]


def _reported_outcomes(report: Mapping[str, object]) -> set[str]:
    """Every outcome the coverage report names, whatever the finding."""
    keys = (
        "staleOutcomes",
        "discardedOutcomes",
        "unwaivedOutcomes",
        "excusedOutcomes",
        "skippedOutcomes",
    )
    return {name for key in keys for name in report.get(key, ())}


def _subject_names(subject: str) -> list[str]:
    """The names a diagnostic's subject holds: one name, the two ends of an edge, or none."""
    if subject == _WHOLE_SCOPE:
        return []
    edge = _EDGE_SUBJECT.match(subject)
    return [edge["from"], edge["to"]] if edge else [subject]


def _check_unblocked(stored: StoredPackage) -> Check:
    """The report records an unblocked scope, with no unready edge and no blocking finding.

    :implements: SEG-SREQ-240
    :implements: SEG-SREQ-268
    :implements: SEG-SREQ-269
    :implements: SEG-SREQ-530
    :implements: SEG-SREQ-556

    The rules of a project can report an unready edge as a note, so only the rules of
    affirmatrix make each unready edge a failure. For the rules of a project, the check names
    each edge that is recorded as not active.
    """
    report = stored.report
    problems = []
    if report["blocked"]:
        problems.append("the report records the scope as blocked")
    recorded = _not_active(stored)
    unready = [f"{e['from']} -> {e['to']} ({e['kind']})" for e in report["unreadyEdges"]]
    if _judged_by_affirmatrix(stored):
        if unready:
            problems.append(f"the report lists unready edges: {_listed(unready)}")
        if recorded:
            problems.append(f"the manifest records edges that are not active: {_listed(recorded)}")
    blocking = [
        f"{finding['condition']} ({finding['subject']})"
        for finding in report["diagnostics"]
        if Severity(finding["severity"]).blocks_package
    ]
    if blocking:
        problems.append(f"the report holds findings that block: {_listed(blocking)}")
    if problems:
        return Check("unblocked", CheckStatus.FAILED, _joined(problems))
    detail = "the report records the scope as not blocked"
    if recorded:
        detail += (
            f"; the rules of the case accepted {len(recorded)} design edges that are not active: "
            f"{'; '.join(recorded)}"
        )
    return Check("unblocked", CheckStatus.PASSED, detail)


def _check_affirmations(stored: StoredPackage, case: AffirmationStore | None) -> Check:
    """The case holds a review event that binds each design edge to the recorded node hashes.

    :implements: SEG-SREQ-241
    :implements: SEG-SREQ-474
    :implements: SEG-SREQ-484
    :implements: SEG-SREQ-530

    When the package names the last act of the case, the chain of the case has to hold
    this act. Later acts do not matter. The chain itself is checked by the store.

    A review event binds an edge when the node hash of each end, derived from
    the content hashes the event holds, equals the node hash the package
    records for that end. The edge needs one such event. An older event for the
    same edge, made against other content, does not count against it. The check
    asks whether these hashes were affirmed and whether that still stands, so one
    binding event that no later act has taken back is enough.

    The rules of a project can accept an edge that is not active. The check names such an
    edge with its state, and it asks for no event.
    """
    if case is None:
        return Check(
            "affirmations", CheckStatus.NOT_MADE, "the check needs a case, and none is given"
        )
    kinds = {node["id"]: node["kind"] for node in stored.design["nodeManifest"]}
    recorded = {node["id"]: node["hash"] for node in stored.design["nodeManifest"]}
    events: dict[tuple[str, str, str], list[records.ReviewEvent]] = {}
    for event in case.review_events():
        events.setdefault((event.kind, event.from_id, event.to_id), []).append(event)

    def binds(event: records.ReviewEvent, edge: Mapping[str, str]) -> bool:
        ends = (
            (edge["from"], event.from_content_anchors),
            (edge["to"], event.to_content_anchors),
        )
        return all(
            identifier in recorded
            and records.hex_digest(
                commitment.node_hash(
                    kinds[identifier], {name: anchor.digest for name, anchor in anchors.items()}
                )
            )
            == recorded[identifier]
            for identifier, anchors in ends
        )

    standing: dict[tuple[str, str, str], list[records.ReviewEvent]] = {}
    for event in case.standing_review_events():
        standing.setdefault((event.kind, event.from_id, event.to_id), []).append(event)
    accepted: list[str] = []
    edges = stored.design["designEdges"]
    if not _judged_by_affirmatrix(stored):
        accepted = _not_active(stored)
        states = _recorded_states(stored)
        edges = [
            edge
            for edge in edges
            if states.get((edge["from"], edge["to"], edge["kind"]), LinkState.ACTIVE)
            is LinkState.ACTIVE
        ]
    named = (
        f"; the rules of the case accepted {len(accepted)} edges that were not active: "
        f"{'; '.join(accepted)}"
        if accepted
        else ""
    )
    unbound = []
    for edge in edges:
        held = events.get((edge["kind"], edge["from"], edge["to"]), [])
        label = f"{edge['from']} -> {edge['to']} ({edge['kind']})"
        if not held:
            unbound.append(f"{label}: the case holds no review event")
        elif not any(binds(event, edge) for event in held):
            unbound.append(f"{label}: no review event binds the node hashes the package records")
        elif not any(
            binds(event, edge)
            for event in standing.get((edge["kind"], edge["from"], edge["to"]), [])
        ):
            unbound.append(f"{label}: the affirmation was withdrawn")
    problems = []
    if unbound:
        problems.append(
            f"{len(unbound)} of {len(edges)} design edges are not bound: {_listed(unbound)}"
        )
    last_act = stored.manifest.get("lastAct")
    if last_act is not None and last_act not in case.acts():
        problems.append(
            f"the case does not hold the act {last_act}, which the package names as the last one"
        )
    if problems:
        return Check("affirmations", CheckStatus.FAILED, _joined(problems) + named)
    return Check(
        "affirmations",
        CheckStatus.PASSED,
        f"{len(edges)} of {len(edges)} design edges are bound by a review event of the case{named}",
    )


def _bundle_checks(
    stored: StoredPackage, config: Config | None, runs: Sequence[str]
) -> dict[str, Check]:
    """The four checks that need run bundles; each one is not made when none is given."""
    if config is None or not runs:
        return {
            name: Check(
                name, CheckStatus.NOT_MADE, "the check needs run bundles, and none is given"
            )
            for name in _BUNDLE_CHECKS
        }
    digests = _check_bundle_digests(stored, [config.locations[run] for run in runs])
    guard = _check_design_guard(stored, config)
    if digests.status is CheckStatus.PASSED and guard.status is CheckStatus.PASSED:
        rebuilt, snapshot = _rebuild(stored, config, runs)
    else:
        reason = (
            "the run bundles are not the listed ones"
            if digests.status is not CheckStatus.PASSED
            else "the readers do not supply the design of the package"
        )
        rebuilt = Check("rebuilt-evidence", CheckStatus.NOT_JUDGED, f"not rebuilt: {reason}")
        snapshot = Check("snapshot-id", CheckStatus.NOT_JUDGED, f"not rebuilt: {reason}")
    return {
        "bundle-digests": digests,
        "design-guard": guard,
        "rebuilt-evidence": rebuilt,
        "snapshot-id": snapshot,
    }


def _build_digests(stored: StoredPackage, config: Config | None, builds: Sequence[str]) -> Check:
    """The digests of the given documentation builds are the digests the package lists.

    :implements: SEG-SREQ-438
    """
    name = "build-digests"
    if config is None or not builds:
        reason = "the check needs documentation builds, and none is given"
        return Check(name, CheckStatus.NOT_MADE, reason)
    located = [config.locations[build] for build in builds]
    return _compare_digests(
        name, "documentation builds", stored.manifest.get("documentationBuilds", ()), located
    )


def _check_bundle_digests(stored: StoredPackage, bundles: Sequence[Path]) -> Check:
    """The digests of the given run bundles are the digests the package lists.

    :implements: SEG-SREQ-242
    :implements: SEG-SREQ-243

    A bundle the package does not list is a mismatch, and a mismatch outranks
    a listed bundle that is not given: a different bundle is a different claim.
    """
    return _compare_digests(
        "bundle-digests", "run bundles", stored.manifest.get("runBundles", ()), bundles
    )


def _compare_digests(
    name: str, what: str, recorded: Iterable[str], directories: Sequence[Path]
) -> Check:
    """One check that the given directories are the ones whose digests the package lists."""
    listed = set(recorded)
    given = {bundle_digest(directory): directory for directory in directories}
    unlisted = sorted(set(given) - listed)
    if unlisted:
        names = [f"{digest} ({given[digest]})" for digest in unlisted]
        suffix = "" if listed else "; the package lists no digest"
        return Check(
            name, CheckStatus.FAILED, f"the package does not list: {_listed(names)}{suffix}"
        )
    missing = sorted(listed - set(given))
    if missing:
        return Check(
            name,
            CheckStatus.NOT_JUDGED,
            f"the package lists {what} that are not given: {_listed(missing)}",
        )
    return Check(name, CheckStatus.PASSED, f"all {len(listed)} listed {what} are given")


def _check_design_guard(stored: StoredPackage, config: Config) -> Check:
    """The readers of the configuration supply the design the package records.

    :implements: SEG-SREQ-244

    Each node of the package needs the same node hash from the readers, and
    each design edge of the package needs to come from them. A change of
    requirement text since the package was made is a mismatch too. The check
    reads the configured sources by hash and runs no git command. It builds no
    evidence: it needs no run bundle.
    """
    built = graph.build(composed.from_config(config))
    problems = []
    for node in stored.design["nodeManifest"]:
        try:
            supplied = built.node(node["id"])
        except KeyError:
            problems.append(f"{node['id']}: no reader supplies it")
            continue
        found = records.hex_digest(commitment.node_hash(supplied.kind, supplied.content_hashes))
        if supplied.kind != node["kind"] or found != node["hash"]:
            problems.append(f"{node['id']}: the readers supply another node hash than the package")
    held = {(edge.from_id, edge.to_id, edge.kind) for edge in built.edges}
    for edge in stored.design["designEdges"]:
        if (edge["from"], edge["to"], edge["kind"]) not in held:
            problems.append(
                f"{edge['from']} -> {edge['to']} ({edge['kind']}): no reader supplies it"
            )
    if problems:
        return Check(
            "design-guard",
            CheckStatus.NOT_JUDGED,
            f"the readers do not supply the design of the package: {_listed(problems)}",
        )
    return Check("design-guard", CheckStatus.PASSED, "the readers supply the design of the package")


@dataclass(frozen=True, slots=True)
class _RecordedDesign:
    """A record source that gives each design edge of a package its recorded state.

    :implements: SEG-SREQ-526

    A package that records no states has only active design edges. A state that needs an
    affirmation also needs a hash, which is made from the node hashes the package records.
    Every other edge passes through as the source supplies it.
    """

    source: RecordSource
    design: Mapping[tuple[str, str, str], tuple[LinkState, bytes | None]]

    def nodes(self) -> Iterator[records.NodeRecord]:
        return self.source.nodes()

    def edges(self) -> Iterator[EdgeRecord]:
        for edge in self.source.edges():
            recorded = self.design.get((edge.from_id, edge.to_id, edge.kind))
            if recorded is None:
                yield edge
            else:
                state, digest = recorded
                yield EdgeRecord(
                    from_id=edge.from_id,
                    to_id=edge.to_id,
                    kind=edge.kind,
                    state=state,
                    edge_hash=digest,
                )


def _rebuild(stored: StoredPackage, config: Config, runs: Sequence[str]) -> tuple[Check, Check]:
    """Rebuild the evidence from the run bundles and compare it with the record.

    :implements: SEG-SREQ-245
    :implements: SEG-SREQ-246
    :implements: SEG-SREQ-524
    :implements: SEG-SREQ-525
    :implements: SEG-SREQ-527

    The rebuild judges at the revision the package records, and at the date
    of the snapshot timestamp that the recorded identifier carries. It takes
    the rules and the states of the design edges from the package. The snapshot
    identifier is minted again from the rebuilt scope and the rules of the package with
    the same timestamp.
    """
    design = stored.design
    recorded_id = str(design["snapshotId"])
    try:
        timestamp = datetime.strptime(recorded_id.split("-")[0], _TIMESTAMP_FORMAT).replace(
            tzinfo=UTC
        )
    except ValueError:
        return (
            Check(
                "rebuilt-evidence",
                CheckStatus.NOT_JUDGED,
                f"the identifier {recorded_id} carries no timestamp, so no date to judge at",
            ),
            Check(
                "snapshot-id",
                CheckStatus.FAILED,
                f"the identifier {recorded_id} is not one that the tool mints",
            ),
        )
    hashes = {node["id"]: records.digest_from_hex(node["hash"]) for node in design["nodeManifest"]}
    states = _recorded_states(stored)

    def recorded(from_id: str, to_id: str, kind: str) -> tuple[LinkState, bytes | None]:
        state = states.get((from_id, to_id, kind), LinkState.ACTIVE)
        if from_id not in hashes or to_id not in hashes:
            return LinkState.BROKEN, None
        if state in (LinkState.PENDING, LinkState.BROKEN):
            return state, None
        return state, commitment.edge_hash(from_id, to_id, kind, hashes[from_id], hashes[to_id])

    ends = [(edge["from"], edge["to"], edge["kind"]) for edge in design["designEdges"]]
    if "designEdgeStates" in stored.manifest and set(states) != set(ends):
        reason = "not rebuilt: the package does not record the states of exactly its design edges"
        return (
            Check("rebuilt-evidence", CheckStatus.NOT_JUDGED, reason),
            Check("snapshot-id", CheckStatus.NOT_JUDGED, reason),
        )
    source = composed.from_config(config, runs=runs)
    rebuilt_graph = graph.build(_RecordedDesign(source, {end: recorded(*end) for end in ends}))
    rules = satisfaction.starter_rules()
    if stored.rules:
        content = stored.rules[satisfaction.RULES_FILE]
        name = f"{satisfaction.RULES_FILE} in the package"
        rules = Rules(content, name, RulesSource.CASE)
    try:
        scope = collect_scope(
            rebuilt_graph, design["scope"], snapshot_timestamp=timestamp, rules=stored.rules
        )
        report = gates.package_gate(
            scope.subgraph,
            evaluation_date=timestamp.date(),
            current_revision=design["revision"],
            rules=rules,
        )
        record_document = _package.execution_coverage_record_document(
            scope, report, evaluation_date=timestamp.date()
        )
    except (ScopeError, RulesError, ValueError) as error:
        reason = f"the rebuild is not possible: {error}"
        return (
            Check("rebuilt-evidence", CheckStatus.NOT_JUDGED, reason),
            Check("snapshot-id", CheckStatus.NOT_JUDGED, reason),
        )
    differing = [
        label
        for label, rebuilt, recorded in (
            ("execution coverage record", record_document, stored.record),
            ("coverage report", _package.coverage_report_document(report), stored.report),
        )
        if _plain(rebuilt) != _plain(recorded)
    ]
    if differing:
        evidence = Check(
            "rebuilt-evidence",
            CheckStatus.FAILED,
            f"the rebuilt {' and the rebuilt '.join(differing)} differ from the recorded ones",
        )
    else:
        evidence = Check(
            "rebuilt-evidence",
            CheckStatus.PASSED,
            "the outcomes and findings rebuilt from the run bundles equal the recorded ones",
        )
    if scope.snapshot_id == recorded_id:
        snapshot = Check(
            "snapshot-id", CheckStatus.PASSED, f"the rebuilt scope mints the snapshot {recorded_id}"
        )
    else:
        snapshot = Check(
            "snapshot-id",
            CheckStatus.FAILED,
            f"the rebuilt scope mints {scope.snapshot_id}, and the package records {recorded_id}",
        )
    return evidence, snapshot


def _plain(document: Mapping[str, object]) -> object:
    """A document as plain JSON values, so that two spellings of one value compare equal."""
    return json.loads(json.dumps(document))


def _printable(name: str) -> str:
    """The name of a file, without a sign that could change the look of the report."""
    return name if name.isprintable() else ascii(name)


def _listed(names: Sequence[str]) -> str:
    """The first few names, and how many more there are."""
    shown = ", ".join(names[:_LISTED_LIMIT])
    rest = len(names) - _LISTED_LIMIT
    return f"{shown} and {rest} more" if rest > 0 else shown


def _joined(problems: Sequence[str]) -> str:
    return "; ".join(problems)


__all__ = [
    "CHECK_NAMES",
    "Check",
    "CheckStatus",
    "RulesStatement",
    "Verification",
    "VersionDifference",
    "is_digest",
    "verify",
]
