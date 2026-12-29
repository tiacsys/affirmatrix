The rules of a project
======================

The key ``verdict-rules`` of :doc:`configuration` names one file with rules. These rules
decide which requirement is satisfied, what blocks a proof and what is only a note. The
file belongs to the project. A new case begins with a copy of the *starter rules* of
affirmatrix, and nothing changes this copy but the project. For an example of a change, see
:doc:`../howto/bring-your-own-rules`.

This page describes what affirmatrix gives to the rules, what it reads from them, and the
language. The comments in ``verdict.lp`` show how to read a rule.

The inputs
----------

affirmatrix gives these statements for the graph that it judges. A rule can use them as a
condition. No rule can define them (:need:`SEG-SREQ-513`).

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Input
     - Meaning
   * - ``node(Item, Type)``
     - The graph holds the item. The type is ``"Requirement"``, ``"Implementation"``,
       ``"TestSpecification"``, ``"TestOutcome"`` or ``"Waiver"``.
   * - ``link(From, Type, To, State)``
     - A link goes from one item to another. The type is ``"Refines"``, ``"Verifies"``,
       ``"Implements"``, ``"Confirms"``, ``"Witnesses"`` or ``"Excuses"``. The state is
       ``"active"``, ``"pending"``, ``"directlyOutdated"``, ``"transitivelySuspect"``,
       ``"doublyOutdated"`` or ``"broken"``.
   * - ``result(Outcome, Result)``
     - A test run ended with ``"passed"``, ``"failed"``, ``"error"`` or ``"skipped"``.
   * - ``revision(Outcome, Revision)``
     - The commit that the test run tested.
   * - ``expiry(Waiver, Day)``
     - The last day on which the waiver is valid.
   * - ``current_revision(Revision)``
     - The commit that affirmatrix judges.
   * - ``evaluation_date(Day)``
     - The day of the judgement.

A day is a number, for example 20261228. All other values are texts. An item is its
identifier, for example ``"WH-REQ-1"``.

An item of a link can be absent from the graph. It then has no ``node``, and the state of
the link is ``"broken"``. affirmatrix leaves out a link of the last three types if one of
its items is absent.

The states come from ``core.lp``, another file of affirmatrix. A project cannot replace
that file.

The entry points
----------------

affirmatrix reads three statements from the rules. All other names are your own.

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Entry point
     - Required
     - Meaning
   * - ``satisfied(Item)``
     - Yes
     - The requirement is satisfied.
   * - ``blocks(Item, Reason)``
     - Yes
     - A finding that blocks the proof.
   * - ``note(Item, Reason)``
     - No
     - A finding that the report shows, and that does not block.

Without a rule for a required entry point, affirmatrix refuses the file
(:need:`SEG-SREQ-512`). It does not ask whether a rule for ``blocks`` can ever apply.
Rules that never block are legal.

The item of a finding is one of these:

- the identifier of an item in the graph
- a link, as ``link(From, Type, To)``
- the word ``scope``, for a finding about the whole scope

The reason is a text in quotation marks. You choose it, and the report shows it unchanged.
A finding about an item that is absent from the graph is an error.

The reasons of affirmatrix keep their meaning. Your rules can use them, and they decide
whether such a finding blocks. But most of them state a fact, and the fact must be true for
the item (:need:`SEG-SREQ-554`). If it is false, affirmatrix gives no report.

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Reason
     - What must be true
   * - ``strong edge not active``
     - The item is a link of the type ``"Refines"``, ``"Verifies"`` or ``"Implements"``, and
       its state is not ``"active"``.
   * - ``the design set is empty``
     - The item is ``scope``, and the graph holds no requirement.
   * - ``failing outcome is not excused by a valid waiver``
     - The result is ``"failed"`` or ``"error"``, and no valid waiver excuses the outcome.
   * - ``failing outcome is excused by a valid waiver``
     - The result is ``"failed"`` or ``"error"``, and a valid waiver excuses the outcome.
   * - ``outcome discarded as incomplete evidence``
     - The graph lacks a test that the outcome confirms, or an implementation that it
       witnesses.
   * - ``outcome was skipped``
     - The result is ``"skipped"``.
   * - ``outcome's recorded revision differs from the current revision``
     - The revision of the outcome is not the current one. The package then leaves out
       this outcome. If your rules count such outcomes as evidence, use a reason of your own.

The reason ``the requirement's own coverage is incomplete`` is a judgement. It needs a
requirement as its item, and your rules decide when it applies.

The language
------------

The language is a small part of the language of clingo. affirmatrix refuses everything that
this section does not name (:need:`SEG-SREQ-511`).

.. code-block:: prolog

   % A requirement without a test with an active link.
   untested(Item) :- node(Item, "Requirement"), not has_test(Item).
   has_test(Item) :- link(_, "Verifies", Item, "active").
   blocks(Item, "the requirement has no test") :- untested(Item).

**A rule** has one head, and it can have conditions after ``:-``. A comma stands between
two conditions. A semicolon means the same as the comma there. A full stop ends the rule. A head without conditions always applies.

**A condition** is one of these:

- a name with its arguments: an input, or a name that a rule defines
- the same with one ``not`` before it
- a comparison of two arguments with ``=``, ``!=``, ``<``, ``<=``, ``>`` or ``>=``. The signs
  ``==`` and ``<>`` are other forms of ``=`` and ``!=``.

**An argument** is one of these:

- a variable, which starts with a capital letter
- ``_`` for any value
- a text in double quotation marks, on one line. In it, ``\"`` stands for a quotation mark
  and ``\\`` for a backslash. Every other use of a backslash is refused.
