"""Developer tests of the digests of a package: how it is written, and how it is read."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import signal
from collections import Counter
from pathlib import Path

import pytest

from affirmatrix import proof, satisfaction
from affirmatrix.case import AffirmationStoreError
from affirmatrix.proof import _package, _versions
from specification import project_rules_support as support
from specification.evidence_support import Session
from specification.proof_verify_support import (
    MANIFEST,
    copy_package,
    edit,
    golden_copy,
    list_again,
    package_digest,
    read,
)

MANIFEST_FILE = f"{MANIFEST}.jsonld"
RECORD_FILE = "execution_coverage_record.jsonld"


@pytest.fixture
def opened(tmp_path: Path, capsys) -> Session:
    return support.judged_case(tmp_path, capsys)


@pytest.fixture(scope="module")
def _made() -> dict[str, tuple[Session, Path]]:
    return {}


@pytest.fixture
def sent(_made, tmp_path_factory, capsys) -> tuple[Session, Path]:
    """A case and its package, made one time for this module. No test changes them."""
    if not _made:
        opened = support.judged_case(tmp_path_factory.mktemp("judged"), capsys)
        _made["case"] = opened, support.generate(capsys, opened)
    return _made["case"]


@pytest.fixture
def package(sent: tuple[Session, Path], tmp_path: Path) -> Path:
    """A copy of the package, which a test can change."""
    return copy_package(sent[1], tmp_path, "sent")


def _refused(package: Path) -> str:
    with pytest.raises(AffirmationStoreError) as error:
        proof.read_package(package)
    return str(error.value)


# ── Reading ─────────────────────────────────────────────────────────────────


def test_each_file_is_opened_one_time_and_its_digest_is_of_the_bytes_that_were_parsed(
    package: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Somebody exchanges each file right after it was opened, and no answer changes."""
    expected = {path.name: hashlib.sha256(path.read_bytes()) for path in package.iterdir()}
    opened_files: Counter[str] = Counter()
    really_open = os.open

    def exchanged(path, flags, *rest, **options) -> int:
        handle = really_open(path, flags, *rest, **options)
        if Path(path).parent == package:
            opened_files[Path(path).name] += 1
            Path(path).unlink()
            Path(path).write_text("{}", encoding="utf-8")
        return handle

    monkeypatch.setattr(os, "open", exchanged)
    stored = proof.read_package(package)

    assert opened_files == dict.fromkeys(expected, 1)
    assert stored.digests == {name: f"sha256:{one.hexdigest()}" for name, one in expected.items()}
    assert stored.record["outcomes"]


