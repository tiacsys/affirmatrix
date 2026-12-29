The rules engine
================

The rules that decide the state of an edge, which requirements are satisfied and what
blocks a proof are not Python code. They are two Datalog programs, each in one file of
the package:

- ``src/affirmatrix/drift/core.lp`` decides the state of each edge
  (:need:`SEG-SREQ-505`, :doc:`drift-derivation`). It is the same for every project.
- ``src/affirmatrix/satisfaction/verdict.lp`` decides satisfaction and the findings of the
  package gate (:need:`SEG-SREQ-498`, :need:`SEG-SREQ-501`).

The two programs never run together. The first one runs alone, and its answer is an input
of the second one. So nothing in the second program can change a state. The decision and
its reasons are in :doc:`../decisions/0021-rules-in-datalog`.

Each file explains itself. Its first part shows how to read a rule and describes the
inputs. A person who does not know Datalog can check the rules there against the
requirements: :need:`SEG-SREQ-011` to :need:`SEG-SREQ-014`, :need:`SEG-SREQ-017` and
:need:`SEG-SREQ-507` for the states, :need:`SEG-SREQ-006`, :need:`SEG-SREQ-007` and
:need:`SEG-SREQ-355` for satisfaction, and the requirements of the package gate
(:doc:`package-gate`).

From a graph to a verdict
-------------------------

.. code-block:: python

   from affirmatrix import satisfaction

   verdict = satisfaction.evaluate(built)
   verdict.is_satisfied("SREQ-1")

:func:`~affirmatrix.satisfaction.evaluate` does three things:

1. It writes the whole graph as facts: ``node(Item, Type)``,
   ``link(From, Type, To, State)``, ``result(Outcome, Result)``,
   ``revision(Outcome, Revision)`` and ``expiry(Waiver, Day)``. A day is a number, for
   example 20261228.
2. It gives the facts and the text of the rules to clingo.
3. It reads the answer. A requirement is satisfied if the rules derive
   ``satisfied`` for it (:need:`SEG-SREQ-499`). The outcomes that are not complete
   are the items of ``discarded``.

The package gate uses the same file and one run of its own. It adds two facts,
``current_revision(Revision)`` and ``evaluation_date(Day)``, and it reads ``blocks`` and
``note``.

The second argument of the function, ``rules``, replaces the text of the file. No
command uses this argument yet. The names of the inputs can still change.

The private module ``_rules.py`` is the only one that uses clingo. The suspect detector and
the satisfaction evaluator both use it, so it belongs to neither of them:

- It gives each identifier to clingo as a value. Nothing parses the identifier, so a
  quotation mark in it cannot change the program. The suspect detector gives a number in
  place of each identifier, because its rules do not need the name.
- It imports clingo when it evaluates rules, and not earlier. A command that needs no
  state and no verdict does not load it.
- It keeps all messages of clingo away from the terminal. It raises
  :class:`~affirmatrix.satisfaction.RulesError` in each of these cases: clingo cannot
  evaluate the rules, clingo gives a message about them, the rules do not give exactly
  one answer, or clingo cannot read an identifier. The package gate raises the same
  error if its report cannot show a finding.

What a command does with such an error depends on the program that failed:

- **core.lp.** The suspect detector raises :class:`~affirmatrix.drift.DriftError`, and the
  command refuses. These commands ask for states: :cmd:`graph status`, :cmd:`edge show`,
  :cmd:`edge affirm`, :cmd:`case sync`, :cmd:`proof check` and :cmd:`proof generate`.
- **verdict.lp.** :cmd:`proof check` and :cmd:`proof generate` refuse. :cmd:`proof verify`
  reports the rebuilt evidence as not judged. It never runs the suspect detector.

What a reader has to trust
--------------------------

The answers of :func:`~affirmatrix.satisfaction.evaluate` and of the package gate are
correct if these six parts are correct:

- **The rules** in ``core.lp`` and in ``verdict.lp``. A person can read all of them.
- **The facts.** The function that writes them is short and leaves no node and no link
  out. It gives the state ``broken`` to each link with an absent end. The package gate
  removes the evidence links with an absent end before.
- **The mapping of the findings** in the package gate. It puts each finding in one place
  of the report, or it refuses.
- **The comparison of the content.** Python computes the hashes and compares them. The
  states depend on it, and the verdict depends on the states.
- **clingo.** It is compiled code from another project.
- **The check for cycles** in the graph builder (:doc:`graph-builder`), which runs
  first. The rules do not find a cycle in the refinements. They could report all
  requirements of a cycle as satisfied.

The developer tests reduce the trust that the rules, the facts, the mapping and clingo
need. They judge the same graphs a second time with rules in Python, which do not use
clingo, and the two answers must be equal. For the package gate, they compare the whole
report. They do this for each graph that a developer test evaluates with the rules of
affirmatrix, for 1,500 generated graphs for each of the two and for the fixture stores.
They also do it for the case of this project, but only in a checkout that has the
directory ``case/``. The checkout of the continuous integration does not have it, so
this comparison is skipped there. The states of the edges have a comparison of their
own: for each derivation of a developer test, and for 2,000 generated pairs of sources.

This comparison does not find an error that is in both. The rules in Python and the
rules in the file come from the same requirements.
