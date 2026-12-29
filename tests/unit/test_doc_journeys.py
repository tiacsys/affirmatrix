"""The chapter "Journeys" of the documentation, and the results of the journeys."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("sphinx")
pytest.importorskip("robot", reason="Robot Framework is not installed (group 'scenarios')")

from sphinx.errors import ExtensionError

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "doc" / "_extensions"))

sys.path.insert(0, str(ROOT))

import journeys  # noqa: E402
import testdocs  # noqa: E402
from doc import _driver  # noqa: E402
from requirement_pages import Page, Requirement, Section  # noqa: E402

STORIES = {
    "Safety manager": ["US-1", "US-2"],
    "CI pipeline administrator": ["US-3"],
}
FIELDS = "\n".join(
    [
        "    [Documentation]    What the person wants.",
        "    ...",
        "    ...    :test-id: SC-1",
        "    ...    :verifies: US-1",
    ]
)
STEPS = "    Given a case\n    When the manager looks\n    Then a_word is shown"


def _start() -> Page:
    sections = [
        Section(persona, [Requirement(one, f"Story {one}", "us") for one in stories])
        for persona, stories in STORIES.items()
    ]
    return Page("user-stories", Section("User Stories", [], sections), ())


def _write(root: Path, body: str, *, name: str = "journey_safety_manager", head: str = "") -> None:
    root.mkdir(parents=True, exist_ok=True)
    text = f"{head}*** Test Cases ***\nThe manager looks\n{body}\n"
    (root / f"{name}.robot").write_text(text, encoding="utf-8")


def test_the_card_has_the_story_and_the_steps_as_in_the_file(tmp_path: Path) -> None:
    _write(tmp_path, f"{FIELDS}\n{STEPS}")

    page = journeys.journey_pages(_start(), journeys.collect_journeys(tmp_path))[
        "safety-manager.rst"
    ]

    assert ".. journey:: The manager looks\n   :id: SC-1\n" in page
    assert "   :verifies: US-1\n" in page
    assert (
        "   What the person wants.\n\n"
        "   | **Given** a case\n   | **When** the manager looks\n   | **Then** a\\_word is shown\n"
    ) in page
    assert ":status:" not in page


def test_each_persona_has_a_page_in_the_order_of_the_user_stories(tmp_path: Path) -> None:
    _write(tmp_path, f"{FIELDS}\n{STEPS}")

    pages = journeys.journey_pages(_start(), journeys.collect_journeys(tmp_path))

    assert set(pages) == {"index.rst", "safety-manager.rst", "ci-pipeline-administrator.rst"}
    chapter = pages["index.rst"]
    first = chapter.index("/journeys/safety-manager")
    assert first < chapter.index("/journeys/ci-pipeline-administrator")
    assert "`2 user stories <user-stories>`, 1 without a journey" in pages["safety-manager.rst"]
    assert "* :need:`US-2 <US-2>` Story US-2" in pages["safety-manager.rst"]
    assert "`1 user story <user-stories>`, 1 without" in pages["ci-pipeline-administrator.rst"]


@pytest.mark.parametrize(
    ("file_tags", "tags", "is_target"),
    [
        ("", "target", True),
        ("target", "", True),
        ("", "Target", True),
        ("TAR_GET", "other", True),
        ("target", "-target", False),
        ("Target", "other    -target", False),
        ("", "target2", False),
    ],
)
def test_a_target_says_that_it_is_not_reached_yet(
    tmp_path: Path, file_tags: str, tags: str, is_target: bool
) -> None:
    """The tags are compared as Robot Framework compares them."""
    tag = f"    [Tags]    {tags}\n" if tags else ""
    head = f"*** Settings ***\nTest Tags    {file_tags}\n" if file_tags else ""
    _write(tmp_path, f"{FIELDS}\n{tag}{STEPS}", head=head)

    pages = journeys.journey_pages(_start(), journeys.collect_journeys(tmp_path))

    assert ("   :status: not reached yet\n" in pages["safety-manager.rst"]) == is_target


def test_a_journey_without_a_user_story_is_shown_without_one(tmp_path: Path) -> None:
    fields = FIELDS.rpartition("\n")[0]
    _write(tmp_path, f"{fields}\n{STEPS}")

    pages = journeys.journey_pages(_start(), journeys.collect_journeys(tmp_path))

    assert "   :id: SC-1\n" in pages["safety-manager.rst"]
    assert ":verifies:" not in pages["safety-manager.rst"]


def test_a_journey_without_an_identifier_is_an_error(tmp_path: Path) -> None:
    _write(tmp_path, f"    [Documentation]    Text.\n{STEPS}")

    with pytest.raises(ExtensionError, match="The manager looks has no identifier"):
        journeys.collect_journeys(tmp_path)


def test_two_journeys_with_the_same_identifier_are_an_error_that_names_both(tmp_path: Path) -> None:
    _write(tmp_path, f"{FIELDS}\n{STEPS}")
    _write(tmp_path, f"{FIELDS}\n{STEPS}", name="journey_assessor")

    with pytest.raises(ExtensionError, match="SC-1 .*journey_assessor.*journey_safety_manager"):
        journeys.collect_journeys(tmp_path)


def test_a_user_story_that_does_not_exist_is_an_error_that_names_both(tmp_path: Path) -> None:
    _write(tmp_path, f"{FIELDS}, US-9\n{STEPS}")

    with pytest.raises(ExtensionError, match="SC-1 .* verifies US-9"):
        journeys.journey_pages(_start(), journeys.collect_journeys(tmp_path))


def test_a_persona_without_user_stories_is_an_error(tmp_path: Path) -> None:
    _write(tmp_path, f"{FIELDS}\n{STEPS}", name="journey_visitor")

    with pytest.raises(ExtensionError, match="'visitor'"):
        journeys.journey_pages(_start(), journeys.collect_journeys(tmp_path))


@pytest.mark.parametrize(
    ("body", "head", "message"),
    [
        (f"{FIELDS}\n    [Bogus]    x\n{STEPS}", "", "Bogus"),
        (f"{FIELDS}\n{STEPS}", "*** Settings ***\nBogus    x\n", "Bogus"),
        (f"{FIELDS}\n{STEPS}", "*** Settings ***\nTest Setup    Log    1\n", "not TestSetup"),
        (f"{FIELDS}\n{STEPS}", "*** Settings ***\nDefault Tags    target\n", "not DefaultTags"),
        (f"{FIELDS}\n{STEPS}", "*** Keywords ***\nA\n    No Operation\n", "settings and journeys"),
        (f"{FIELDS}\n    FOR    ${{x}}    IN    1\n        Log    1\n    END", "", "not For"),
        (f"{FIELDS}\n    [Setup]    Log    1\n{STEPS}", "", "not Setup"),
        (f"{FIELDS}\n    Given a case    of water", "", "one sentence"),
        (f"{FIELDS}\n    Look at the case", "", "one sentence"),
        (FIELDS, "", "cannot be empty"),
    ],
    ids=[
        *("journey", "setting", "file-setup", "default-tags", "section", "loop", "setup"),
        *("argument", "no-given", "no-steps"),
    ],
)
def test_something_unknown_in_a_file_is_an_error(
    tmp_path: Path, body: str, head: str, message: str
) -> None:
    _write(tmp_path, body, head=head)

    with pytest.raises(ExtensionError, match=message):
        journeys.collect_journeys(tmp_path)


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A test run with a journey that passes and one that fails, and one test of pytest."""
    root = tmp_path_factory.mktemp("checkout")
    keywords = "\n*** Keywords ***\na case\n    No Operation\nthe manager looks\n    Fail    no\n"
    cases = "Known\n    Given a case\nUnknown\n    When the manager looks"
    scenarios = root / "tests" / "scenarios"
    scenarios.mkdir(parents=True)
    (scenarios / "journey_safety_manager.robot").write_text(
        f"*** Test Cases ***\n{cases}\n{keywords}", encoding="utf-8"
    )
    subprocess.run(
        [sys.executable, "-B", "-m", "robot", "--outputdir", str(root / "run" / "robot")]
        + ["--log", "NONE", "--report", "NONE", str(scenarios)],
        capture_output=True,
        timeout=60,
    )
    (root / "run" / "junit.xml").write_text(
        '<testsuite timestamp="now"><testcase classname="tests.unit.test_a" name="test_b"/>'
        '<testcase classname="tests.unit.test_a" name="test_c[x::y[1]]"><failure/></testcase>'
        "</testsuite>",
        encoding="utf-8",
    )
    return root / "run"


