"""Verification suite for the digest of a package, which seals all of its files.

Each function below realizes one test specification (``SEG-TS-nnn``) and
demonstrates the requirements named in its ``:verifies:`` markers. The tests make a
package with the command line, change a copy of it as somebody with an editor could do
it, and read what :cmd:`proof verify` reports. They calculate each digest on their own.

These names are fixed here, because a test needs them:

- The field ``versions`` of the manifest: ``{"affirmatrix": ..., "clingo": ...}``.
- The field ``digest`` in the JSON of :cmd:`proof generate` and :cmd:`proof show`, and a
  line that starts with ``digest:`` in their text. :cmd:`proof generate` gets the option
  ``--json`` for this.
- The field ``filesChecked`` in the JSON of :cmd:`proof show`, which is always false.
- The option ``--expect`` of :cmd:`proof verify`, and its check ``expected-digest``.
- The field ``versions`` in the JSON of :cmd:`proof verify`: a list with one entry
  ``{"program": ..., "recorded": ..., "running": ...}`` for each version that differs.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from affirmatrix.cli import main

from . import project_rules_support as support
from .evidence_support import Session
from .project_rules_support import CORE, LENIENT, VERDICT
from .proof_verify_support import (
    DOCUMENTS,
    MANIFEST,
    copy_package,
    edit,
    file_digest,
    golden_copy,
    list_again,
    package_digest,
    read,
)

RECORD, REPORT = "execution_coverage_record", "coverage_report"
MANIFEST_FILE = f"{MANIFEST}.jsonld"
NEWER_FIELDS = ("files", "rules", "designEdgeStates", "versions")
#: What the output says without an expected digest.
UNPROVEN = "nothing shows whether the package is the one that was sent"


def _ask(capsys, *argv: str) -> support.Answer:
    """The answer of one command, also if the parser of the arguments ends it."""
    capsys.readouterr()
    try:
        status = main(list(argv))
    except SystemExit as ended:
        status = ended.code
    printed = capsys.readouterr()
    return support.Answer(status, printed.out, printed.err)


def _verify(capsys, package: Path, *extra: str) -> support.Answer:
    """Verify a package as an assessor does who has only the package."""
    return _ask(capsys, "proof", "verify", "--json", str(package), *extra)


def _statuses(answer: support.Answer) -> dict[str, str]:
    assert answer.out.startswith("{"), answer.text
    assert "checks" in answer.document, answer.text
    return {name: check["status"] for name, check in support.checks(answer).items()}


def _detail(answer: support.Answer, check: str) -> str:
    return support.checks(answer)[check]["detail"]


def _assert_unreadable(answer: support.Answer, *names: str) -> None:
    """The command did not read the package, and its message holds each name."""
    assert answer.status == 2, answer.text
    assert "checks" not in answer.document
    for name in names:
        assert name in answer.document["error"], answer.text


def _package(tmp_path: Path, capsys, **world) -> tuple[Session, Path]:
    """A case with rules that accept a failure, and a copy of its package at another place."""
    opened = support.judged_case(tmp_path, capsys, **world)
    support.bring_rules(opened.case, LENIENT)
    return opened, copy_package(support.generate(capsys, opened), tmp_path, "sent")


def _listed(package: Path) -> dict[str, str]:
    files = read(package, MANIFEST).get("files")
    assert files is not None, "the manifest lists no files"
    assert [one["file"] for one in files] == sorted({one["file"] for one in files})
    return {one["file"]: one["digest"] for one in files}


# ── What the generator writes ────────────────────────────────────────────────


def test_the_manifest_lists_every_other_file_with_its_digest(tmp_path: Path, capsys) -> None:
    """The manifest lists the name and the SHA-256 of every other file of its package.

    A case is judged with the starter rules, and then with rules of its own. The
    manifest of each package lists the three other documents and the two files of rules, in
    the order of their names and each one time. The digests are the ones that the test
    calculates from the bytes of the files. The manifest does not list itself.

    :verifies: SEG-SREQ-534
    :test-id: SEG-TS-733
    """
    opened = support.judged_case(tmp_path, capsys)
    names = {f"{name}.jsonld" for name in DOCUMENTS if name != MANIFEST} | {CORE, VERDICT}
    for own in (False, True):
        if own:
            support.bring_rules(opened.case, LENIENT)
        package = support.generate(capsys, opened)
        assert _listed(package) == {name: file_digest(package / name) for name in names}
        assert {path.name for path in package.iterdir()} == names | {MANIFEST_FILE}


class _BrokenOffError(BaseException):
    """The computer stops while a package is written."""


def _break_off(monkeypatch: pytest.MonkeyPatch, after: int | None, finished: list[str]) -> None:
    """Stop when a file of a package is put in its place and ``after`` files are there.

    ``finished`` gets the name of each file that was put in its place.
    """
    replace = os.replace

    def watched(source, target, **options) -> None:
        if "proofs" in Path(target).parts:
            if len(finished) == after:
                raise _BrokenOffError
            finished.append(Path(target).name)
        replace(source, target, **options)

    monkeypatch.setattr(os, "replace", watched)


def test_a_package_that_broke_off_is_no_package(tmp_path: Path, capsys) -> None:
    """A package whose generation broke off cannot be read, whenever it broke off.

    A package has six files. The test stops :cmd:`proof generate` when it puts a file in its
    place: at the first file, at the second one, and so on up to the last one. The directory
    then never holds a manifest. :cmd:`proof verify` and :cmd:`proof show` end with status 2
    for it. The same command, not stopped, then makes a package that passes, and it puts the
    manifest in its place last.

    :verifies: SEG-SREQ-535
    :test-id: SEG-TS-734
    """
    opened = support.judged_case(tmp_path, capsys)
    complete = support.generate(capsys, opened)
    total = len(list(complete.iterdir()))
    shutil.rmtree(complete)

    for after in range(total):
        with pytest.MonkeyPatch.context() as patched:
            _break_off(patched, after, finished := [])
            with pytest.raises(_BrokenOffError):
                support.judge(capsys, opened, "generate")
        assert len(finished) == after
        assert not (complete / MANIFEST_FILE).exists(), finished
        if complete.exists():
            assert _verify(capsys, complete).status == 2
            assert _ask(capsys, "proof", "show", str(complete)).status == 2

    with pytest.MonkeyPatch.context() as patched:
        _break_off(patched, None, finished := [])
        assert support.generate(capsys, opened) == complete
    assert finished[-1] == MANIFEST_FILE
    assert len(set(finished)) == total
    assert _verify(capsys, complete).status == 0


def test_a_package_records_the_versions_of_the_programs(tmp_path: Path, capsys) -> None:
    """A package records the version of affirmatrix and the version of clingo.

    clingo is the program that evaluates the rules. The manifest of a new package holds two
    versions. The first one is the version that ``affirmatrix --version`` prints. The second
    one is the version that clingo itself gives.

    :verifies: SEG-SREQ-536
    :test-id: SEG-TS-735
    """
    import clingo

    _, package = _package(tmp_path, capsys)
    printed = support.ask(capsys, "--version").out.split()

    versions = read(package, MANIFEST).get("versions")
    assert versions == {"affirmatrix": printed[-1], "clingo": clingo.__version__}


# ── Changes in a package ─────────────────────────────────────────────────────


def _pass_a_failure(package: Path) -> str:
    """The failed outcome passed, and the report has no note about it any more."""

    def improve(body: dict) -> None:
        (failed,) = [one for one in body["outcomes"] if one["result"] == "failed"]
        failed["result"] = "passed"

    def forget(body: dict) -> None:
        left = [one for one in body["diagnostics"] if one["condition"] != support.ACCEPTED_FAILURE]
        assert len(left) == len(body["diagnostics"]) - 1
        body["diagnostics"] = left

    _keep_the_list(package, lambda: (edit(package, RECORD, improve), edit(package, REPORT, forget)))
    return f"{RECORD}.jsonld"


def _keep_the_list(package: Path, change: Callable[[], object]) -> None:
    """Make a change with the helpers, and put the manifest back as it was."""
    path = package / MANIFEST_FILE
    before = path.read_bytes()
    change()
    path.write_bytes(before)


def _change_a_word(package: Path) -> str:
    path = package / VERDICT
    text = path.read_text(encoding="utf-8")
    assert text.count('reviewed("Refines").') == 1
    path.write_text(text.replace('reviewed("Refines").', 'reviewed("Excuses").'), encoding="utf-8")
    return VERDICT


def _append(file: str, content: bytes) -> Callable[[Path], str]:
    def change(package: Path) -> str:
        path = package / file
        path.write_bytes(path.read_bytes() + content)
        return file

    return change


def _add(file: str, content: str = "one more file\n") -> Callable[[Path], str]:
    def change(package: Path) -> str:
        assert not (package / file).exists()
        (package / file).write_text(content, encoding="utf-8")
        return file

    return change


def _copy(source: str, file: str) -> Callable[[Path], str]:
    def change(package: Path) -> str:
        assert not (package / file).exists()
        shutil.copyfile(package / source, package / file)
        return file

    return change


CHANGES = [
    pytest.param(_pass_a_failure, id="failure-becomes-a-pass"),
    pytest.param(_change_a_word, id="word-in-a-rule"),
    pytest.param(_append(f"{REPORT}.jsonld", b"\n"), id="blank-line-in-the-report"),
    pytest.param(_append("design_consistency_proof.jsonld", b" "), id="blank-in-the-design"),
    pytest.param(_append(CORE, b"\n"), id="blank-line-in-core"),
    pytest.param(_add("notes.txt"), id="additional-file"),
    pytest.param(_add("empty.txt", ""), id="empty-file"),
    pytest.param(_add(".hidden"), id="hidden-file"),
    pytest.param(_copy(MANIFEST_FILE, "evidence_manifest.json"), id="second-manifest"),
    pytest.param(_copy(MANIFEST_FILE, "Evidence_Manifest.jsonld"), id="manifest-in-capitals"),
    pytest.param(_copy(VERDICT, "Verdict.lp"), id="rules-in-capitals"),
]


@pytest.mark.parametrize("change", CHANGES)
def test_a_changed_file_is_found_with_the_list_in_the_manifest(
    tmp_path: Path, capsys, change: Callable[[Path], str]
) -> None:
    """The verifier names each file that is not as the manifest lists it.

    A copy of a package has one change, and each document stays valid. A failed result
    becomes a pass, and the report agrees with it. Or one word in a rule changes, one blank
    is added to a file, or the directory gets one more file: a note, a hidden file, a second
    manifest, or a file whose name differs only in capital letters. :cmd:`proof verify` fails
    the check sibling-digests and names the file. The command ends with status 1. With the
    digest of the first package, the check expected-digest fails too, although the manifest
    itself is unchanged.

    :verifies: SEG-SREQ-537
    :verifies: SEG-SREQ-541
    :test-id: SEG-TS-736
    """
    _, package = _package(tmp_path, capsys, failing=True)
    _listed(package)
    digest = package_digest(package)
    good = _verify(capsys, package)
    assert (good.status, _statuses(good)["sibling-digests"]) == (0, "passed"), good.text

    name = change(package)
    assert package_digest(package) == digest

    answer = _verify(capsys, package)
    assert _statuses(answer)["sibling-digests"] == "failed", answer.text
    assert name in _detail(answer, "sibling-digests")
    assert answer.status == 1

    answer = _verify(capsys, package, "--expect", digest)
    found = _statuses(answer)
    assert (found["sibling-digests"], found["expected-digest"]) == ("failed", "failed")
    assert answer.status == 1


@pytest.mark.parametrize(
    "change", [*CHANGES, pytest.param(_append(MANIFEST_FILE, b"\n"), id="blank-line-in-manifest")]
)
def test_a_change_with_a_new_list_is_found_only_with_the_expected_digest(
    tmp_path: Path, capsys, change: Callable[[Path], str]
) -> None:
    """A package with a new list of files passes all checks except the expected digest.

    A copy of a package gets the same changes as before, or one more line end in the
    manifest. Then somebody calculates the list in the manifest again. Without an expected
    digest, :cmd:`proof verify` finds nothing and ends with status 0. With the digest of the
    first package, the check expected-digest fails, and the command ends with status 1. All
    other checks give the same as before.

    :verifies: SEG-SREQ-541
    :verifies: SEG-SREQ-537
    :test-id: SEG-TS-737
    """
    _, package = _package(tmp_path, capsys, failing=True)
    _listed(package)
    digest = package_digest(package)

    if change(package) != MANIFEST_FILE:
        list_again(package)
    assert package_digest(package) != digest

    alone = _verify(capsys, package)
    assert (alone.status, _statuses(alone)["sibling-digests"]) == (0, "passed"), alone.text

    answer = _verify(capsys, package, "--expect", digest)
    assert _statuses(answer) == {**_statuses(alone), "expected-digest": "failed"}
    assert answer.status == 1


def test_one_byte_in_any_file_is_found_with_the_expected_digest(tmp_path: Path, capsys) -> None:
    """With its digest, a package passes, and a package with one other byte never passes.

    :cmd:`proof verify` gets a package and its digest. The check expected-digest is passed,
    and the command ends with status 0. Then the test adds one blank to one file of a copy,
    for each file of the package in turn. The check fails for each copy. It also fails if the
    list in the manifest is calculated again.

    :verifies: SEG-SYS-017
    :verifies: SEG-SREQ-541
    :test-id: SEG-TS-738
    """
    _, package = _package(tmp_path, capsys)
    digest = package_digest(package)
    answer = _verify(capsys, package, "--expect", digest)
    assert answer.status == 0, answer.text
    assert _statuses(answer)["expected-digest"] == "passed"

    files = sorted(path.name for path in package.iterdir())
    assert len(files) == 6
    for file in files:
        copy = copy_package(package, tmp_path, f"changed-{file}")
        _append(file, b" ")(copy)
        for again in (False, True):
            if again and file != MANIFEST_FILE:
                list_again(copy)
            answer = _verify(capsys, copy, "--expect", digest)
            assert _statuses(answer)["expected-digest"] == "failed", file
            assert answer.status == 1


def _entry(files: list[dict], name: str) -> dict:
    (entry,) = [one for one in files if one["file"] == name]
    return entry


ODD_LISTS: dict[str, tuple[Callable[[list[dict]], object], str]] = {
    "file-not-listed": (lambda files: files.remove(_entry(files, CORE)), CORE),
    "empty-list": (lambda files: files.clear(), CORE),
    "other-digest": (
        lambda files: _entry(files, CORE).update(digest=_entry(files, VERDICT)["digest"]),
        CORE,
    ),
    "digest-twice": (
        lambda files: files.append({**_entry(files, CORE), "digest": "sha256:" + "0" * 64}),
        CORE,
    ),
    "path-outside": (
        lambda files: files.append({**_entry(files, CORE), "file": "../outside.lp"}),
        "../outside.lp",
    ),
    "other-spelling": (lambda files: _entry(files, CORE).update(file=f"./{CORE}"), CORE),
    "absent-file": (
        lambda files: files.append({**_entry(files, CORE), "file": "absent.txt"}),
        "absent.txt",
    ),
}


@pytest.mark.parametrize(("change", "name"), ODD_LISTS.values(), ids=ODD_LISTS)
def test_a_list_that_is_not_the_list_of_the_files_does_not_pass(
    tmp_path: Path, capsys, change: Callable[[list[dict]], object], name: str
) -> None:
    """A package does not pass if its list is not exactly the list of its files.

    The files of a package are unchanged, but its list is not correct. The list leaves out
    a file or all files, gives another digest, names a file two times with two digests,
    names a file outside the package or an absent file, or writes a name as a path.
    :cmd:`proof verify` does not end with status 0, and its output names the file. It does
    the same with the digest of this changed manifest.

    :verifies: SEG-SREQ-537
    :test-id: SEG-TS-739
    """
    _, package = _package(tmp_path, capsys)
    _listed(package)
    shutil.copyfile(package / CORE, package.parent / "outside.lp")
    edit(package, MANIFEST, lambda body: change(body["files"]))

    for extra in ((), ("--expect", package_digest(package))):
        answer = _verify(capsys, package, *extra)
        assert answer.status in (1, 2)
        if answer.status == 1:
            found = _statuses(answer)
            assert found["sibling-digests"] == "failed", answer.text
            assert found["expected-digest"] in ("failed", "not made")
            assert name in _detail(answer, "sibling-digests")
        else:
            _assert_unreadable(answer, name)


@pytest.mark.parametrize("file", [CORE, VERDICT, f"{RECORD}.jsonld", MANIFEST_FILE, "notes.txt"])
def test_a_deleted_file_is_named(tmp_path: Path, capsys, file: str) -> None:
    """A package without one of its files cannot be read, and the message names the file.

    One file of a package is deleted: a file of rules, a document, the manifest, or a note
    that the manifest lists. :cmd:`proof verify` ends with status 2, and its message holds
    the name of this file.

    :verifies: SEG-SREQ-537
    :test-id: SEG-TS-740
    """
    _, package = _package(tmp_path, capsys)
    (package / "notes.txt").write_text("a note\n", encoding="utf-8")
    list_again(package)
    assert "notes.txt" in _listed(package)
    assert _verify(capsys, package).status == 0

    (package / file).unlink()

    _assert_unreadable(_verify(capsys, package), file)


@pytest.mark.parametrize("again", [False, True], ids=["old-list", "new-list"])
def test_a_wrong_digest_stops_no_other_check(tmp_path: Path, capsys, again: bool) -> None:
    """The verifier makes all other checks if a digest is wrong, so a person sees the change.

    An unchanged package passes with its digest, its run bundle and the case. In a copy, the
    failed outcome passed, and the list in the manifest is the old one or a new one. The
    check expected-digest fails. The verifier makes exactly the same checks as for the
    unchanged package. The check of the rebuilt evidence fails, because the run bundle still
    holds the failure, and all remaining checks pass.

    :verifies: SEG-SREQ-543
    :test-id: SEG-TS-741
    """
    opened, package = _package(tmp_path, capsys, failing=True)
    digest = package_digest(package)

    def verified() -> support.Answer:
        bundles = support.bundle_args(opened, *opened.bundles)
        extra = ("--affirmations", "--expect", digest)
        return _verify(capsys, package, *opened.args(), *bundles, *extra)

    unchanged = verified()
    assert unchanged.status == 0, unchanged.text
    before = _statuses(unchanged)

    _pass_a_failure(package)
    if again:
        list_again(package)
    answer = verified()

    expected = {**before, "expected-digest": "failed", "rebuilt-evidence": "failed"}
    if not again:
        expected["sibling-digests"] = "failed"
    assert _statuses(answer) == expected
    assert answer.status == 1


# ── Packages of an earlier version, and packages that claim to be one ────────


def test_a_package_without_a_list_says_that_its_files_are_not_checked(
    tmp_path: Path, capsys
) -> None:
    """The check of the files is not made for a package whose manifest lists no files.

    An earlier version of affirmatrix made a package, and its manifest lists no files.
    :cmd:`proof verify` reports the check sibling-digests as not made, and ends with status 0.

    :verifies: SEG-SREQ-538
    :test-id: SEG-TS-742
    """
    answer = _verify(capsys, golden_copy(tmp_path))

    assert _statuses(answer)["sibling-digests"] == "not made"
    assert answer.status == 0


def test_the_digest_of_an_earlier_package_covers_only_its_manifest(tmp_path: Path, capsys) -> None:
    """The verifier cannot judge an earlier package with the digest of its manifest.

    :cmd:`proof verify` gets a package of an earlier version, and the digest of its manifest.
    The check expected-digest is not judged, the detail says that the digest covers only the
    manifest, and the command ends with status 2. The answer is the same if another document
    of the package changed. With another digest, the check fails, and the status is 1.

    :verifies: SEG-SREQ-542
    :test-id: SEG-TS-743
    """
    package = golden_copy(tmp_path)
    digest = package_digest(package)

    for changed in (False, True):
        if changed:
            _append(f"{REPORT}.jsonld", b"\n")(package)
        answer = _verify(capsys, package, "--expect", digest)
        assert _statuses(answer)["expected-digest"] == "not judged"
        assert "only the manifest" in _detail(answer, "expected-digest")
        assert answer.status == 2

    answer = _verify(capsys, package, "--expect", "sha256:" + "0" * 64)
    assert _statuses(answer)["expected-digest"] == "failed"
    assert answer.status == 1


def test_a_package_that_was_changed_to_look_old_does_not_pass(tmp_path: Path, capsys) -> None:
    """A package that lost all newer fields does not pass with an expected digest.

    Somebody takes the files of rules and all four newer fields out of a package, so that it
    looks like one of an earlier version, and changes a result. Without an expected digest,
    :cmd:`proof verify` ends with status 0, and says that the files are not checked. With the
    digest of the first package, the check expected-digest fails, and the status is 1. With
    the digest of the changed manifest, this check is not judged, and the status is 2.

    :verifies: SEG-SREQ-541
    :verifies: SEG-SREQ-542
    :test-id: SEG-TS-744
    """
    _, package = _package(tmp_path, capsys, failing=True)
    digest = package_digest(package)
    _pass_a_failure(package)
    for file in (CORE, VERDICT):
        (package / file).unlink()
    edit(package, MANIFEST, lambda body: [body.pop(field, None) for field in NEWER_FIELDS])
    # The starter rules never give a note on the scope.
    edit(package, REPORT, lambda body: body.update(diagnostics=[]))
    skipped = [one["id"] for one in read(package, RECORD)["outcomes"] if one["result"] == "skipped"]
    edit(package, REPORT, lambda body: body.update(skippedOutcomes=skipped))

    alone = _verify(capsys, package)
    assert _statuses(alone)["sibling-digests"] == "not made"
    assert alone.status == 0, alone.text

    for expected, state, status in (
        (digest, "failed", 1),
        (package_digest(package), "not judged", 2),
    ):
        answer = _verify(capsys, package, "--expect", expected)
        assert _statuses(answer)["expected-digest"] == state, answer.text
        assert answer.status == status


@pytest.mark.parametrize(
    "missing",
    [
        *((field,) for field in NEWER_FIELDS),
        ("files", "versions"),
        *(tuple(field for field in NEWER_FIELDS if field != left) for left in NEWER_FIELDS),
    ],
    ids=" ".join,
)
def test_a_manifest_with_only_some_of_the_newer_fields_is_refused(
    tmp_path: Path, capsys, missing: tuple[str, ...]
) -> None:
    """A package whose manifest holds only some of the four newer fields cannot be read.

    The newer fields are the list of files, the files of rules, the states of the design
    edges and the versions. The test takes one of them out of the manifest, or all but one.
    It also takes out the list of files and the versions, as a manifest was before packages
    had a list. :cmd:`proof verify` ends with status 2, and the message names each missing
    field. An expected digest changes nothing.

    :verifies: SEG-SREQ-539
    :test-id: SEG-TS-745
    """
    _, package = _package(tmp_path, capsys)
    assert set(NEWER_FIELDS) <= set(read(package, MANIFEST))
    edit(package, MANIFEST, lambda body: [body.pop(field) for field in missing])

    _assert_unreadable(_verify(capsys, package), *missing)
    digest = package_digest(package)
    _assert_unreadable(_verify(capsys, package, "--expect", digest), *missing)


# ── Packages that cannot be read ─────────────────────────────────────────────


def _link(file: str, target: str) -> Callable[[Path], str]:
    """A symbolic link; a file that has its name moves to the target first."""

    def change(package: Path) -> str:
        if (package / file).exists():
            (package / file).rename(package / target)
        (package / file).symlink_to(target)
        return file

    return change


def _folder(package: Path) -> str:
    (package / "folder").mkdir()
    return "folder"


@contextmanager
def _within(seconds: int) -> Iterator[None]:
    """Fail if the body takes longer. A program that reads a named pipe waits without end."""

    def stop(*_) -> None:
        raise AssertionError(f"no answer after {seconds} seconds")

    before = signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, before)


def _pipe(package: Path) -> str:
    os.mkfifo(package / "pipe")
    return "pipe"


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(_link("notes.txt", CORE), id="additional-link"),
        pytest.param(_link("notes.txt", "nothing.txt"), id="link-to-nothing"),
        pytest.param(_link(f"{REPORT}.jsonld", "../report.jsonld"), id="document-is-a-link"),
        pytest.param(_link(MANIFEST_FILE, "../manifest.jsonld"), id="manifest-is-a-link"),
        pytest.param(_folder, id="folder"),
        pytest.param(_pipe, id="named-pipe"),
    ],
)
def test_a_package_with_anything_but_regular_files_is_refused(
    tmp_path: Path, capsys, change: Callable[[Path], str]
) -> None:
    """A package that holds a link, a folder or a named pipe cannot be read.

    The directory of a package gets a symbolic link to one of its files or to nothing, an
    empty folder or a named pipe. Or a document or the manifest moves out of the package, and
    a symbolic link takes its place. :cmd:`proof verify` ends with status 2, and the message
    holds the name. An expected digest changes nothing.

    :verifies: SEG-SREQ-540
    :test-id: SEG-TS-746
    """
    _, package = _package(tmp_path, capsys)
    digest = package_digest(package)
    assert _verify(capsys, package).status == 0

    name = change(package)

    with _within(seconds=20):
        _assert_unreadable(_verify(capsys, package), name)
        answer = _ask(capsys, "proof", "verify", str(package), "--expect", digest)
    assert answer.status == 2
    assert name in answer.text


@pytest.mark.parametrize(
    ("document", "field", "spelled"),
    [
        (RECORD, "result", "result"),
        (RECORD, "result", r"r\u0065sult"),
        (RECORD, "outcomes", "outcomes"),
        (REPORT, "blocked", "blocked"),
        ("design_consistency_proof", "root", "root"),
        ("design_consistency_proof", "hash", "hash"),
        (MANIFEST, "revision", "revision"),
        (MANIFEST, "file", "file"),
    ],
)
@pytest.mark.parametrize("value", ["same", "other"])
def test_a_document_that_gives_a_field_two_times_is_refused(
    tmp_path: Path, capsys, document: str, field: str, spelled: str, value: str
) -> None:
    """A package cannot be read if one object of a document gives a field two times.

    In one document of a package, an object gets a field a second time, before the first one.
    The object is the document itself or an object in a list. The second field has the same
    value or another one, and in one case an escape sequence in its name. The list in the
    manifest agrees with the changed file. :cmd:`proof verify` ends with status 2. The message
    holds the name of the document and the field.

    :verifies: SEG-SREQ-550
    :test-id: SEG-TS-747
    """
    _, package = _package(tmp_path, capsys)
    path = package / f"{document}.jsonld"
    text = path.read_text(encoding="utf-8")
    at = text.index(f'"{field}": ')
    given, _ = json.JSONDecoder().raw_decode(text[at + len(f'"{field}": ') :])
    second = json.dumps(given if value == "same" else "another value")
    path.write_text(f'{text[:at]}"{spelled}": {second}, {text[at:]}', encoding="utf-8")
    if document != MANIFEST:
        list_again(package)

    _assert_unreadable(_verify(capsys, package), document, field)


# ── The command line ─────────────────────────────────────────────────────────


def test_proof_generate_reports_the_digest_of_the_package(tmp_path: Path, capsys) -> None:
    """Proof generate reports the digest of the package in its text and in its JSON form.

    :cmd:`proof generate` makes a package. One line of the text starts with ``digest:`` and
    holds the SHA-256 of the manifest on disk. The JSON form holds the same digest. A package
    of the same case at the same time gets the same digest again.

    :verifies: SEG-SREQ-545
    :test-id: SEG-TS-748
    """
    opened = support.judged_case(tmp_path, capsys)

    answer = support.judge(capsys, opened, "generate")
    assert answer.status == 0
    (package,) = support.packages(opened.case)
    digest = package_digest(package)
    lines = [line for line in answer.out.splitlines() if line.startswith("digest:")]
    assert lines == [f"digest: {digest}"]

    argv = ("proof", "generate", "--json", *opened.evidence_args(), *support.scope_args())
    moment = ("--timestamp", support.TIMESTAMP, "--evaluation-date", support.EVALUATION_DATE)
    document = _ask(capsys, *argv, "--revision", support.REVISION, *moment).document
    assert document.get("digest") == digest == package_digest(package)


def test_proof_show_reports_the_digest_and_that_it_checked_no_file(tmp_path: Path, capsys) -> None:
    """Proof show reports the digest of a package, and that it did not check the files.

    :cmd:`proof show` reads a new package, a copy in which a file of rules changed, and a
    package of an earlier version. For each one, the text and the JSON form hold the SHA-256
    of its manifest. The text says that the files are not checked against it, and the JSON
    form has the same statement as a field. The command ends with status 0.

    :verifies: SEG-SREQ-546
    :test-id: SEG-TS-749
    """
    _, package = _package(tmp_path, capsys)
    changed = copy_package(package, tmp_path, "changed")
    _append(CORE, b"\n")(changed)

    for one in (package, changed, golden_copy(tmp_path)):
        digest = package_digest(one)
        text = support.ask(capsys, "proof", "show", str(one))
        assert text.status == 0, text.text
        (line,) = [line for line in text.out.splitlines() if line.startswith("digest:")] or [""]
        assert digest in line
        assert "not checked" in text.out
        document = support.ask(capsys, "proof", "show", "--json", str(one)).document
        assert (document["digest"], document["filesChecked"]) == (digest, False)


def test_proof_show_reports_the_recorded_versions(tmp_path: Path, capsys) -> None:
    """Proof show reports the versions that a package records, and not the running ones.

    :cmd:`proof show` reads a new package, and a copy whose manifest records other versions of
    affirmatrix and clingo. The JSON form holds both versions as the manifest records them.
    The text has one line that starts with ``versions:`` and holds each program with its
    version. For a package of an earlier version, the JSON form has ``null``, and the line
    says ``not recorded``.

    :verifies: SEG-SREQ-559
    :test-id: SEG-TS-777
    """
    _, package = _package(tmp_path, capsys)
    other = copy_package(package, tmp_path, "other")
    edit(other, MANIFEST, lambda body: body.update(versions={"affirmatrix": "7.1", "clingo": "8"}))

    def shown(one: Path) -> tuple[dict | None, str]:
        document = _ask(capsys, "proof", "show", "--json", str(one)).document
        text = _ask(capsys, "proof", "show", str(one)).out
        (line,) = [line for line in text.splitlines() if line.startswith("versions:")]
        return document["versions"], line

    for one in (package, other):
        recorded = read(one, MANIFEST)["versions"]
        versions, line = shown(one)
        assert versions == recorded
        assert set(versions) == {"affirmatrix", "clingo"}
        for program, version in recorded.items():
            assert f"{program} {version}" in line

    versions, line = shown(golden_copy(tmp_path))
    assert versions is None
    assert "not recorded" in line


def test_proof_verify_compares_with_exactly_the_digest_that_is_given(
    tmp_path: Path, capsys
) -> None:
    """Proof verify compares the package with exactly the digest of the invocation.

    A case holds two packages. With the digest of the first one, the first package passes the
    check expected-digest, and the second one fails it. With the digest of the second one, it
    is the other way round. This holds for a package named by its identifier in the case and
    for one named by its path. The detail of a failed check holds both digests.

    :verifies: SEG-SREQ-547
    :test-id: SEG-TS-750
    """
    opened = support.judged_case(tmp_path, capsys)
    first = support.generate(capsys, opened)
    support.bring_rules(opened.case, LENIENT)
    second = support.generate(capsys, opened)
    assert package_digest(first) != package_digest(second)

    for package in (first, second):
        for expected in (first, second):
            digest = package_digest(expected)
            for name in (package.name, str(package)):
                asked = ("proof", "verify", "--json", *opened.args(), name, "--expect", digest)
                answer = _ask(capsys, *asked)
                same = package is expected
                state = _statuses(answer)["expected-digest"]
                assert state == ("passed" if same else "failed"), answer.text
                assert answer.status == (0 if same else 1)
                if not same:
                    detail = _detail(answer, "expected-digest")
                    assert digest in detail and package_digest(package) in detail


GOOD_DIGITS = "0123456789abcdef" * 4


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("sha256:", id="no-digits"),
        pytest.param(GOOD_DIGITS, id="no-prefix"),
        pytest.param(f"sha256:{GOOD_DIGITS[:12]}", id="shortened"),
        pytest.param(f"sha256:{GOOD_DIGITS[:-1]}", id="one-digit-less"),
        pytest.param(f"sha256:{GOOD_DIGITS}0", id="one-digit-more"),
        pytest.param(f"sha256:{GOOD_DIGITS.upper()}", id="capital-letters"),
        pytest.param(f"SHA256:{GOOD_DIGITS}", id="prefix-in-capital-letters"),
        pytest.param(f"sha512:{GOOD_DIGITS}", id="other-prefix"),
        pytest.param(f"sha256:{GOOD_DIGITS[:-1]}g", id="no-hexadecimal-digit"),
        pytest.param(f"sha256:{GOOD_DIGITS[:-1]}\u0661", id="digit-of-another-script"),
        pytest.param(f"sha256:{GOOD_DIGITS}\n", id="line-end"),
        pytest.param(f" sha256:{GOOD_DIGITS}", id="blank-before"),
    ],
)
def test_an_expected_digest_that_is_no_digest_is_refused(tmp_path: Path, capsys, text: str) -> None:
    """Proof verify refuses an expected digest in any other form before it reads the package.

    The expected digest is empty, has no prefix or another one, too few or too many digits,
    capital letters, a sign that is no hexadecimal digit, or a blank or a line end beside it.
    :cmd:`proof verify` ends with status 2. The message holds the form of a digest. The
    package is a directory with an unreadable manifest, and the message does not name it:
    the command did not read it.

    :verifies: SEG-SREQ-548
    :test-id: SEG-TS-751
    """
    package = tmp_path / "unreadable-package"
    package.mkdir()
    (package / MANIFEST_FILE).write_text("no JSON", encoding="utf-8")
    good = _verify(capsys, package, "--expect", f"sha256:{GOOD_DIGITS}")
    assert good.status == 2
    assert "unreadable-package" in good.text

    answer = _verify(capsys, package, f"--expect={text}")

    assert answer.status == 2
    assert "sha256:" in answer.text
    assert "64" in answer.text
    assert "unreadable-package" not in answer.text


def test_proof_verify_says_that_no_digest_was_given(tmp_path: Path, capsys) -> None:
    """Proof verify says without an expected digest that nothing shows whose package it is.

    :cmd:`proof verify` gets a package and no expected digest. The check expected-digest is
    not made. The text and the JSON form both say that nothing shows whether the package is
    the one that was sent. The command ends with status 0. With the digest of the package,
    neither form says this. For a package of an earlier version, both forms say it too.

    :verifies: SEG-SREQ-549
    :test-id: SEG-TS-752
    """
    _, package = _package(tmp_path, capsys)

    for one in (package, golden_copy(tmp_path)):
        answer = _verify(capsys, one)
        assert _statuses(answer).get("expected-digest") == "not made"
        assert UNPROVEN in _detail(answer, "expected-digest")
        text = _ask(capsys, "proof", "verify", str(one))
        assert UNPROVEN in text.out
        assert (answer.status, text.status) == (0, 0)

    digest = package_digest(package)
    assert UNPROVEN not in _verify(capsys, package, "--expect", digest).text
    assert UNPROVEN not in _ask(capsys, "proof", "verify", str(package), "--expect", digest).text


def test_another_version_is_stated_and_fails_nothing(tmp_path: Path, capsys) -> None:
    """The verifier states both versions if a program has another version than the recorded one.

    A new package records the running versions, and :cmd:`proof verify` states no difference.
    In a copy, the manifest records another version of affirmatrix, of clingo, or of both.
    The JSON form names each such program with the recorded and the running version. The text
    names both versions in one line. All checks pass as before, also the check of the snapshot
    identifier with the run bundle. A package of an earlier version records no version, and
    the command states no difference.

    :verifies: SEG-SREQ-544
    :test-id: SEG-TS-753
    """
    opened, package = _package(tmp_path, capsys)
    running = read(package, MANIFEST).get("versions")
    assert running is not None, "the manifest records no versions"
    before = support.verify(capsys, opened, package)
    assert before.document["versions"] == []
    assert _statuses(before)["snapshot-id"] == "passed"

    for changed in ({"affirmatrix": "0.0.7"}, {"clingo": "4.9.9"}):
        copy = copy_package(package, tmp_path, "-".join(changed))
        edit(copy, MANIFEST, lambda body, new=changed: body["versions"].update(new))
        answer = support.verify(capsys, opened, copy)
        ((program, recorded),) = changed.items()
        assert answer.document["versions"] == [
            {"program": program, "recorded": recorded, "running": running[program]}
        ]
        assert _statuses(answer) == _statuses(before)
        assert answer.status == 0
        text = _ask(capsys, "proof", "verify", str(copy)).out
        (line,) = [line for line in text.splitlines() if recorded in line]
        assert program in line and running[program] in line

    edit(package, MANIFEST, lambda body: body.update(versions={"affirmatrix": "7", "clingo": "8"}))
    stated = support.verify(capsys, opened, package).document["versions"]
    assert [(one["program"], one["recorded"]) for one in stated] == [
        ("affirmatrix", "7"),
        ("clingo", "8"),
    ]
    assert _verify(capsys, golden_copy(tmp_path)).document["versions"] == []
