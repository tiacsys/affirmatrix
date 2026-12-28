The rules engine
================

The rules that decide which requirements are satisfied are not Python code. They
are a Datalog program in one file of the package,
``src/affirmatrix/satisfaction/verdict.lp`` (:need:`SEG-SREQ-498`). The decision
and its reasons are in :doc:`../decisions/0021-rules-in-datalog`.

The file explains itself. Its first part shows how to read a rule and describes the
inputs. A person who does not know Datalog can check the rules there against
:need:`SEG-SREQ-006`, :need:`SEG-SREQ-007` and :need:`SEG-SREQ-355`.

From a graph to a verdict
-------------------------

.. code-block:: python

   from affirmatrix import satisfaction

   verdict = satisfaction.evaluate(built)
   verdict.is_satisfied("SREQ-1")

:func:`~affirmatrix.satisfaction.evaluate` does three things:

1. It writes the whole graph as facts: ``node(Item, Type)``,
   ``link(From, Type, To, State)`` and ``result(Outcome, Result)``.
2. It gives the facts and the text of the rules to clingo.
3. It reads the answer. A requirement is satisfied if the rules derive
   ``satisfied`` for it (:need:`SEG-SREQ-499`). The outcomes that are not complete
   are the items of ``discarded``.

The second argument of the function, ``rules``, replaces the text of the file. No
command uses this argument yet. The names of the inputs can still change.

The private module ``satisfaction/_engine.py`` is the only one that uses clingo:

- It gives each identifier to clingo as a value. Nothing parses the identifier, so a
  quotation mark in it cannot change the program.
- It imports clingo when it evaluates rules, and not earlier. A command that needs no
  verdict does not load it.
- It keeps all messages of clingo away from the terminal. It raises
  :class:`~affirmatrix.satisfaction.RulesError` in each of these cases: clingo cannot
  evaluate the rules, clingo gives a message about them, the rules do not give exactly
  one answer, or clingo cannot read an identifier. :cmd:`proof check` and
  :cmd:`proof generate` then refuse. :cmd:`proof verify` reports the rebuilt evidence as not
  judged.

What a reader has to trust
--------------------------

**The rules in the file do not decide yet what blocks a proof.** The package gate takes
only the discarded outcomes from them. The coverage gaps that :cmd:`proof check` reports
come from the leaf and non-leaf rules in Python (see :doc:`package-gate`). This stays so
until the gate uses the engine.

The verdict that :func:`~affirmatrix.satisfaction.evaluate` gives is correct if these
four parts are correct:

- **The rules** in ``verdict.lp``. A person can read all of them.
- **The facts.** The function that writes them has about ten lines and leaves no node
  and no link out.
- **clingo.** It is compiled code from another project.
- **The check for cycles** in the graph builder (:doc:`graph-builder`), which runs
  first. The rules do not find a cycle in the refinements. They could report all
  requirements of a cycle as satisfied.

The developer tests reduce the trust that the first three parts need. They judge the
same graphs a second time with rules in Python, which do not use clingo, and the two
answers must be equal. They do this for each graph that a developer test evaluates with
the rules of affirmatrix, for 1,500 generated graphs and for the fixture stores. They
also do it for the case of this project, but only in a checkout that has the directory
``case/``. The checkout of the continuous integration does not have it, so this
comparison is skipped there.

This comparison does not find an error that is in both. The rules in Python and the
rules in the file come from the same requirements.
