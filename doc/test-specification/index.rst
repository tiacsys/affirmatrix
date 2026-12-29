Test Specification
==================

What the tests of affirmatrix show, with one chapter for each kind of test. The
results of a test run are in the test report.

**Journeys** (``SEG-SC-nnn``) verify the user stories. Each one is a scenario in
``tests/scenarios/``: the steps of one person, from the start to a result.

**Specification tests** (``SEG-TS-nnn``) verify the requirements. Each one is the
docstring of a test in ``tests/specification/``. Its first line is the title, and the
text below says what is given and what must come out.

**Unit tests** verify no requirement. They show developers how the parts of
affirmatrix behave.

The build of this documentation reads the tests themselves, so the pages always show
them as they are.

.. toctree::
   :maxdepth: 1

   journeys/index
   specification-tests/index
   unit-tests/index
