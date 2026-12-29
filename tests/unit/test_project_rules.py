"""Developer tests of the proof commands for a case with rules of its own.

They use the case and the helpers of the acceptance tests, and look at what these tests
do not: which rules the engine gets, wrong manifests, and paths that are hard to compare.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

import affirmatrix.config
import affirmed_edges
from affirmatrix import _rules, _rules_process, drift, satisfaction
from affirmatrix.cli import _proof, _repository
from specification import project_rules_support as support
from specification.evidence_support import Session
from specification.heater_support import git
from specification.project_rules_support import CORE, LENIENT, RULES_FILE, STRICT, VERDICT
from specification.proof_verify_support import copy_package, edit

MANIFEST = "evidence_manifest"


@pytest.fixture
def opened(tmp_path: Path, capsys) -> Session:
    """A case with links that nobody has affirmed, which its own rules accept."""
    made = support.judged_case(tmp_path, capsys, unaffirmed="Implements")
    support.bring_rules(made.case, LENIENT)
    return made


def _statuses(answer: support.Answer) -> dict[str, str]:
    return {name: check["status"] for name, check in support.checks(answer).items()}


def test_the_engine_gets_only_the_rules_of_the_case(
    opened: Session, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No command evaluates the verdict.lp of affirmatrix for a case that names other rules."""
    given = []
    for module in (_rules, _rules_process):
        derive = module.derive

        def noted(text: str, *rest: object, derive=derive, **options: object) -> object:
            given.append(text)
            return derive(text, *rest, **options)

        monkeypatch.setattr(module, "derive", noted)
    core = drift.core_rules().decode("utf-8")

    def evaluated() -> list[str]:
        found = [text for text in given if text != core]
        given.clear()
        return found

    assert support.judge(capsys, opened, "check").status == 0
    assert evaluated() == [LENIENT]
    package = support.generate(capsys, opened)
    assert evaluated() == [LENIENT]
    assert support.verify(capsys, opened, package).status == 0
    assert evaluated() == [LENIENT]
    support.bring_rules(opened.case, STRICT)
    assert support.verify(capsys, opened, package).status == 0
    assert evaluated() == [LENIENT]


# ── The verifier ────────────────────────────────────────────────────────────


def _rename(to: str) -> Callable[[dict], None]:
    return lambda manifest: manifest["rules"][1].update(file=to)


@pytest.mark.parametrize(
    ("change", "named"),
    [
        (_rename("../x"), "'../x'"),
        (_rename("/etc/hostname"), "'/etc/hostname'"),
        (_rename("coverage_report.jsonld"), "'coverage_report.jsonld'"),
        (_rename(CORE), "it names core.lp, core.lp"),
        (lambda manifest: manifest["rules"].pop(), "it names core.lp"),
        (lambda manifest: manifest["rules"].clear(), "it names none"),
    ],
    ids=["parent", "absolute", "another file", "core two times", "only core", "empty"],
)
def test_a_manifest_that_does_not_name_the_two_files_is_refused(
    opened: Session, tmp_path: Path, capsys, change: Callable[[dict], None], named: str
) -> None:
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")
    (package.parent / "x").write_text(LENIENT, encoding="utf-8")
    edit(package, MANIFEST, change)
    answer = support.verify(capsys, opened, package)
    assert answer.status == 2
    assert named in answer.text


@pytest.mark.parametrize("file", [CORE, VERDICT])
@pytest.mark.parametrize("how", ["absent", "link", "folder"])
def test_a_file_of_rules_that_the_package_does_not_hold_is_refused(
    opened: Session, tmp_path: Path, capsys, file: str, how: str
) -> None:
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")
    path = package / file
    if how == "link":
        path.rename(tmp_path / file)
        path.symlink_to(tmp_path / file)
    else:
        path.unlink()
    if how == "folder":
        path.mkdir()
    answer = support.verify(capsys, opened, package)
    assert answer.status == 2
    assert file in answer.text