def test_a_pipe_that_takes_the_place_of_a_file_is_refused_without_a_wait(
    package: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (package / RECORD_FILE).unlink()
    os.mkfifo(package / RECORD_FILE)
    monkeypatch.setattr(Path, "is_file", lambda _: True)
    signal.alarm(20)
    try:
        assert f"{RECORD_FILE!r}, which is no regular file" in _refused(package)
    finally:
        signal.alarm(0)


def test_a_link_that_takes_the_place_of_a_file_is_refused(
    package: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (package / RECORD_FILE).rename(package.parent / "elsewhere")
    (package / RECORD_FILE).symlink_to("../elsewhere")
    monkeypatch.setattr(Path, "is_symlink", lambda _: False)
    assert "cannot be read" in _refused(package)


@pytest.mark.parametrize(
    "content",
    [b"[" * 200_000, b'{"a": ' * 200_000, b"\xff\xfe", b'\xef\xbb\xbf{"@context": "x"}', b"", b"7"],
    ids=["deep-list", "deep-object", "no-utf-8", "byte-order-mark", "empty", "number"],
)
def test_a_document_that_is_no_document_is_refused_with_its_name(
    package: Path, content: bytes
) -> None:
    (package / RECORD_FILE).write_bytes(content)
    assert RECORD_FILE in _refused(package)


def test_a_field_given_two_times_is_refused_at_every_depth(package: Path) -> None:
    path = package / RECORD_FILE
    text = path.read_text(encoding="utf-8")
    objects = [at for at, sign in enumerate(text) if sign == "{"]
    assert len(objects) > 3
    for at in objects:
        path.write_text(f'{text[: at + 1]}"x": 1, "x": 1, {text[at + 1 :]}', encoding="utf-8")
        assert f"{RECORD_FILE} gives the field 'x' two times" in _refused(package)


@pytest.mark.parametrize(
    ("entry", "problem"),
    [
        ({"file": MANIFEST_FILE}, "which is the manifest itself"),
        ({"file": "core.lp"}, "more than one time"),
        ({"file": "folder\\core.lp"}, "which is a path"),
        ({"file": "/etc/hostname"}, "which is a path"),
        ({"file": ".."}, "does not hold this file"),
        ({"file": "absent\n  root passed"}, r"lists 'absent\n  root passed'"),
    ],
)
def test_a_list_that_nobody_can_use_is_refused(package: Path, entry: dict, problem: str) -> None:
    digest = "sha256:" + "0" * 64
    edit(package, MANIFEST, lambda body: body["files"].append({"digest": digest, **entry}))
    assert problem in _refused(package)


def test_the_name_of_a_file_cannot_write_a_line_of_the_report(package: Path) -> None:
    (package / "x\n  expected-digest   passed").write_text("", encoding="utf-8")
    (package / "y\x1b[2K").write_text("", encoding="utf-8")
    report = proof.verify(package)
    (check,) = [one for one in report.checks if one.name == "sibling-digests"]
    assert check.status is proof.CheckStatus.FAILED
    assert check.detail.isprintable()
    assert r"x\n  expected-digest" in check.detail


def test_every_changed_file_is_named(package: Path) -> None:
    names = [f"{number}.txt" for number in range(12)]
    for name in names:
        (package / name).write_text("", encoding="utf-8")
    detail = proof.verify(package).checks[0].detail
    assert all(name in detail for name in names)


def test_a_change_that_makes_the_rules_unreadable_stops_no_other_check(
    sent: tuple[Session, Path], package: Path, capsys
) -> None:
    (package / "verdict.lp").write_text("satisfied(", encoding="utf-8")
    answer = support.verify(capsys, sent[0], package)
    found = {one["name"]: one["status"] for one in answer.document["checks"]}
    assert answer.status == 1
    assert found["sibling-digests"] == "failed"
    assert found["rebuilt-evidence"] == "not judged"
    assert found["bundle-digests"] == found["design-guard"] == "passed"


@pytest.mark.parametrize(
    "text", ["sha256:" + "a" * 64 + "\n", "sha256:" + "A" * 64, "a" * 64, "sha256:" + "a" * 12, ""]
)
def test_another_form_is_no_digest(text: str) -> None:
    assert not proof.is_digest(text)
    assert proof.is_digest("sha256:" + "a" * 64)


# ── Writing ─────────────────────────────────────────────────────────────────


def test_the_versions_change_the_digest_and_not_the_identifier_or_the_root(
    opened: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    package = support.generate(capsys, opened)
    first = copy_package(package, tmp_path, "first")
    monkeypatch.setattr(
        _package, "running_versions", lambda: {"affirmatrix": "9.9", "clingo": "9.8"}
    )
    assert support.generate(capsys, opened) == package
    assert read(package, MANIFEST)["versions"] == {"affirmatrix": "9.9", "clingo": "9.8"}
    assert package_digest(package) != package_digest(first)
    for path in package.iterdir():
        assert (path.read_bytes() == (first / path.name).read_bytes()) is (
            path.name != MANIFEST_FILE
        )


def test_an_affirmatrix_that_is_not_installed_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    def absent(_: str) -> str:
        raise _versions.metadata.PackageNotFoundError

    monkeypatch.setattr(_versions.metadata, "version", absent)
    assert proof.running_versions() == {
        "affirmatrix": "unknown",
        "clingo": satisfaction.engine_version(),
    }


def test_a_package_is_not_written_beside_a_file_that_it_does_not_list(
    opened: Session, capsys
) -> None:
    """For example a temporary file of a generation that somebody killed."""
    package = support.generate(capsys, opened)
    before = {path.name: path.read_bytes() for path in package.iterdir()}
    (package / ".core.lp.x1.tmp").write_text("", encoding="utf-8")
    answer = support.judge(capsys, opened, "generate")
    assert answer.status == 2
    assert ".core.lp.x1.tmp" in answer.text
    (package / ".core.lp.x1.tmp").unlink()
    assert {path.name: path.read_bytes() for path in package.iterdir()} == before


def test_an_earlier_package_with_the_same_name_loses_its_manifest_before_another_file_changes(
    opened: Session, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    package = support.generate(capsys, opened)
    (package / RECORD_FILE).write_text("{}", encoding="utf-8")
    replace = os.replace

    def broken(source, target, **options) -> None:
        if Path(target).parent == package:
            raise KeyboardInterrupt
        replace(source, target, **options)

    with monkeypatch.context() as patched:
        patched.setattr(os, "replace", broken)
        with pytest.raises(KeyboardInterrupt):
            support.judge(capsys, opened, "generate")
    assert not (package / MANIFEST_FILE).exists()
    assert support.generate(capsys, opened) == package
    assert proof.verify(package).checks[0].status is proof.CheckStatus.PASSED


def _bytes(package: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in package.iterdir()}


def _older(package: Path) -> dict[str, bytes]:
    """Give the package other content, as another version of affirmatrix can write it."""
    path = package / RECORD_FILE
    path.write_bytes(path.read_bytes() + b"\n")
    list_again(package)
    assert proof.verify(package).checks[0].status is proof.CheckStatus.PASSED
    return _bytes(package)


def test_a_file_that_is_too_large_for_the_system_leaves_the_older_package(
    opened: Session, capsys
) -> None:
    """The system itself refuses the write here, as it does on a full disk."""
    resource = pytest.importorskip("resource")
    package = support.generate(capsys, opened)
    before = _older(package)
    limits = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (max(map(len, before.values())) - 1, limits[1]))
    try:
        answer = support.judge(capsys, opened, "generate")
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limits)
    assert answer.status == 2, answer.text
    assert f"the package in {package} cannot be written" in answer.text
    assert _bytes(package) == before


@pytest.mark.parametrize("older", [True, False], ids=["older-package", "no-package"])
def test_a_disk_that_is_full_at_any_file_changes_nothing(
    opened: Session, monkeypatch: pytest.MonkeyPatch, capsys, older: bool
) -> None:
    package = support.generate(capsys, opened)
    before = _older(package)
    if not older:
        shutil.rmtree(package)
    sync = os.fsync
    for free in range(len(before)):
        written: list[int] = []

        def full(handle: int, free=free, written=written) -> None:
            written.append(handle)
            if len(written) > free:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            sync(handle)

        with monkeypatch.context() as patched:
            patched.setattr(os, "fsync", full)
            answer = support.judge(capsys, opened, "generate")
        assert answer.status == 2, answer.text
        assert os.strerror(errno.ENOSPC) in answer.text
        if older:
            assert _bytes(package) == before
        else:
            assert not package.exists()


def test_an_error_at_a_rename_is_a_refusal_and_leaves_no_manifest(
    opened: Session, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    package = support.generate(capsys, opened)
    names = set(_older(package))
    replace = os.replace

    def refused(source, target, **options) -> None:
        if Path(target).name == MANIFEST_FILE:
            raise PermissionError(errno.EACCES, "refused")
        replace(source, target, **options)

    with monkeypatch.context() as patched:
        patched.setattr(os, "replace", refused)
        answer = support.judge(capsys, opened, "generate")
    assert answer.status == 2, answer.text
    assert set(_bytes(package)) == names - {MANIFEST_FILE}


@pytest.mark.parametrize("name", ["core.lp", RECORD_FILE, MANIFEST_FILE])
@pytest.mark.parametrize("kind", ["folder", "link", "pipe"])
def test_anything_but_a_file_in_the_place_of_a_file_is_refused_before_a_change(
    opened: Session, capsys, name: str, kind: str
) -> None:
    package = support.generate(capsys, opened)
    _older(package)
    (package / name).unlink()
    if kind == "folder":
        (package / name).mkdir()
    elif kind == "link":
        (package / name).symlink_to("verdict.lp")
    else:
        os.mkfifo(package / name)
    before = {path.name: path.lstat().st_ino for path in package.iterdir()}
    answer = support.judge(capsys, opened, "generate")
    assert answer.status == 2, answer.text
    assert f"{name!r}, which is no regular file" in answer.text
    assert {path.name: path.lstat().st_ino for path in package.iterdir()} == before


def test_two_expected_digests_are_refused_before_the_package_is_read(package: Path, capsys) -> None:
    digest = package_digest(package)
    (package / MANIFEST_FILE).write_text("no JSON", encoding="utf-8")
    for other in (digest, "sha256:" + "0" * 64):
        asked = ("proof", "verify", str(package), "--expect", digest, "--expect", other)
        answer = support.ask(capsys, *asked)
        assert answer.status == 2
        assert "--expect is given 2 times" in answer.text


def test_a_recorded_version_cannot_write_a_line_of_the_report(package: Path, capsys) -> None:
    forged = {"affirmatrix": "1\nfindings: 0", "clingo": "5"}
    edit(package, MANIFEST, lambda body: body.update(versions=forged))
    text = support.ask(capsys, "proof", "show", str(package)).out
    assert r"versions: affirmatrix '1\nfindings: 0', clingo 5" in text.splitlines()


def test_a_package_of_an_earlier_version_has_a_digest_and_no_list(tmp_path: Path) -> None:
    package = golden_copy(tmp_path)
    stored = proof.read_package(package)
    assert stored.digest == package_digest(package)
    assert "files" not in json.loads((package / MANIFEST_FILE).read_text(encoding="utf-8"))
    assert proof.verify(package).versions == ()
