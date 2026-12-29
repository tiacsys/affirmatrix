The rules engine
================

The rules that decide the state of an edge, which requirements are satisfied and what
blocks a proof are not Python code. They are two Datalog programs, each in one file of
the package:

- ``src/affirmatrix/drift/core.lp`` decides the state of each edge
  (:need:`SEG-SREQ-505`, :doc:`drift-derivation`). It is the same for every project.
- ``src/affirmatrix/satisfaction/verdict.lp`` decides satisfaction and the findings of the
  package gate (:need:`SEG-SREQ-498`, :need:`SEG-SREQ-501`). A project can replace it.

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

The second argument of the function, ``rules``, replaces the rules of the file.

The rules of a project
----------------------

The configuration of a case can name a file with other rules (:need:`SEG-SYS-016`). One
function finds the rules for a case, :func:`~affirmatrix.satisfaction.rules_for`. It gives
the content, the name for messages and the source: affirmatrix or the case.
:cmd:`proof check`, :cmd:`proof generate` and :cmd:`proof verify` all use it. If it cannot
give the rules that the case names, it raises an error. It never gives the rules of
affirmatrix in their place.

The private module ``satisfaction/_language.py`` checks the text before clingo evaluates
it. A program for clingo can open files, run code, or calculate without an end. So the check
does not look for what is dangerous. It has two lists of what is allowed, and it refuses
everything else (:need:`SEG-SREQ-511`):

1. It reads the text sign by sign, before clingo sees it. This step comes first because
   clingo opens an included file while it reads a program. A ``#`` outside a comment and a
   text is never allowed.
2. clingo turns the text into a tree, and the check compares each part of the tree with the
   known forms. A new kind of statement in a later clingo is unknown, so it is refused.

Before these steps, the check refuses signs that a reader does not see, also in comments. A
person judges these rules, so the file must be what it looks like.

Then the check looks at the names (:need:`SEG-SREQ-512`, :need:`SEG-SREQ-513`,
:need:`SEG-SREQ-514`). It also refuses a name that depends on its own negation
(:need:`SEG-SREQ-515`). So the rules have exactly one answer for every graph, and clingo does
not search for one. The engine still counts the answers.

A spelling error must not change a verdict without a message. So the check refuses a variable
that stands only one time in its rule. It also refuses a name that no rule for ``satisfied``, ``blocks`` or ``note`` needs (:need:`SEG-SREQ-552`). It also joins
all arguments that can hold the same value, over all rules. If one of them is a type, a state
or a result, each text at these arguments must be a known one (:need:`SEG-SREQ-553`).

The rules of affirmatrix pass the same check. :doc:`../../reference/project-rules` describes
the language.

The language has no calculation and no function, so a program knows only the values in the
graph and in its own text. For this reason each program ends. But a rule can combine many
items, and this can take longer than anybody can wait.

A process for the rules of a project
------------------------------------

Nothing can stop clingo from outside while it works. So the private module
``_rules_process.py`` evaluates the rules of a project in a child process, and stops this
process after 120 seconds (:need:`SEG-SREQ-551`). Rules with the content of the running
affirmatrix are evaluated in the process of the command. So a case without rules of its own
loses no time.

- The child loads the same affirmatrix as its parent, or it refuses to work. The environment
  does not change what it loads. With the installed command, the present directory does not
  change it either. With ``python -m``, Python looks in the present directory first, and the
  child then does the same as its parent.
- The rules, the facts and the answer go through pipes. No file lies on a disk where somebody
  can exchange it.
- The child ends with its parent, also after Ctrl-C.
- If the child ends without an answer, there is no verdict, and the command refuses. An answer
  counts only if the child ended with status 0 and the answer holds each entry point.
- The parent checks that clingo can read each identifier before it starts the child.

The one use of clingo
---------------------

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

- **The rules** in ``core.lp`` and in ``verdict.lp``. A person can read all of them. If a
  project brings its own rules, a person must read these. affirmatrix checks their
  language, and it does not judge whether they are good.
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