def test_an_accepted_link_is_named_and_does_not_fail_the_check_of_the_affirmations(
    opened: Session, tmp_path: Path, capsys
) -> None:
    package = support.generate(capsys, opened)
    answer = support.verify(capsys, opened, package, "--affirmations")
    check = support.checks(answer)["affirmations"]
    assert (answer.status, check["status"]) == (0, "passed")
    assert "(Implements): pending" in check["detail"]

    # With the rules of affirmatrix, the same links fail two checks, whatever the claim is.
    claims = copy_package(package, tmp_path, "claims")
    (claims / VERDICT).write_bytes(support.rules_of_affirmatrix())
    answer = support.verify(capsys, opened, claims, "--affirmations")
    assert answer.status == 1
    assert _statuses(answer)["affirmations"] == _statuses(answer)["unblocked"] == "failed"


def test_a_note_with_the_reason_of_affirmatrix_for_an_unready_link_passes_all_checks(
    opened: Session, capsys
) -> None:
    rules = LENIENT.replace(support.ACCEPTED_LINK, "strong edge not active")
    support.bring_rules(opened.case, rules)
    package = support.generate(capsys, opened)
    answer = support.verify(capsys, opened, package)
    assert answer.status == 0, answer.text


def test_a_design_edge_without_a_recorded_state_fails_and_leaves_the_evidence_unjudged(
    opened: Session, tmp_path: Path, capsys
) -> None:
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")
    edit(package, MANIFEST, lambda manifest: manifest["designEdgeStates"].pop())
    answer = support.verify(capsys, opened, package)
    assert _statuses(answer)["rebuilt-evidence"] == "not judged"
    assert _statuses(answer)["agreement"] == "failed"
    assert answer.status == 1


# ── Rules that the last commit holds ────────────────────────────────────────


def test_a_link_that_leads_to_another_committed_file_is_not_committed(
    opened: Session, capsys
) -> None:
    """The commit holds both files, but its link leads to the other one."""
    support.write_rules(opened.case, STRICT, "rules/strict.lp")
    link = opened.case / "chosen.lp"
    link.symlink_to("rules/strict.lp")
    support.name_rules(opened.case, "chosen.lp")
    affirmed_edges.commit_case(opened.case)
    link.unlink()
    link.symlink_to(RULES_FILE)

    answer = support.judge(capsys, opened, "generate")
    assert answer.status == 2
    assert "chosen.lp with its present content" in answer.text

    affirmed_edges.commit_case(opened.case)
    assert support.generate(capsys, opened).is_dir()


@pytest.mark.parametrize("name", ["rules/../rules/project.lp", "./rules/project.lp", "{case}/{0}"])
def test_another_spelling_of_the_path_is_the_same_file(opened: Session, capsys, name: str) -> None:
    support.name_rules(opened.case, name.format(RULES_FILE, case=opened.case.resolve()))
    affirmed_edges.commit_case(opened.case)
    answer = support.judge(capsys, opened, "check")
    assert (answer.status, answer.err) == (0, "")
    assert support.generate(capsys, opened).is_dir()


def test_a_commit_without_a_configuration_that_can_be_read_names_no_rules(
    opened: Session, capsys
) -> None:
    path = opened.case / "affirmatrix.yaml"
    good = path.read_text(encoding="utf-8")
    path.write_text("a: [", encoding="utf-8")
    git(opened.case, "commit", "--quiet", "--all", "--message", "A mistake")
    path.write_text(good, encoding="utf-8")
    answer = support.judge(capsys, opened, "generate")
    assert answer.status == 2
    assert "does not name" in answer.text


def test_the_rules_of_a_case_that_cannot_be_read_are_an_error(tmp_path: Path) -> None:
    with pytest.raises(satisfaction.RulesError, match="cannot be read"):
        satisfaction.rules_for(tmp_path)