NODE = "tests/scenarios/journey_safety_manager.robot::"


def _journey(name: str, test_id: str, *, target: bool = False) -> journeys.Journey:
    return journeys.Journey(test_id, name, (), "", (), target, "safety_manager", f"{NODE}{name}")


def _spec(name: str, test_id: str) -> testdocs.Specification:
    module = "tests/unit/test_a.py"
    return testdocs.Specification(test_id, (), f"Title of {name}", "", f"{module}::{name}", module)


def test_the_report_has_the_results_of_the_journeys(run: Path) -> None:
    text = testdocs.report_rst(run, [], [_journey("Known", "SC-1")])

    known, unknown = (
        text.split(f".. outcome:: {name}\n")[1].split("\n\n")[0] for name in ("Known", "Unknown")
    )
    assert ":result: passed" in known
    assert ":reports: SC-1" in known
    assert ":result: failed" in unknown
    assert "   * - Passed\n     - 1\n     - 1\n   * - Failed\n     - 1\n     - 1\n" in text


def test_the_failures_are_at_the_top_with_a_link_to_each(run: Path) -> None:
    top, _, results = testdocs.report_rst(run, [], []).partition(".. outcome::")

    for name, nodeid in (
        ("Unknown", f"{NODE}Unknown"),
        ("test\\_c[x::y[1]]", "tests/unit/test_a.py::test_c[x::y[1]]"),
    ):
        outcome = testdocs.outcome_id(nodeid)
        assert f"* :need:`{name} <{outcome}>` in ``{nodeid.partition('::')[0]}``\n" in top
        assert f"   :id: {outcome}\n" in results
    assert "test\\_b" not in top


