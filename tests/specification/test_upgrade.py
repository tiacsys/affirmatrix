"""Verification suite for the upgrade of a case of the earlier format.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the software requirement named in its ``:verifies:`` marker.

The old case is a fixture that an earlier version wrote (``tests/fixtures/old_case``). The
expected values come from its commits and its files, read with git and without affirmatrix.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from affirmatrix.case import AffirmationStore
from affirmatrix.cli import main
from affirmatrix.records import LinkState

from . import provenance_support as support
from .evidence_support import LEGACY_CASE, run, snapshot
from .provenance_support import ALICE, BOB, git, moment

pytestmark = support.requires_git

HISTORY = Path(__file__).parents[1] / "fixtures" / "old_case" / "history.stream"
NAMESPACE = "https://example.org/water-heater"
FORMER = "https://affirmatrix.dev/case"
EVENTS = "events/review_events.jsonld"
KINDS = ("refines", "implements", "verifies")


@dataclass(frozen=True)
class Old:
    """An old case, the file for its upgraded history, and the calls on both."""

    case: Path
    output: Path

    def upgrade(self, capsys, *options: str) -> tuple[int, str, str]:
        capsys.readouterr()
        arguments = ("case", "upgrade", "--case", str(self.case), "--output", str(self.output))
        status = main([*arguments, *options])
        captured = capsys.readouterr()
        return status, captured.out, captured.err

    def upgraded(self, capsys, *options: str) -> str:
        """Upgrade the case, make the branch and switch to it. The report is returned."""
        status, out, err = self.upgrade(capsys, *options)
        assert status == 0, err
        import_stream(self.case, self.output)
        git(self.case, "switch", "-q", "case-upgraded")
        return out

    def refused(self, capsys, *options: str) -> str:
        """The reason of a refusal, which leaves the case as it is and writes no file."""
        before, existed = snapshot(self.case), self.output.exists()
        status, out, err = self.upgrade(capsys, *options)
        assert status == 2, out
        assert snapshot(self.case) == before
        assert self.output.exists() == existed
        return out + err


def import_stream(case: Path, stream: Path) -> None:
    with stream.open("rb") as source:
        subprocess.run(["git", "fast-import", "--quiet"], cwd=case, stdin=source, check=True)


def commits(case: Path, branch: str) -> list[str]:
    return git(case, "rev-list", "--reverse", branch).split()


def shown(case: Path, commit: str, form: str) -> str:
    return git(case, "show", "--no-patch", f"--format={form}", commit)


def document(case: Path, revision: str, path: str) -> dict[str, Any]:
    return json.loads(git(case, "show", f"{revision}:{path}"))


def paths(case: Path, revision: str) -> set[str]:
    return set(git(case, "ls-tree", "-r", "--name-only", revision).splitlines())


def chain(case: Path, revision: str = "HEAD") -> list[dict[str, Any]]:
    """The acts of a commit, the first one first. Each name is the hash of its file."""
    following = {}
    for path in paths(case, revision):
        if path.startswith("acts/"):
            raw = subprocess.run(
                ["git", "show", f"{revision}:{path}"], cwd=case, capture_output=True, check=True
            ).stdout
            name = path.removeprefix("acts/").removesuffix(".jsonld")
            assert hashlib.sha256(raw).hexdigest() == name
            act = json.loads(raw)
            following[act.get("seg:previousAct")] = (name, act)
    line, last = [], None
    while last in following:
        last, act = following[last]
        line.append(act)
    assert len(line) == len(following)
    return line


def change_events(old: Old, change) -> None:
    path = old.case / EVENTS
    content = json.loads(path.read_text(encoding="utf-8"))
    content["@graph"] = change(content["@graph"])
    path.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8")


@pytest.fixture
def old(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Old:
    """The old case on its branch ``case``. Bob is the person who upgrades it."""
    support.isolate(monkeypatch, tmp_path)
    monkeypatch.setenv("GIT_COMMITTER_NAME", BOB.name)
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", BOB.email)
    root = tmp_path / "old" / "case"
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", "case")
    import_stream(root, HISTORY)
    git(root, "reset", "-q", "--hard", "case")
    return Old(case=root, output=tmp_path / "upgraded.stream")


def test_each_commit_keeps_its_person_its_date_and_its_message(old: Old, capsys) -> None:
    """Every commit of the old case has one upgraded commit, in the same order.

    Each has the author, the author date and the message of the old commit, and names the
    old commit in one more line. The committer is the person who upgraded.

    :test-id: SEG-TS-630
    :verifies: SEG-SREQ-485, SEG-SREQ-488
    """
    old.upgraded(capsys)

    before, after = commits(old.case, "case"), commits(old.case, "case-upgraded")
    assert len(before) == len(after) == 5
    for one, other in zip(before, after, strict=True):
        assert shown(old.case, other, "%an%n%ae%n%aI%n%s") == shown(
            old.case, one, "%an%n%ae%n%aI%n%s"
        )
        message = shown(old.case, one, "%B").strip()
        assert shown(old.case, other, "%B").strip() == f"{message}\n\nUpgraded-from: {one}"
        assert shown(old.case, other, "%cn <%ce>") == f"{BOB.name} <{BOB.email}>"


def test_the_line_that_names_the_old_commit_joins_the_signed_off_line(old: Old, capsys) -> None:
    """A message that ends with Signed-off-by keeps it as a line that git reads.

    :test-id: SEG-TS-631
    :verifies: SEG-SREQ-488
    """
    signed = "Signed-off-by: Alice Example <alice@example.org>"
    (old.case / "note.txt").write_text("a note\n", encoding="utf-8")
    replaced = support.commit(old.case, f"Add a note\n\nThe reason.\n\n{signed}\n")

    old.upgraded(capsys)

    trailers = git(old.case, "show", "--no-patch", "--format=%(trailers:only)", "HEAD")
    assert trailers.splitlines() == [signed, f"Upgraded-from: {replaced}"]
    assert (old.case / "note.txt").read_text(encoding="utf-8") == "a note\n"


def test_the_review_events_of_a_commit_become_acts(old: Old, capsys) -> None:
    """Each run of events with one role and one reason is an act of the same commit.

    The third commit affirmed three links with two reasons, so it adds two acts. All acts
    form one chain. They hold the events in their order, with the affirmed hash that the
    old edge record has.

    :test-id: SEG-TS-632
    :verifies: SEG-SREQ-487
    """
    old.upgraded(capsys)

    after = commits(old.case, "case-upgraded")
    assert [len(chain(old.case, commit)) for commit in after] == [0, 0, 2, 3, 4]
    acts = chain(old.case)
    assert [(act["seg:affirmingRole"], len(act["seg:affirmations"])) for act in acts] == [
        ("requirements engineer", 2),
        ("requirements engineer", 1),
        ("software maintainer", 3),
        ("test engineer", 3),
    ]
    events = document(old.case, "case", EVENTS)["@graph"]
    affirmations = [
        {**one, "seg:affirmingRole": act["seg:affirmingRole"], "seg:reason": act["seg:reason"]}
        for act in acts
        for one in act["seg:affirmations"]
    ]
    hashes = {
        (edge["type"], edge["seg:from"], edge["seg:to"]): edge["seg:edgeHash"]
        for kind in KINDS
        for edge in document(old.case, "case", f"edges/{kind}.jsonld")["@graph"]
    }
    for event, affirmation in zip(events, affirmations, strict=True):
        digest = affirmation.pop("seg:edgeHash")
        assert digest == hashes[event["seg:relation"], event["seg:from"], event["seg:to"]]
        assert affirmation == {
            name: value for name, value in event.items() if name not in ("id", "type")
        }


def test_every_upgraded_commit_has_the_present_format(old: Old, capsys) -> None:
    """The records of every commit are the old ones, under the namespace of the new case.

    No edge record holds a state or a hash, and no commit has the old document of events
    or the old schema. The verdict on every link is the one of the old case.

    :test-id: SEG-TS-633
    :verifies: SEG-SREQ-486
    """
    old.upgraded(capsys, "--namespace", f"{NAMESPACE}/")

    pairs = zip(commits(old.case, "case"), commits(old.case, "case-upgraded"), strict=True)
    for before, after in pairs:
        files = paths(old.case, after)
        assert EVENTS not in files
        assert "schema/review_event.schema.json" not in files
        assert "schema/act.schema.json" in files
        for path in paths(old.case, before):
            if not path.startswith(("nodes/", "edges/")):
                continue
            expected = document(old.case, before, path)["@graph"]
            for entry in expected:
                entry.pop("seg:linkState", None)
                if path.startswith("edges/"):
                    entry.pop("seg:edgeHash", None)
                for name in ("id", "seg:from", "seg:to"):
                    if name in entry:
                        entry[name] = entry[name].replace(FORMER, NAMESPACE)
            assert document(old.case, after, path)["@graph"] == expected
    assert run(capsys, "case", "init", "--case", str(old.case), "--namespace", NAMESPACE)[0] == 0
    status, out = run(capsys, "graph", "check", "--case", str(old.case), "--json")
    assert status == 0
    assert json.loads(out)["edgesByKind"] == {"Implements": 3, "Refines": 3, "Verifies": 3}
    store = AffirmationStore(root=old.case, namespace=NAMESPACE)
    assert [edge.state for edge in store.edges()] == [LinkState.ACTIVE] * 9


def test_a_case_with_test_evidence_and_a_proof_is_upgraded(old: Old, capsys) -> None:
    """Records of tests, node hashes in the events and a stored proof do not stop the upgrade.

    The proof stays as it is, byte for byte.

    :test-id: SEG-TS-634
    :verifies: SEG-SREQ-486, SEG-SREQ-487
    """
    for path in old.case.iterdir():
        if path.name != ".git":
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    shutil.copytree(LEGACY_CASE / "case", old.case, dirs_exist_ok=True)
    support.commit(old.case, "another case", committer=ALICE, committed=moment(1))

    old.upgraded(capsys)

    proofs = snapshot(LEGACY_CASE / "case" / "proofs")
    assert proofs
    assert snapshot(old.case / "proofs") == proofs
    assert sum(len(act["seg:affirmations"]) for act in chain(old.case)) == 6
    assert run(capsys, "case", "init", "--case", str(old.case), "--namespace", FORMER)[0] == 0
    assert run(capsys, "graph", "check", "--case", str(old.case))[0] == 0


def test_a_case_that_began_again_keeps_the_affirmations_of_each_commit(old: Old, capsys) -> None:
    """A commit that removed all review events has no act, and the next act is a first one.

    :test-id: SEG-TS-635
    :verifies: SEG-SREQ-487
    """
    events = json.loads((old.case / EVENTS).read_text(encoding="utf-8"))["@graph"]
    edges = {kind: (old.case / f"edges/{kind}.jsonld").read_text("utf-8") for kind in KINDS}
    for kind, text in edges.items():
        content = json.loads(text)
        for edge in content["@graph"]:
            edge["seg:linkState"] = "pending"
            edge.pop("seg:edgeHash")
        (old.case / f"edges/{kind}.jsonld").write_text(json.dumps(content), encoding="utf-8")
    (old.case / EVENTS).unlink()
    support.commit(old.case, "begin again")
    (old.case / "edges/refines.jsonld").write_text(edges["refines"], encoding="utf-8")
    (old.case / EVENTS).write_text(json.dumps({"@graph": events[:3]}), encoding="utf-8")
    support.commit(old.case, "affirm again", committer=ALICE, committed=moment(2))

    old.upgraded(capsys)

    lengths = [len(chain(old.case, commit)) for commit in commits(old.case, "case-upgraded")]
    assert lengths == [0, 0, 2, 3, 4, 0, 2]


def test_a_review_event_that_would_get_another_person_is_refused(old: Old, capsys) -> None:
    """A commit that removed the first event and kept the later ones refuses the upgrade.

    :test-id: SEG-TS-636
    :verifies: SEG-SREQ-489
    """
    change_events(old, lambda events: events[1:])
    commit = support.commit(old.case, "remove one review event")

    reason = old.refused(capsys)

    assert commit in reason
    assert "another person and date" in reason


def test_an_affirmation_that_would_get_lost_is_refused(old: Old, capsys) -> None:
    """An edge whose affirmed hash no review event gives refuses the upgrade by name.

    :test-id: SEG-TS-637
    :verifies: SEG-SREQ-490
    """
    path = old.case / "edges/verifies.jsonld"
    content = json.loads(path.read_text(encoding="utf-8"))
    edge = next(one for one in content["@graph"] if one["id"].endswith("TC_ON_WHEN_COLD/WH-REQ-3"))
    edge["seg:edgeHash"] = "0" * 64
    path.write_text(json.dumps(content), encoding="utf-8")
    support.commit(old.case, "change an affirmed hash by hand")

    reason = old.refused(capsys)

    assert "verifies/TC_ON_WHEN_COLD/WH-REQ-3" in reason


def test_a_case_that_cannot_be_upgraded_is_refused(old: Old, tmp_path: Path, capsys) -> None:
    """A merge, a cut history, an open change, a used branch name and a used file are refused.

    :test-id: SEG-TS-638
    :verifies: SEG-SREQ-491
    """
    (old.case / "note.txt").write_text("not committed\n", encoding="utf-8")
    assert "no commit holds" in old.refused(capsys)
    (old.case / "note.txt").unlink()

    git(old.case, "branch", "case-upgraded")
    assert "already has a branch case-upgraded" in old.refused(capsys)
    git(old.case, "branch", "-D", "case-upgraded")

    old.output.write_text("something else\n", encoding="utf-8")
    assert "cannot be written" in old.refused(capsys)
    assert old.output.read_text(encoding="utf-8") == "something else\n"
    old.output.unlink()

    shallow = tmp_path / "shallow"
    git(tmp_path, "clone", "-q", "--depth", "2", old.case.as_uri(), str(shallow))
    assert "cut short" in Old(shallow, old.output).refused(capsys)

    git(old.case, "switch", "-q", "-c", "side", "HEAD~1")
    support.commit(old.case, "on the side")
    git(old.case, "switch", "-q", "case")
    git(old.case, "merge", "-q", "--no-edit", "side", env=_committer())
    assert "is a merge" in old.refused(capsys)


def _committer() -> dict[str, str]:
    return {"GIT_AUTHOR_NAME": ALICE.name, "GIT_AUTHOR_EMAIL": ALICE.email}


def test_a_case_of_the_present_format_needs_no_upgrade(old: Old, capsys) -> None:
    """A second upgrade says that there is nothing to do and writes no file.

    :test-id: SEG-TS-639
    :verifies: SEG-SREQ-492
    """
    old.upgraded(capsys)
    old.output.unlink()

    status, out, _ = old.upgrade(capsys)

    assert status == 0
    assert "nothing to upgrade" in out
    assert not old.output.exists()


def test_the_report_counts_the_affirmations_of_each_person(old: Old, capsys) -> None:
    """The report gives the totals, one count for each author, and the commands to go on.

    :test-id: SEG-TS-640
    :verifies: SEG-SREQ-493
    """
    status, out, _ = old.upgrade(capsys, "--branch", "new", "--namespace", NAMESPACE)

    assert status == 0
    assert out.splitlines() == [
        "upgraded: 5 commits, 9 affirmations in 4 acts",
        "  recorded in the case history as Requirements Engineer: 3",
        "  recorded in the case history as Software Maintainer: 3",
        "  recorded in the case history as Test Engineer: 3",
        f"written: {old.output}",
        "the case is not changed. To make the upgraded history a branch, and to configure it:",
        f"  git -C {old.case} fast-import < {old.output}",
        f"  git -C {old.case} switch new",
        f"  affirmatrix case init --case {old.case} --namespace {NAMESPACE}",
    ]


def test_the_upgrade_does_not_touch_the_case(old: Old, capsys) -> None:
    """No file of the case and none of its repository differs after an upgrade.

    :test-id: SEG-TS-641
    :verifies: SEG-SREQ-494
    """
    before = snapshot(old.case)

    assert old.upgrade(capsys)[0] == 0

    assert snapshot(old.case) == before


@pytest.mark.parametrize("removed", [None, EVENTS], ids=["with events", "without events"])
def test_every_command_on_a_case_of_the_earlier_format_names_the_upgrade(
    old: Old, capsys, removed: str | None
) -> None:
    """A new schema, a new configuration and a report are refused, and name the upgrade.

    The schema of a review event alone shows the format, for a case without any event.

    :test-id: SEG-TS-642
    :verifies: SEG-SREQ-464
    """
    if removed is not None:
        (old.case / removed).unlink()
    before = snapshot(old.case)

    for command in (
        ("case", "refresh"),
        ("case", "init", "--namespace", NAMESPACE),
        ("case", "sync"),
        ("graph", "check"),
        ("edge", "show"),
    ):
        capsys.readouterr()
        assert main([*command, "--case", str(old.case)]) == 2
        captured = capsys.readouterr()
        assert "affirmatrix case upgrade" in captured.out + captured.err, command
    assert snapshot(old.case) == before
