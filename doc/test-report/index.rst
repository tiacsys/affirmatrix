Test Report
===========

The results of one run of this repository's tests and journeys (``SEG-OUT-…``).
Each result is one need. If the test or the journey is in the test
specification, the result links to it (``reports``), and through it to what it
verifies. A unit test has no such link. The run is a directory in the shape of
a run bundle: ``junit.xml``, ``robot/output.xml``, the revision of the checkout
and its dirty flag, the run name and the commands. ``python -m doc test-run``
makes one in ``build/test-run``; ``python -m doc build --test-run DIR`` names
another.

.. include:: _generated/report.inc
