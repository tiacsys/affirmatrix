Satisfaction Evaluator
======================

The satisfaction evaluator answers one question about every requirement in
the graph: is it satisfied? Its requirements give the two rules that answer it
— one for a requirement nothing refines, one for a requirement something
refines — together with the properties that make the answer worth having. It
reads the whole graph rather than a scope, it repeats, and it changes
nothing.

The rules are a program that a person can read, not a part of the Python code
(ADR-0021). The entry point ``satisfied`` is the name under which the program
gives its answer for a requirement.

The rules belong to the project, as a file in its case. *The starter rules* are the
rules in the file of the installed package (:need:`SEG-SREQ-498`). A new case gets
a copy of them (:need:`SEG-SREQ-584`), and affirmatrix judges no case with its own
file. A requirement that starts with "Where the starter rules apply" describes a
case with an unchanged copy. After a change, the rules can give another answer.

A skipped outcome is the runner's statement that the test did not run under
one configuration. It adds no evidence and takes none away. A specification
that every run skipped has no evidence, so its leaf is not satisfied.

.. sreq:: Leaf satisfaction rule
   :id: SEG-SREQ-006
   :refines: SEG-SYS-002, SEG-UN-084

   Where the starter rules apply, the satisfaction evaluator shall
   report a leaf requirement as satisfied when, and only when, it carries at
   least one active verifies edge, at least one active implements edge, and
   every test specification named by a verifies edge — whatever that edge's
   own state — has at least one confirming outcome whose result is not
   skipped, and every confirming outcome whose result is not skipped either
   passed or is excused by a waiver.

.. sreq:: Non-leaf satisfaction rule
   :id: SEG-SREQ-007
   :refines: SEG-SYS-002

   Where the starter rules apply, the satisfaction evaluator shall
   report a non-leaf requirement as satisfied when, and only when, every
   requirement refining it is satisfied and every verifies or implements edge
   it carries is active, regardless of whether the outcomes of the
   specifications those edges name have passed.

.. sreq:: Satisfaction is evaluated over the whole graph
   :id: SEG-SREQ-008
   :refines: SEG-SYS-002

   The satisfaction evaluator shall determine satisfaction from the whole
   graph, never from a subset of it.

.. sreq:: Verdicts repeat
   :id: SEG-SREQ-009
   :refines: SEG-SYS-002

   The satisfaction evaluator shall produce the same verdict for the same
   graph on every evaluation.

.. sreq:: Evaluation leaves the graph unchanged
   :id: SEG-SREQ-010
   :refines: SEG-SYS-002

   The satisfaction evaluator shall leave the graph unchanged when evaluating
   it.

.. sreq:: An outcome without a witnessed implementation is not a confirming outcome
   :id: SEG-SREQ-355
   :refines: SEG-SYS-002, SEG-UN-084

   Where the starter rules apply, the satisfaction evaluator shall
   count a test outcome as a confirming outcome of a test specification only
   when the outcome has a Confirms edge to that specification and a Witnesses
   edge to an implementation.

.. sreq:: The rules of satisfaction are in one file of the package
   :id: SEG-SREQ-498
   :refines: SEG-SYS-002, SEG-UN-102

   The satisfaction evaluator shall hold the rules that decide satisfaction in
   one file of the installed package, in the form in which it evaluates them.

.. sreq:: The entry point satisfied gives the satisfied requirements
   :id: SEG-SREQ-499
   :refines: SEG-SYS-002

   The satisfaction evaluator shall report a requirement as satisfied when,
   and only when, the rules that it evaluates derive the entry point
   ``satisfied`` for that requirement.

.. sreq:: Satisfaction of a deep refinement tree
   :id: SEG-SREQ-500
   :refines: SEG-SYS-002

   The satisfaction evaluator shall determine the satisfaction of every
   requirement in a graph with up to 5,000 levels of refinement.

The rules of a project
----------------------

A project can replace the starter rules with its own. The satisfaction
evaluator checks all rules before it evaluates them, and the starter rules
obey the same limits. A check reads the program. It does not judge whether the
rules are good: rules that never block are accepted, and an assessor has to read
them.

The inputs and the entry points are described in the file of the starter
rules. Their names can still change, until a project can declare its own
types.

The file cannot hold a sign that makes its text look different from what it is, also
not in a comment. These are:

* the control signs, except the tab and the end of a line,
* the invisible signs for the format, such as a change of the direction,
* the signs that Unicode calls *default ignorable*, and the empty Braille pattern
  (U+2800),
* each space other than the usual one (U+0020), and the separators for lines and
  paragraphs.

Rules can hold only this:

* Comments that start with ``%`` and end with the line. A comment on several lines
  (``%*``) is refused, because a reader can take a rule in it for a real one.
