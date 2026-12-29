"""The fields ``:test-id:`` and ``:verifies:`` in the description of a test.

A field is one line. A line that only looks like one of the fields is an error, because the
test would otherwise be missing in the test specification without a word: a misspelled name,
a missing colon, a second identifier, and a list that goes on in the next line.
"""

from __future__ import annotations

import inspect
import re

from sphinx.errors import ExtensionError

TEST_ID = ":test-id:"
VERIFIES = ":verifies:"
#: Any field, and the two names without a colon or in another spelling. A role is no field.
_LIKE_A_FIELD = re.compile(
    r":[a-z][\w -]*:(?!`)"
    r"|:?\s*(?:test[-_ ]?ids?|verifies)\s*:(?!`)"
    r"|:(?:test[-_ ]?ids?|verifies)\b(?!:`)",
    re.IGNORECASE,
)


def has_fields(text: str) -> bool:
    """Whether a line looks like a field (a mention inside a sentence does not count)."""
    return any(_LIKE_A_FIELD.match(line.strip()) for line in text.splitlines())


def read_fields(text: str, where: str) -> tuple[str, tuple[str, ...], str]:
    """The identifier, everything that the test verifies in its order, and the other text.

    ``where`` names the test in an error. ``verifies`` is empty if there is no such field.
    """
    test_id = ""
    verifies: list[str] = []
    prose: list[str] = []
    after_field = False
    for line in inspect.cleandoc(text).splitlines():
        stripped = line.strip()
        if stripped.startswith(TEST_ID):
            if test_id:
                raise ExtensionError(f"{where} has a second identifier: {stripped}")
            test_id = stripped.removeprefix(TEST_ID).strip()
            if not test_id:
                raise ExtensionError(f"{where}: the field {TEST_ID} is empty")
        elif stripped.startswith(VERIFIES):
            names = [name.strip() for name in stripped.removeprefix(VERIFIES).split(",")]
            if not all(names):
                raise ExtensionError(
                    f"{where}: a name is missing in {stripped!r}. A field is one line: "
                    f"write {VERIFIES} again for more names"
                )
            verifies += names
        elif _LIKE_A_FIELD.match(stripped):
            raise ExtensionError(f"{where}: {stripped!r} is neither {TEST_ID} nor {VERIFIES}")
        elif stripped and after_field:
            raise ExtensionError(
                f"{where}: {stripped!r} is directly below a field. A field is one line, "
                "and an empty line separates it from the text"
            )
        else:
            prose.append(line)
        after_field = stripped.startswith((TEST_ID, VERIFIES))
    if not test_id:
        raise ExtensionError(f"{where} has no identifier (the field {TEST_ID})")
    return test_id, tuple(verifies), "\n".join(prose).strip()
