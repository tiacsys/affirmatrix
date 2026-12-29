"""What every test shares: a documentation build of a fixture counts as current.

A real documentation build names the commit it was made from, and the command line
refuses one that does not (ADR-0019). Most fixtures hold an export and no such
record, and their repositories are often plain directories, because their tests are
about something else. For them the comparison with the current commit is left out. A
fixture that does hold the record is compared as in real life. A test with the marker
``build_records`` gets the comparison in every case.
"""

from __future__ import annotations

import pytest

from affirmatrix.cli import _builds
from affirmatrix.sources import builds


@pytest.fixture(autouse=True)
def _builds_without_a_record_are_current(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    if request.node.get_closest_marker("build_records"):
        return
    settle = _builds.settle

    def lenient(config, accepted):
        for name in builds.names(config):
            location = config.location(name)
            records = [f"{repository}.sha" for repository in config.inputs[name].repositories]
            if location is None or not any((location / record).exists() for record in records):
                return config, ()
        return settle(config, accepted)

    monkeypatch.setattr(_builds, "settle", lenient)


@pytest.fixture(autouse=True)
def _no_colours_of_the_person(monkeypatch: pytest.MonkeyPatch) -> None:
    """A test has no colours in the terminal of the person who runs it.

    affirmatrix reads the settings file only while colour is on. So no test reads the file
    of this person, also when the output of the tests is not captured. A test about colours
    sets the environment itself.
    """
    monkeypatch.setenv("NO_COLOR", "1")