- a whole number from 0 to 2147483647
- the word ``scope``

**A comment** starts with ``%`` and goes to the end of the line. A comment over several lines
between ``%*`` and ``*%`` is refused, because a reader can take a rule in it for a real one.
Put ``%`` before each line.

affirmatrix also refuses a program in which one of these is wrong:

- Each variable needs a value from a condition with a name and without ``not``.
- Each variable stands at least two times in its rule (:need:`SEG-SREQ-511`). A variable that
  stands one time joins nothing, and it is most often a spelling error, such as ``Itm`` for
  ``Item``. If a value does not matter, write ``_``.
- ``blocks`` and ``note`` stand only in heads.
- Each name in a condition is an input or has a rule, with the same number of arguments
  (:need:`SEG-SREQ-514`).
- A rule for ``satisfied``, ``blocks`` or ``note`` needs each name that a rule defines, directly
  or through other rules (:need:`SEG-SREQ-552`). So ``block(Item, "a reason")`` is an error,
  and not a finding that nobody sees. Delete a helper rule that nothing needs any more.
- Each type, each state and each result is one of those in the table of the inputs
  (:need:`SEG-SREQ-553`). ``"Calls"`` is also a type of a link. affirmatrix follows the values
  through all rules, so it also finds ``strong("Verfies")`` in a rule of its own.
  For a word of your own, use a name of its own, as in the example below.
- A reason has at least one sign that a reader can see.

So a spelling error in one of these places is an error, and not a rule that never applies.

This example is refused. The second argument of ``test_state`` holds results, and
``"no test"`` is no result:

.. code-block:: prolog

   test_state(I, Result) :- link(T, "Verifies", I, _), link(O, "Confirms", T, _), result(O, Result).
   test_state(I, "no test") :- node(I, "Requirement"), not tested(I).

Give your own word a name of its own, for example ``without_test(I)``.

affirmatrix cannot know everything. These errors stay without a message:

- a wrong identifier, a wrong revision, or a wrong word that only your rules use
- a day in quotation marks: a day is a number, so ``Day > "20270630"`` compares it with a text
  and not with a day
- ``"scope"`` in quotation marks as a word of your own: it is a text, and not the word
  ``scope``

**Signs that a reader does not see** are refused in the whole file, also in a comment and in
a reason. They can make a line look different from what clingo reads. These signs are:

- the control signs, except the tab and the line end
- the signs for the direction and the format of a text
- the signs that Unicode calls *default ignorable*, for example a space without a width, and
  the empty Braille pattern
- each space other than the usual one, and the separators for lines and paragraphs

A line ends with a line feed, or
with a carriage return and a line feed. The message names the sign by its number, for example
``U+202E``. Some editors put the sign ``U+FEFF`` at the start of a file. Save the file as UTF-8
without it.

These parts of clingo are examples of what is not in the language: calculations, intervals,
sets with a count, choices, constraints, functions, and each statement that starts with
``#``, such as ``#include``, ``#show`` and ``#script``.

The answer
----------

Rules can use each other in a circle, for example to follow a chain of links. But no name can
depend on its own ``not``, also not through other rules (:need:`SEG-SREQ-515`). affirmatrix
refuses such rules before it evaluates them:

.. code-block:: prolog

   left(X) :- node(X, _), not right(X).
   right(X) :- node(X, _), not left(X).

For some graphs, such rules have no answer or several. Without them, the rules have exactly
one answer for every graph.

A rule whose conditions share no variable tries each combination of items. With many items,
that can take very long, or it can need more memory than there is. affirmatrix stops the
evaluation after 120 seconds and refuses the rules (:need:`SEG-SREQ-551`). It also refuses
them if the memory is not sufficient. The message says which of the two it was. In
:cmd:`proof verify`, the check ``rebuilt-evidence`` is then not judged. No option changes the
limit. The memory has no limit of its own, so the limits of the system apply.

When affirmatrix refuses
------------------------

The message names the file, the line if there is one, and the reason. The exit status is 2.
affirmatrix never uses the starter rules in place of a file that it refuses, or for a case
that names no rules.

:cmd:`proof generate` also refuses rules that the last commit of the case does not hold with
the same bytes (:need:`SEG-SREQ-518`). :cmd:`proof check` judges with them and prints a note
(:need:`SEG-SREQ-519`). Both also do this if only the last commit names a file of rules, and
the configuration does not name it now. A case without affirmations can be a folder of
another repository. Then the last commit of this repository counts. affirmatrix ignores the
replacements of ``git replace``, because nobody has committed such content.

If git converts line ends in the case, the bytes can differ
without a change of yours. The same is true for ``ident`` and for a filter in
``.gitattributes``. Store the file with the bytes that you commit, and do not use these
attributes for it.

A project can accept a strong link to an item that is absent from the graph.
:cmd:`proof check` then shows the verdict of the rules, but :cmd:`proof generate` makes no
package and names the link (:need:`SEG-SREQ-533`). A package cannot record the content of an
item that does not exist.

In the package
--------------

A package holds the bytes of both files, ``core.lp`` and ``verdict.lp``. Its manifest claims
for each one whether it came from affirmatrix or from the case. :cmd:`proof verify` judges
with the ``verdict.lp`` in the package, whatever rules the reader has. It compares
``core.lp`` and does not run it. For each file it says whose rules the content equals
(:need:`SEG-SREQ-528`).

If the content of ``verdict.lp`` equals the rules of the affirmatrix that verifies, all
checks for these rules run, whatever the manifest claims.