* Texts in quotation marks on one line. In a text, ``\"`` stands for a quotation mark
  and ``\\`` for a backslash. Every other use of a backslash is refused.
* Rules with one *head* and any number of conditions. A rule without a condition
  is a fact.
* In a head: a name with its arguments. An argument is a variable, a text in
  quotation marks, a whole number without a sign or the constant ``scope``. The item of
  ``blocks`` and ``note`` can also be ``link(From, Type, To)`` with such arguments.
  The reason of ``blocks`` and ``note`` is always a text in quotation marks with at
  least one visible sign, so a reader finds every possible reason in the file.
* In a condition: a name with its arguments, with or without ``not`` before it, or
  a comparison of two arguments. The arguments are the same as in a head, and
  ``_`` is allowed too.
* Variables only where each one also stands in a condition of the same rule that
  has a name and no ``not``.
* A variable only if it stands at least two times in its rule. If a value does not
  matter, ``_`` stands in its place. A variable that stands one time is most often a
  spelling error.

The names ``satisfied``, ``blocks`` and ``note`` are the entry points. A rule for one
of them with another number of arguments is refused, because nothing would read it.
The names ``blocks`` and ``note`` can stand only in a head. There is no
calculation, no interval and no function other than ``link``, so no rule can make
a value that another rule then uses to make the next one. That is why each
program ends. It can still take longer than anybody can wait, so there is also a
limit of time (:need:`SEG-SREQ-551`).

A spelling error must not change a verdict without a message. So a name needs a
definition and a use, and a text that stands for a type, a state or a result must be
a known one. The known ones are the kinds of nodes and edges of
:need:`SEG-SREQ-029`, the states that the suspect detector reports
(:doc:`suspect-detector`), and the closed set of results of
:need:`SEG-SREQ-183`.

.. sreq:: What the language of the rules does not hold is refused
   :id: SEG-SREQ-511
   :refines: SEG-SYS-016, SEG-UN-106

   If the rules that it is given hold a construct outside the language of the
   rules, then the satisfaction evaluator shall refuse the rules before it
   evaluates them, naming the file, the line and the construct.

.. sreq:: Rules without a required entry point are refused
   :id: SEG-SREQ-512
   :refines: SEG-SYS-016, SEG-UN-106

   If the rules that it is given hold no rule for the entry point
   ``satisfied`` with one argument or no rule for the entry point ``blocks``
   with two arguments, then the satisfaction evaluator shall refuse the rules,
   naming each entry point that is missing.

.. sreq:: Rules that define an input are refused
   :id: SEG-SREQ-513
   :refines: SEG-SYS-016, SEG-UN-106

   If a rule that it is given has the name of an input in its head, then the
   satisfaction evaluator shall refuse the rules, naming the file, the line
   and the input.

.. sreq:: A name that nothing defines is refused
   :id: SEG-SREQ-514
   :refines: SEG-SYS-016, SEG-UN-106

   If a condition of a rule that it is given uses a name that, with the same
   number of arguments, is neither an input nor in the head of a rule, then
   the satisfaction evaluator shall refuse the rules, naming the file, the
   line and the name.

.. sreq:: A name that no entry point needs is refused
   :id: SEG-SREQ-552
   :refines: SEG-SYS-016, SEG-UN-106

   If a rule that it is given defines a name on which no entry point depends,
   directly or through other rules, then the satisfaction evaluator shall refuse
   the rules, naming the file, the line and the name.

.. sreq:: An unknown type, state or result is refused
   :id: SEG-SREQ-553
   :refines: SEG-SYS-016, SEG-UN-106

   If the rules that it is given match a value, directly or through other rules,
   with the type, the state or the result that an input gives, and the value is not
   a known one of this sort, then the satisfaction evaluator shall refuse the
   rules, naming the file, the line and the value.

.. note::

   Most rules do not read an input directly. In the starter rules, an
   example is ``strong("Refines")``: a condition elsewhere compares this value with
   the type of an edge. A spelling error here must be found too.

.. sreq:: Rules that depend on their own negation are refused
   :id: SEG-SREQ-515
   :refines: SEG-SYS-016, SEG-UN-106

   If a name in the rules that it is given depends, directly or through other
   rules, on the negation of itself, then the satisfaction evaluator shall
   refuse the rules, naming the file, the line and the name.

.. note::

   Such rules can have no answer or several answers, and it depends on the graph
   which one it is. Rules without such a circle have exactly one answer for every
   graph.

.. sreq:: Rules that take too long are refused
   :id: SEG-SREQ-551
   :refines: SEG-SYS-016, SEG-UN-106

   If the evaluation of rules that are not the starter rules of the running
   affirmatrix does not end within 120 seconds or within the available memory, then the
   satisfaction evaluator shall stop it and refuse the rules, naming which of the
   two was not sufficient.
