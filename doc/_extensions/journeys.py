"""The chapter "Journeys", from the scenarios in ``tests/scenarios/``, and their results.

A journey is a test case of Robot Framework. Its documentation has the same fields as the
docstring of a test, and its steps are sentences. Robot Framework's own parser reads the
file. A file has the settings in `_SETTINGS` and journeys, and a journey has documentation,
tags and steps. Everything else is an error, such as a loop or a step with arguments.

The chapter has one page for each persona: a section of the requirement specification that
holds user stories. The journeys of the "Safety manager" are in
``journey_safety_manager.robot``.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

from docstring_fields import read_fields
from requirement_pages import Page, Requirement
from rst_text import count, heading, indent, need_title, plain, toctree
from sphinx.errors import ExtensionError

#: The folder of the chapter in the test specification.
CHAPTER = "journeys"
USER_STORY = "us"
#: The tag of a journey for behaviour that affirmatrix does not have yet.
TARGET = "target"
NOT_REACHED = "not reached yet"
SCENARIOS = ("tests", "scenarios")
_FILE_PREFIX = "journey_"
_STEP = re.compile(r"(Given|When|Then|And|But) (.+)", re.DOTALL)
#: The settings that a file can have, by the names of Robot Framework's parser. The pages do
#: not show the resource file and the teardown: they do not change what a journey says.
_SETTINGS = ("Documentation", "ResourceImport", "TestTeardown", "TestTags")
_NO_CONTENT = ("EmptyLine", "Comment")
_OUTCOMES = {"PASS": "passed", "FAIL": "failed", "SKIP": "skipped"}


@dataclass(frozen=True, slots=True)
class Journey:
    """One scenario. ``persona`` comes from the name of its file, such as ``safety_manager``.

    A journey can have no user story yet. Then ``verifies`` is empty.
    """

    test_id: str
    title: str
    verifies: tuple[str, ...]
    prose: str
    steps: tuple[tuple[str, str], ...]
    target: bool
    persona: str
    nodeid: str


def collect_journeys(root: Path) -> list[Journey]:
    """The journeys of all ``.robot`` files in ``root``, in the order of the files."""
    found: dict[str, Journey] = {}
    for path in sorted(root.rglob("*.robot")):
        for journey in _read_file(path):
            other = found.setdefault(journey.test_id, journey)
            if other is not journey:
                raise ExtensionError(
                    f"{journey.test_id} is the identifier of both {other.nodeid} "
                    f"and {journey.nodeid}"
                )
    return list(found.values())


def _read_file(path: Path) -> list[Journey]:
    from robot.api.parsing import SettingSection, TestCaseSection, get_model
    from robot.model import Tags

    if not path.stem.startswith(_FILE_PREFIX):
        raise ExtensionError(f"{path}: the name of a file of journeys is journey_<persona>.robot")
    model = get_model(path)
    for node in ast.walk(model):
        for error in getattr(node, "errors", ()):
            raise ExtensionError(f"{path}:{node.lineno}: {error}")
    tags = Tags()
    cases = []
    for section in model.sections:
        if isinstance(section, SettingSection):
            for setting in section.body:
                kind = type(setting).__name__
                if kind == "TestTags":
                    tags.add(setting.values)
                elif kind not in (*_SETTINGS, *_NO_CONTENT):
                    raise ExtensionError(
                        f"{path}:{setting.lineno}: a file of journeys has the settings "
                        f"{', '.join(_SETTINGS)} only, and not {kind}"
                    )
        elif isinstance(section, TestCaseSection):
            cases += section.body
        elif section.header is not None:
            raise ExtensionError(
                f"{path}:{section.lineno}: a file of journeys has settings and journeys only"
            )
    return [_journey(case, path, tags) for case in cases if type(case).__name__ == "TestCase"]


def _journey(case, path: Path, file_tags) -> Journey:
    from robot.model import Tags

    nodeid = f"{'/'.join(SCENARIOS)}/{path.name}::{case.name}"
    documentation = ""
    # Robot Framework compares the tags: "Target" is "target", and "-target" takes it away.
    tags = Tags(file_tags)
    steps: list[tuple[str, str]] = []
    for statement in case.body:
        kind = type(statement).__name__
        if kind == "Documentation":
            documentation = statement.value
        elif kind == "KeywordCall":
            step = _STEP.fullmatch(statement.keyword or "")
            if not step or statement.args or statement.assign:
                raise ExtensionError(
                    f"{path}:{statement.lineno}: a step is one sentence that starts with "
                    "Given, When, Then, And or But"
                )
            steps.append((step[1], step[2]))
        elif kind == "Tags":
            tags.add(statement.values, remove_negated=True)
        elif kind not in _NO_CONTENT:
            raise ExtensionError(
                f"{path}:{statement.lineno}: a journey has documentation, tags and steps only, "
                f"and not {kind}"
            )
    test_id, verifies, prose = read_fields(documentation, nodeid)
    target = TARGET in tags
    persona = path.stem.removeprefix(_FILE_PREFIX)
    return Journey(test_id, case.name, verifies, prose, tuple(steps), target, persona, nodeid)


def journey_pages(start: Page, journeys: list[Journey]) -> dict[str, str]:
    """The text of each page of the chapter, by its path in the folder of the chapter."""
    personas = {
        section.title.lower().replace(" ", "_"): (page, section.title, stories)
        for page in start.walk()
        for section in page.content.sections
        if (stories := [one for one in section.every_requirement() if one.kind == USER_STORY])
    }
    known = {story.need_id for _, _, stories in personas.values() for story in stories}
    by_persona: dict[str, list[Journey]] = {persona: [] for persona in personas}
    for journey in journeys:
        if journey.persona not in personas:
            raise ExtensionError(
                f"{journey.nodeid}: no section of user stories is about {journey.persona!r}"
            )
        for need_id in journey.verifies:
            if need_id not in known:
                raise ExtensionError(
                    f"{journey.test_id} ({journey.nodeid}) verifies {need_id}, "
                    "which is not a user story"
                )
        by_persona[journey.persona].append(journey)
    verified = {need_id for journey in journeys for need_id in journey.verifies}
    names = {persona: persona.replace("_", "-") for persona in personas}
    texts = {"index.rst": _chapter(journeys, list(names.values()))}
    for persona, (page, title, stories) in personas.items():
        open_stories = [story for story in stories if story.need_id not in verified]
        out = [
            *heading(title, "="),
            f":external+srs:doc:`{_stories(len(stories))} <{page.name}>`, "
            f"{len(open_stories) or 'none'} without a journey.",
            "",
        ]
        for journey in by_persona[persona]:
            out += _card(journey)
        out += _without_journey(open_stories)
        texts[f"{names[persona]}.rst"] = "\n".join(out)
    return texts


def _stories(number: int) -> str:
    return "1 user story" if number == 1 else f"{number} user stories"


def _chapter(journeys: list[Journey], names: list[str]) -> str:
    out = [
        *heading("Journeys", "="),
        "A journey shows how a person reaches a goal with affirmatrix, and which",
        ":external+srs:doc:`user stories <user-stories>` this verifies. There is one page for",
        f"each persona. The chapter has {count(len(journeys), 'journey')}.",
        "",
        "The steps are the test itself: Robot Framework runs each sentence with the real",
        f'commands. A journey with the words "{NOT_REACHED}" describes behaviour that',
        "affirmatrix does not have yet.",
        "",
    ]
    return "\n".join(out + toctree([f"{CHAPTER}/{name}" for name in names]))


def _card(journey: Journey) -> list[str]:
    out = [
        f".. journey:: {need_title(journey.title)}",
        f"   :id: {journey.test_id}",
        f"   :nodeid: {journey.nodeid}",
    ]
    if journey.verifies:
        out.append(f"   :verifies: {', '.join(journey.verifies)}")
    if journey.target:
        out.append(f"   :status: {NOT_REACHED}")
    out.append("")
    if journey.prose:
        out += [indent(journey.prose), ""]
    return [*out, *(f"   | **{word}** {plain(text)}" for word, text in journey.steps), ""]


def _without_journey(stories: list[Requirement]) -> list[str]:
    if not stories:
        return []
    return [
        ".. rubric:: User stories without a journey",
        "   :heading-level: 2",
        "",
        *(f"* :need:`{one.need_id} <{one.need_id}>` {plain(one.title)}" for one in stories),
        "",
    ]


def journey_results(output: Path) -> list[tuple[str, str]]:
    """The node id and the result of each journey in an ``output.xml`` of Robot Framework."""
    from robot.api import ExecutionResult
    from robot.errors import DataError

    try:
        suite = ExecutionResult(output, include_keywords=False).suite
    except DataError as error:
        raise ExtensionError(f"{output} is not a result of Robot Framework: {error}") from error
    return [(_result_nodeid(test, output), _OUTCOMES[test.status]) for test in suite.all_tests]


def _result_nodeid(test, output: Path) -> str:
    """The node id without the folder of the checkout, which can be on another machine."""
    parts = Path(test.source or "").parts
    for start in range(len(parts) - 1, 0, -1):
        if parts[start - 1 : start + 1] == SCENARIOS:
            return f"{'/'.join(parts[start - 1 :])}::{test.name}"
    raise ExtensionError(f"{output}: {test.name!r} does not come from {'/'.join(SCENARIOS)}")
