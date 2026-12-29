Test Specification
==================

What the tests of affirmatrix show, with one chapter for each kind of test. The
results of a test run are in the test report.

**Specification tests** (``SEG-TS-nnn``) verify the requirements. Each one is the
docstring of a test in ``tests/specification/``. Its first line is the title, and the
text below says what is given and what must come out. The build of this documentation
reads the docstrings, so the pages always show the tests as they are.

.. toctree::
   :maxdepth: 2

   specification-tests/index
