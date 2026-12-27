Tutorials
=========

Learning-oriented, end to end. (Diátaxis: tutorials.)

One running story: the controller of a **water heater**. You start with an
empty case and read the project into it. You review the links between needs,
requirements, code and tests. Then somebody lowers the temperature limit, and
you find out what that change touches. At the end you seal a proof that the
water never boils over, and you check that proof as an outsider.

The project is small: two needs, three requirements, two C functions and three
tests. All its files are in the repository of affirmatrix, in
``examples/water-heater``. You need git and Python, but no compiler and no
Doxygen. Read the pages in this order, because each one goes on where the last
one stopped.

.. toctree::
   :maxdepth: 1

   installation
   build-the-graph
   affirm-an-edge
   detect-drift
   seal-and-prove
   verify-a-proof