def test_each_case_of_a_test_with_parameters_has_a_link_to_the_test(run: Path) -> None:
    text = testdocs.report_rst(run, [_spec("test_c", "TS-1")], [])

    case = text.split(".. outcome:: test_c[x::y[1]]\n")[1].split("\n\n")[0]
    assert ":reports: TS-1" in case
    assert text.count(":reports:") == 1
    assert "without a result" not in text


def test_the_report_names_what_has_no_result(run: Path) -> None:
    scenarios = [_journey("Known", "SC-1"), _journey("Absent", "SC-2")]

    text = testdocs.report_rst(run, [_spec("test_b", "TS-1"), _spec("test_d", "TS-2")], scenarios)

    listed = text.split("without a result in this run\n")[1].split(".. outcome::")[0]
    assert "* :need:`SC-2 <SC-2>` Absent\n* :need:`TS-2 <TS-2>` Title of test\\_d\n" in listed
    assert "SC-1" not in listed
    assert "TS-1" not in listed


@pytest.mark.parametrize("target", [True, False])
def test_a_skipped_journey_says_if_it_is_a_target(
    run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: bool
) -> None:
    skipped = testdocs.Result(f"{NODE}Later", "journey_safety_manager.robot", "skipped")
    monkeypatch.setattr(testdocs, "read_journey_results", lambda _: [skipped])

    text = testdocs.report_rst(run, [], [_journey("Later", "SC-1", target=target)])

    assert ("   :status: not reached yet\n" in text) == target


def test_a_result_without_a_journey_has_no_link(run: Path) -> None:
    text = testdocs.report_rst(run, [], [_journey("Known", "SC-1")])

    assert text.count(":reports:") == 1
    assert f":nodeid: {NODE}Unknown" in text


def test_a_run_without_journeys_says_so(run: Path, tmp_path: Path) -> None:
    (tmp_path / "junit.xml").write_bytes((run / "junit.xml").read_bytes())

    text = testdocs.report_rst(tmp_path, [], [_journey("Known", "SC-1")])

    assert "This run has no results of the journeys." in text
    assert "SC-1" not in text


@pytest.mark.parametrize("text", ["", "<robot>", "<testsuites/>", "<html/>", "text"])
def test_a_file_that_is_no_result_of_robot_framework_is_an_error(tmp_path: Path, text: str) -> None:
    (tmp_path / "output.xml").write_text(text, encoding="utf-8")

    with pytest.raises(ExtensionError, match="output.xml is not a result of Robot Framework"):
        journeys.journey_results(tmp_path / "output.xml")


@pytest.mark.parametrize("text", ["", "<testsuites>", "<robot/>", "<html/>", "text"])
def test_a_file_that_is_no_result_of_pytest_is_an_error(tmp_path: Path, text: str) -> None:
    (tmp_path / "junit.xml").write_text(text, encoding="utf-8")

    with pytest.raises(ExtensionError, match="junit.xml is not a JUnit XML file"):
        testdocs.report_rst(tmp_path, [], [])


def test_a_new_run_removes_the_results_of_the_run_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If a runner stops early, the report must not show the results of another run."""
    old = [tmp_path / "junit.xml", tmp_path / testdocs.JOURNEY_RESULTS]
    for file in old:
        file.parent.mkdir(exist_ok=True)
        file.write_text("old", encoding="utf-8")
    present: list[bool] = []

    def stops_early(command: list[str]) -> int:
        present.extend(file.exists() for file in old)
        return 1

    monkeypatch.setattr(_driver, "_run", stops_early)
    monkeypatch.setattr(_driver, "_affirmatrix", lambda: "affirmatrix")

    with pytest.raises(SystemExit) as stopped:
        _driver.cmd_test_run(argparse.Namespace(output=str(tmp_path), name=None))

    assert stopped.value.code == 1
    assert present == [False] * 4