def test_a_design_edge_to_an_item_that_the_package_does_not_hold_is_no_crash(
    opened: Session, tmp_path: Path, capsys
) -> None:
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")

    def drop(design: dict) -> None:
        ends = {edge["from"] for edge in design["designEdges"] if edge["kind"] == "Implements"}
        design["nodeManifest"] = [n for n in design["nodeManifest"] if n["id"] != min(ends)]

    edit(package, "design_consistency_proof", drop)
    answer = support.verify(capsys, opened, package)
    assert answer.status == 1
    assert _statuses(answer)["root"] == _statuses(answer)["rebuilt-evidence"] == "failed"


def test_a_history_that_cannot_be_read_is_named_when_the_case_names_no_rules(
    opened: Session, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    support.case_configuration.edit(opened.case, lambda project, _: project.pop(support.KEY))

    def broken(*_: object) -> bytes:
        raise _repository.RepositoryError("a broken object")

    monkeypatch.setattr(_repository, "read_committed_file", broken)
    answer = support.judge(capsys, opened, "check")
    assert "nobody can say whether the last commit of the case names other rules" in answer.err


def test_a_case_without_a_history_and_without_rules_needs_no_note(opened: Session, capsys) -> None:
    support.case_configuration.edit(opened.case, lambda project, _: project.pop(support.KEY))
    shutil.rmtree(opened.case / ".git")
    assert "names" not in support.judge(capsys, opened, "check").err


def test_config_show_gives_an_absolute_path_in_the_case_from_its_folder(
    opened: Session, capsys
) -> None:
    support.name_rules(opened.case, str(opened.case / RULES_FILE))
    answer = support.ask(capsys, "config", "show", "--json", "--case", str(opened.case))
    assert answer.document["rules"] == {"source": "case", "file": RULES_FILE}


def test_a_file_that_the_enclosing_repository_replaces_is_not_committed(
    opened: Session, capsys
) -> None:
    """The case is a folder of a repository, whose commit names rules and hides it."""
    shutil.rmtree(opened.case / ".git")
    root = opened.case.parent
    git(root, "init", "--quiet")
    support.case_configuration.edit(opened.case, lambda project, _: project.pop(support.KEY))
    git(root, "add", "--all", opened.case.name)
    git(root, "commit", "--quiet", "--message", "Without a key")
    plain = git(root, "rev-parse", f"HEAD:{opened.case.name}/affirmatrix.yaml")
    support.name_rules(opened.case, RULES_FILE)
    git(root, "commit", "--quiet", "--all", "--message", "With a key")
    git(root, "replace", f"HEAD:{opened.case.name}/affirmatrix.yaml", plain)
    config = affirmatrix.config.load(opened.case)
    none = dataclasses.replace(config, verdict_rules=None)
    assert RULES_FILE in _proof._not_committed(none, satisfaction.rules_for(None))


# ── Rules that need too much memory ─────────────────────────────────────────

LIMITED = """
import resource, sys
resource.setrlimit(resource.RLIMIT_AS, (500 << 20, 500 << 20))
from affirmatrix.cli import main
sys.exit(main(sys.argv[1:]))
"""


@pytest.mark.skipif(sys.platform != "linux", reason="only Linux limits the memory in this way")
def test_the_verifier_says_that_the_rules_need_too_much_memory(
    opened: Session, tmp_path: Path, capsys
) -> None:
    package = copy_package(support.generate(capsys, opened), tmp_path, "changed")
    names = [f"X{number}" for number in range(12)]
    conditions = ", ".join(f"node({name}, _)" for name in names)
    with (package / VERDICT).open("a", encoding="utf-8") as rules:
        rules.write(f"all({', '.join(names)}) :- {conditions}.\n")
        rules.write(f'note(scope, "x") :- all({", ".join("_" * len(names))}).\n')
    arguments = ["proof", "verify", str(package), "--json", *opened.evidence_args()]
    done = subprocess.run(
        [sys.executable, "-c", LIMITED, *arguments], capture_output=True, text=True, check=False
    )
    assert done.stderr == ""
    checks = {one["name"]: one for one in json.loads(done.stdout)["checks"]}
    assert checks["rebuilt-evidence"]["status"] == "not judged"
    assert "the rules need more memory than there is" in checks["rebuilt-evidence"]["detail"]
    assert done.returncode == 2
