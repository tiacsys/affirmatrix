"""Verification suite for the commit that a documentation build names.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The tests work in
a workspace of the water-heater example (see ``heater_support``): a project of three
commits, with a documentation build for each. The first commit has the limit
90 °C, and the second one lowers it to 85 °C in the documentation. The third one
changes the code.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

import affirmed_edges
import case_configuration

from . import heater_support as support

pytestmark = pytest.mark.build_records

ACCEPT = ["--accept-build", "docs-build"]
REVIEWER = ["--role", "software maintainer", "--reason", "ok"]
RUN = "test-run=runs/1-start"
MARK = "case/uncommitted-builds.json"


@pytest.fixture
def heater(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> Path:
    """A workspace of the example in its first state, with the case synced."""
    return support.open_case(tmp_path, monkeypatch, capsys)


def _outdate(root: Path, state: str = support.LOWERED) -> tuple[str, str]:
    """Move the project on to ``state`` and keep the first build. Gives both commits."""
    old = (root / "generated" / "water-heater.sha").read_text(encoding="utf-8").strip()
    new = support.set_up(root, state)
    support.build_of(root, support.FIRST)
    assert old != new
    return old, new


def _dirty(root: Path, text: str = " M doc/index.rst\n") -> None:
    (root / "generated" / "water-heater.dirty").write_text(text, encoding="utf-8")


def _node(capsys, identifier: str, *options: str) -> dict:
    return json.loads(support.run(capsys, "node", "show", identifier, "--json", *options)[1])


@pytest.mark.parametrize("damage", ["no-sha", "no-dirty", "branch-name"])
def test_a_build_that_does_not_name_its_commit_is_refused(
    heater: Path, capsys, damage: str
) -> None:
    """A documentation build that does not say from which commit it is, is refused.

    The build of the example loses its commit file, or its file about uncommitted
    changes, or its commit file holds the name of a branch. :cmd:`case sync` and
    :cmd:`graph status` exit with status 2. The output names the build and the
    file. The case does not change.

    :verifies: SEG-SREQ-425
    :test-id: SEG-TS-573
    """
    file = "water-heater.dirty" if damage == "no-dirty" else "water-heater.sha"
    if damage == "branch-name":
        (heater / "generated" / file).write_text("main\n", encoding="utf-8")
    else:
        (heater / "generated" / file).unlink()
    before = support.files(heater / "case")

    for command in (["case", "sync"], ["graph", "status"]):
        status, text = support.run(capsys, *command)
        assert status == 2, command
        assert "docs-build" in text and file in text
    assert support.files(heater / "case") == before


def test_a_build_that_is_not_current_is_refused(heater: Path, capsys) -> None:
    """A build from an earlier commit is refused by every verb that reads it.

    The project gets its second commit, and the build is from the first one.
    :cmd:`case sync`, :cmd:`graph status`, :cmd:`edge show`, :cmd:`edge affirm`,
    :cmd:`proof check` and :cmd:`proof generate` exit with status 2. Each output
    names the build and both commits, and the case does not change. Only the proof
    verbs do not name the option that accepts the build. :cmd:`case check` reports
    that the inputs are not readable, with both commits.

    :verifies: SEG-SREQ-426
    :test-id: SEG-TS-574
    """
    old, new = _outdate(heater)
    before = support.files(heater / "case")
    scope = ["--scope", "WH-NEED-1", "--input", RUN]

    for command in (
        ["case", "sync"],
        ["graph", "status"],
        ["edge", "show"],
        ["edge", "affirm", "--kind", "Refines", *REVIEWER],
        ["proof", "check", *scope],
        ["proof", "generate", *scope],
    ):
        status, text = support.run(capsys, *command)
        assert status == 2, command
        assert all(part in text for part in ("docs-build", old, new)), text
        assert ("--accept-build docs-build" in text) is (command[0] != "proof")
    status, text = support.run(capsys, "case", "check", "--json")
    assert status == 1
    assert old in json.loads(text)["producerReason"]
    assert support.files(heater / "case") == before


def test_a_build_that_cannot_be_compared_is_refused(heater: Path, capsys) -> None:
    """A build is refused when git cannot read the repository that it was built from.

    The repository of the project loses its git data. :cmd:`case sync` exits
    with status 2, also when the operator accepts the build. The output names
    the build and the repository.

    :verifies: SEG-SREQ-427
    :test-id: SEG-TS-575
    """
    (heater / "water-heater" / ".git").rename(heater / "elsewhere")

    for options in ([], ACCEPT):
        status, text = support.run(capsys, "case", "sync", *options)
        assert status == 2
        assert "docs-build" in text and "water-heater" in text


def test_the_sources_of_an_accepted_build_are_read_at_its_commit(heater: Path, capsys) -> None:
    """With an accepted build, the source files are read as the commit of the build holds them.

    The project moves to its third commit, which changes the code, and the build is
    from the first one. :cmd:`case sync` with the build accepted exits with status
    0 and leaves the hashes of the code as they were after the first sync.
    :cmd:`node show` gives the code with the limit 90, although the file in the
    working tree says 85.

    :verifies: SEG-SREQ-428
    :test-id: SEG-TS-576
    """
    document = heater / "case" / "nodes" / "implementations.jsonld"
    before = document.read_bytes()
    _outdate(heater, support.FOLLOWED)
    assert b"85" in (heater / "water-heater" / "src" / "heater.c").read_bytes()

    status, text = support.run(capsys, "case", "sync", *ACCEPT)

    assert status == 0, text
    assert document.read_bytes() == before
    shown = _node(capsys, "IMPL-heater_is_on", *ACCEPT)
    body = next(one for one in shown["hashes"] if one["name"] == "bodyHash")
    assert "90" in body["content"] and "85" not in body["content"]
    assert body["status"] == "matching"


def test_a_record_gets_the_commit_of_an_accepted_build(heater: Path, capsys) -> None:
    """Records and affirmations made from an accepted build name the commit of that build.

    The project moves to its second commit, and then to its third one with the
    build of the second. The operator accepts it. :cmd:`case sync` records the
    second commit for the requirement that changed. :cmd:`edge affirm`, without a
    revision, records the second commit for both ends, although the code has
    changed since.

    :verifies: SEG-SREQ-429
    :test-id: SEG-TS-577
    """
    second = support.set_up(heater, support.LOWERED)
    third = support.set_up(heater, support.FOLLOWED)
    support.build_of(heater, support.LOWERED)
    link = ["--from", "IMPL-heater_is_on", "--to", "WH-REQ-1"]

    assert support.run(capsys, "case", "sync", *ACCEPT)[0] == 0
    (recorded, *_) = _node(capsys, "WH-REQ-1", *ACCEPT)["hashes"]
    assert recorded["recordedRevision"] == second
    status, text = support.run(capsys, "edge", "affirm", *link, *REVIEWER, *ACCEPT)
    assert status == 0, text

    events = json.dumps(affirmed_edges.affirmations(heater / "case"))
    assert second in events
    assert third not in events


def test_builds_from_two_commits_of_one_repository_are_refused(heater: Path, capsys) -> None:
    """Two builds from different commits of one repository are refused, also when accepted.

    The configuration reads the requirements from a second build of the same
    repository. The first build is current and the second one is from the commit
    before. :cmd:`case sync` exits with status 2, without and with the second
    build accepted. The output with the build accepted names both builds and both
    commits.

    :verifies: SEG-SREQ-430
    :test-id: SEG-TS-578
    """
    new = support.set_up(heater, support.LOWERED)
    old = (support.EXAMPLE / support.FIRST / "generated" / "water-heater.sha").read_text().strip()

    def change(project: dict, local: dict) -> None:
        project["inputs"]["other-docs"] = {"kind": "docs-build", "built-from": ["water-heater"]}
        (entry, run) = project["records"]
        needs = {**entry, "input": "other-docs", "types": {"requirement": "Requirement"}}
        needs["reader-options"] = {"export": "needs.json", "source-folder": "doc"}
        entry["types"] = {
            name: kind for name, kind in entry["types"].items() if name != "requirement"
        }
        project["records"] = [entry, needs, run]
        local["other-docs"] = str(support.EXAMPLE / support.FIRST / "generated")

    case_configuration.edit(heater / "case", change)

    assert support.run(capsys, "case", "sync")[0] == 2
    status, text = support.run(capsys, "case", "sync", "--accept-build", "other-docs")
    assert status == 2
    assert all(part in text for part in ("other-docs", "docs-build from", old, new)), text


def test_a_build_from_two_repositories_names_both_commits(heater: Path, capsys) -> None:
    """A build from two repositories is compared with both, and each record gets its own.

    The code of the example stands in a second repository, and the build names a
    commit of each one. :cmd:`case sync` exits with status 0. :cmd:`node show` gives
    the commit of the documentation for a requirement, and the commit of the code for
    an implementation. Then the second repository gets a new commit. :cmd:`case sync`
    exits with status 2 and names this repository and both of its commits. With the
    build accepted, it exits with status 0. Without the commit of the second
    repository, the build is refused, also when it is accepted.

    :verifies: SEG-SREQ-420
    :verifies: SEG-SREQ-425
    :verifies: SEG-SREQ-426
    :test-id: SEG-TS-595
    """
    build = heater / "generated"
    text_commit = (build / "water-heater.sha").read_text(encoding="utf-8").strip()
    code = heater / "code"
    shutil.copytree(heater / "water-heater", code, ignore=shutil.ignore_patterns(".git", "doc"))
    support.git(code, "init", "--quiet")
    support.git(code, "add", "--all")
    support.git(code, "commit", "--quiet", "--message", "Write the code")
    code_commit = support.git(code, "rev-parse", "HEAD")
    (build / "code.sha").write_text(f"{code_commit}\n", encoding="utf-8")
    (build / "code.dirty").write_text("", encoding="utf-8")

    def change(project: dict, local: dict) -> None:
        project["inputs"]["code"] = {"kind": "repository"}
        project["inputs"]["docs-build"]["built-from"] = ["water-heater", "code"]
        project["records"][0].update({"text-in": "water-heater", "code-in": "code"})
        local["code"] = str(code)

    case_configuration.edit(heater / "case", change)

    status, text = support.run(capsys, "case", "sync")
    assert status == 0, text
    for identifier, commit in (("WH-REQ-1", text_commit), ("IMPL-heater_is_on", code_commit)):
        revisions = {one["recordedRevision"] for one in _node(capsys, identifier)["hashes"]}
        assert revisions == {commit}, identifier

    support.git(code, "commit", "--quiet", "--allow-empty", "--message", "Go on")
    status, text = support.run(capsys, "case", "sync")
    assert status == 2
    now = support.git(code, "rev-parse", "HEAD")
    assert all(part in text for part in ("docs-build", "from code at", code_commit, now))
    assert support.run(capsys, "case", "sync", *ACCEPT)[0] == 0
    (build / "code.sha").unlink()
    status, text = support.run(capsys, "case", "sync", *ACCEPT)
    assert status == 2
    assert "code.sha" in text


@pytest.mark.parametrize("name", ["nowhere", "water-heater", "test-run"])
def test_only_a_build_that_is_read_can_be_accepted(heater: Path, capsys, name: str) -> None:
    """An accepted name that is no documentation build of the configuration is refused.

    The operator accepts, in turn, a name that is not declared, the repository and
    the verification run. :cmd:`case sync` exits with status 2, and the output holds
    the name. The build of the example is current, and accepting it changes nothing:
    :cmd:`case sync` exits with status 0.

    :verifies: SEG-SREQ-431
    :test-id: SEG-TS-579
    """
    status, text = support.run(capsys, "case", "sync", "--accept-build", name)

    assert status == 2
    assert repr(name) in text
    assert support.run(capsys, "case", "sync", *ACCEPT)[0] == 0


def test_a_proof_accepts_no_build_that_is_not_current(heater: Path, capsys) -> None:
    """Proof check and proof generate have no way to accept a build.

    Both verbs, given the option that accepts the build of the example, end with an
    argument error and exit status 2. Their help does not list the option.

    :verifies: SEG-SREQ-436
    :test-id: SEG-TS-580
    """
    for verb in ("check", "generate"):
        command = ["proof", verb, "--scope", "WH-NEED-1", "--input", RUN]
        status, text = support.run(capsys, *command, *ACCEPT)
        assert status == 2
        assert "--accept-build" in text
        assert "--accept-build" not in support.run(capsys, "proof", verb, "--help")[1]


def test_a_build_with_uncommitted_changes_marks_the_case(heater: Path, capsys) -> None:
    """A sync from a build with uncommitted changes warns and marks the case until a clean one.

    The build of the example says that one file had an uncommitted change.
    :cmd:`case sync` exits with status 0, warns with the name of the build, and the
    case holds a mark with this name. Then the build says that nothing was changed.
    :cmd:`case sync` gives no warning, and the case is, file by file, as it was
    before the first of these syncs.

    :verifies: SEG-SREQ-432
    :verifies: SEG-SREQ-433
    :test-id: SEG-TS-581
    """
    clean = support.files(heater / "case")
    _dirty(heater)

    status, text = support.run(capsys, "case", "sync")
    assert status == 0
    assert "warning" in text and "docs-build" in text
    assert '"docs-build"' in (heater / MARK).read_text(encoding="utf-8")

    _dirty(heater, "")
    status, text = support.run(capsys, "case", "sync")
    assert status == 0
    assert "warning" not in text
    assert support.files(heater / "case") == clean


def test_a_proof_needs_a_build_without_uncommitted_changes(heater: Path, capsys) -> None:
    """The proof verbs refuse a build with uncommitted changes, and a case with the mark.

    Every link of the example is affirmed, and :cmd:`proof check` over one need exits
    with status 0. With a build that had uncommitted changes, :cmd:`proof check` and
    :cmd:`proof generate` exit with status 2 and name the build. After a sync from
    that build, the clean build comes back. Both verbs still exit with status 2,
    because the case holds the mark. A sync from the clean build makes
    :cmd:`proof generate` exit with status 0.

    :verifies: SEG-SREQ-434
    :test-id: SEG-TS-582
    """
    scope = ["--scope", "WH-NEED-1", "--input", RUN]
    for need in ("WH-NEED-1", "WH-NEED-2"):
        assert support.run(capsys, "edge", "affirm", "--below", need, *REVIEWER)[0] == 0
    affirmed_edges.commit_case(heater / "case")
    assert support.run(capsys, "proof", "check", *scope)[0] == 0

    def refused() -> bool:
        results = [support.run(capsys, "proof", verb, *scope) for verb in ("check", "generate")]
        return all(status == 2 and "docs-build" in text for status, text in results)

    _dirty(heater)
    assert refused()
    assert support.run(capsys, "case", "sync")[0] == 0
    _dirty(heater, "")
    assert refused()
    assert not list((heater / "case" / "proofs").iterdir())
    assert support.run(capsys, "case", "sync")[0] == 0
    status, text = support.run(capsys, "proof", "generate", *scope)
    assert status == 0, text


def test_an_affirmation_needs_a_revision_behind_a_build_with_uncommitted_changes(
    heater: Path, capsys
) -> None:
    """Edge affirm finds no revision behind a build that had uncommitted changes.

    The build of the example says that one file had an uncommitted change.
    :cmd:`edge affirm` without a revision exits with status 2, names the build and
    changes no file of the case. With a full commit hash given, it exits with
    status 0.

    :verifies: SEG-SREQ-435
    :test-id: SEG-TS-583
    """
    _dirty(heater)
    before = support.files(heater / "case")
    command = ["edge", "affirm", "--kind", "Refines", *REVIEWER]

    status, text = support.run(capsys, *command)
    assert status == 2
    assert "docs-build" in text
    assert support.files(heater / "case") == before

    assert support.run(capsys, *command, "--revision", "1" * 40)[0] == 0


def _digest(directory: Path) -> str:
    """The digest of a directory, by the recipe that the manual gives for a run bundle."""
    entries = sorted(
        (path.relative_to(directory).as_posix().encode(), path)
        for path in directory.rglob("*")
        if path.is_file()
    )
    lines = b"".join(
        hashlib.sha256(path.read_bytes()).hexdigest().encode() + b"  " + name + b"\n"
        for name, path in entries
    )
    return f"sha256:{hashlib.sha256(lines).hexdigest()}"


def test_a_package_names_its_documentation_build_and_the_verifier_checks_it(
    heater: Path, capsys
) -> None:
    """A package records the digest of its build, proof show reports it, proof verify checks it.

    A package is made over one need of the example. :cmd:`proof show` reports one digest
    for the documentation builds. It is the digest of the folder of the build.
    :cmd:`proof verify` makes the check of the builds only when a build is given. With
    the build of the package, the check is passed and the exit status is 0. With the
    build of the next state, the check is failed, its detail names the folder, and the
    exit status is 1.

    :verifies: SEG-SREQ-437
    :verifies: SEG-SREQ-438
    :verifies: SEG-SREQ-439
    :verifies: SEG-SREQ-440
    :test-id: SEG-TS-584
    """
    assert support.run(capsys, "edge", "affirm", "--below", "WH-NEED-1", *REVIEWER)[0] == 0
    affirmed_edges.commit_case(heater / "case")
    scope = ["--scope", "WH-NEED-1", "--input", RUN]
    status, text = support.run(capsys, "proof", "generate", *scope)
    assert status == 0, text
    (package,) = [path.name for path in (heater / "case" / "proofs").iterdir()]

    digest = _digest(heater / "generated")
    shown = json.loads(support.run(capsys, "proof", "show", "--json", package)[1])
    assert shown["documentationBuilds"] == [digest]
    assert digest in support.run(capsys, "proof", "show", package)[1]

    def check(*options: str) -> tuple[int, dict]:
        status, text = support.run(capsys, "proof", "verify", "--json", package, *options)
        checks = {one["name"]: one for one in json.loads(text)["checks"]}
        return status, checks["build-digests"]

    status, made = check()
    assert (status, made["status"]) == (0, "not made")
    status, made = check("--input", "docs-build=generated")
    assert (status, made["status"]) == (0, "passed")
    other = support.EXAMPLE / support.LOWERED / "generated"
    status, made = check("--input", f"docs-build={other}")
    assert (status, made["status"]) == (1, "failed")
    assert str(other) in made["detail"]
