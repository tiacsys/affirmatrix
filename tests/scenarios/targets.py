"""Robot Framework listener for target journeys: the scenarios with the tag ``target``.

A target journey describes behaviour that affirmatrix does not have yet. While it
fails, it is reported as skipped, with the step where it stopped and the reason.
When it passes, the run fails until the tag is removed. A scenario that skips
itself stays as it is. The end of the run lists the targets that are open.

A setup or teardown that fails is not a target that is not reached: it is a
fault, and it stays a failure.

Give the file to ``--listener``. Each run gets an instance of its own.
"""

ROBOT_LISTENER_API_VERSION = 3
TAG = "target"


class targets:  # Robot takes the class that has the name of the module.
    ROBOT_LISTENER_API_VERSION = ROBOT_LISTENER_API_VERSION

    def __init__(self):
        # The identifier of each open target: its name, the step and the message it had.
        self._open = {}

    def end_test(self, data, result):
        if TAG not in result.tags:
            return
        if result.passed:
            result.status = "FAIL"
            result.message = f"The target is reached. Remove the tag '{TAG}' from this scenario."
        elif result.failed and not _fixture_failed(result):
            step = next((_name(item) for item in result.body if item.status == "FAIL"), None)
            self._open[result.id] = (result.name, step, result.message)
            where = f", stopped at: {step}" if step else ""
            result.status = "SKIP"
            result.message = f"Target not reached yet{where}\n{result.message}"

    def end_suite(self, data, result):
        # A suite setup or teardown fails the tests of its suite. Robot does not
        # apply that to a skipped test, so give the targets their failure back.
        if not _fixture_failed(result):
            return
        for test in result.all_tests:
            if test.id in self._open:
                _, _, message = self._open.pop(test.id)
                test.status = "FAIL"
                test.message = f"{message}\nThe setup or teardown of a suite failed."

    def close(self):
        if not self._open:
            return
        print(f"Open targets: {len(self._open)}")
        for name, step, _ in self._open.values():
            print(f"  {name}" + (f" (at: {step})" if step else ""))


def _fixture_failed(result):
    """Whether the setup or the teardown of a test or of a suite failed."""
    return (result.has_setup and result.setup.status == "FAIL") or (
        result.has_teardown and result.teardown.status == "FAIL"
    )


def _name(item):
    return getattr(item, "name", None) or item.type
