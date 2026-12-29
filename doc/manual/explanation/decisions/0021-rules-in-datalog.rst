0021. The verdict is a program of rules
=======================================

Status
------

Proposed, 2026-12-28. When it is accepted, the seam that the page of the package gate
describes becomes the interface to a verdict model.

Context
-------

The rules that say when a requirement is satisfied and what blocks a proof are Python code.
They use the names of the built-in types, and so do the gate, the proof scope and the proof
package. A project cannot read its rules in one place, and it cannot change them.

These rules are also our own. They fit a project with requirements, code and tests. Another
project can have other items and another idea of what counts as evidence. affirmatrix should
prescribe as little of this as possible.

The rules decide whether a proof is valid. So they must always end, always give the same
answer, and a person must be able to check them.

Decision
--------

**Two layers.** The lower layer answers what the state of the graph is: did the content
change since the affirmation, and what does this make suspect further along the links? The
upper layer answers what this means: what is satisfied, what counts as evidence, what blocks
a proof. The lower layer is part of affirmatrix and is the same for every project. The upper
layer is a **verdict model**, and it belongs to the project.

.. list-table::
   :header-rows: 1

   * - Part
     - Where
     - Can a project change it?
   * - Hashes, and the comparison of current with affirmed content
     - Python code
     - no
   * - Suspicion along the links
     - rules, ``core.lp``
     - no
   * - Satisfaction, evidence, and what blocks a proof
     - rules, ``verdict.lp`` in the case
     - yes

The rules of today become the **starter rules**. affirmatrix ships them, and a new case gets
a copy. They have no special role. That a suspect link blocks a proof is also a rule of this model: the state is a fact,
and the consequence is a judgement.

**Each case holds its model as a file**, and ``affirmatrix.yaml`` names it. The file is
committed with the case, so everybody who judges the case uses the same rules.
:cmd:`case init` writes the first version, a copy of the starter rules, and no command
changes the file later.

**affirmatrix has no model to fall back to.** If a case names no rules, the proof commands
refuse. With a fallback, an upgrade of affirmatrix could change the verdict on a case
without a change in the case, and a reader of the case would not find the rules that judged
it. There is one exception: a package of an earlier version holds no rules, and
:cmd:`proof verify` judges it with the starter rules.

**The rules are stratified Datalog, and clingo evaluates them.** Stratified means that no
rule depends on its own negation. Such a program has exactly one result. It ends, but some
programs need too much time or memory. So affirmatrix evaluates the rules of a project in a
process of its own, and stops it after 120 seconds.

**The entry points have fixed names**, as ``main()`` has in C:

.. list-table::
   :header-rows: 1

   * - Name
     - Required
     - Meaning
   * - ``satisfied(Item)``
     - yes
     - shown for each item
   * - ``blocks(Item, Reason)``
     - yes
     - the proof is refused as long as one exists
   * - ``note(Item, Reason)``
     - no
     - shown to the reader, and never blocks

affirmatrix gives a model the nodes, the links with their state, the test results, the
waivers, the revision and the date. The date is an input, so that the
same inputs always give the same answer.

**A model is checked before it runs.** The language is a closed list, and everything else is
refused. It is also refused in each of these cases:

- A required entry point has no rule. clingo accepts such a program and finds nothing that
  blocks, so the proof would be granted.
- A rule defines a name that belongs to the inputs. A model could otherwise claim that a
  link is active.
- The program holds a script. clingo can run Python code inside a program.
- A rule depends on its own negation. Such a program can work for one case and fail for the
  next.
- A name, a variable, a type, a state or a result is misspelled. clingo accepts it, and the
  rule never applies or applies to too much. A variable that stands only one time in its rule
  counts as misspelled.
- The text looks different from what it says, for example because of a hidden sign.

**The check for cycles runs before the rules.** The graph builder refuses a cycle in the
refinements, as before. The rules alone do not find it: a cycle of two requirements can give
one answer in which both are satisfied.

**A proof records the exact rules** that judged it, ``core.lp`` and ``verdict.lp``. A model
that never blocks is possible, and affirmatrix does not forbid it. An assessor sees the
rules and judges them together with the result.

**One new read.** A proof must not rest on rules that nobody has committed. So the proof
commands also read the configuration and the file of rules from the last commit of the case,
and compare them with the working tree. This extends ADR-0010 by one read, after those of
ADR-0015 and ADR-0017 to ADR-0020. The rules of ADR-0010 apply: the adapter reads and never
writes, and the library runs no git.

**The code of today stays in the tests as a cross-check**, as long as the types are fixed.
Every test graph and the case of this project are judged both ways, and the answers must be
equal.

Consequences
------------

- clingo becomes a dependency at run time, and it is part of what a user must trust for a
  verdict. It is compiled code of about 7 MB under the MIT licence, with packages for
  Python 3.12 to 3.14 on Linux, macOS and Windows.
- The way to calculate a hash does not change. The requirements that describe the model of
  affirmatrix now say so, and the links to these requirements need a new affirmation.
- The rules come in four steps: satisfaction, the gate, suspicion, and then the model of a
  project. The first three steps keep the behaviour.
- Until projects can declare their own types, the names of the inputs can still change. The
  manual says so, and a project that writes its own model must expect to adapt it.
- The rule that failed is also the reason. A command can later say why a requirement is not
  satisfied.
- The adapter has nine reads. A tenth is a new decision.
- Speed is no concern. The rules of satisfaction in the package judge a graph of 162,500
  nodes and 200,000 links in about 5 seconds. The process then has a peak of 411 MB of
  memory, and 198 MB of this is there before the rules run.

- A case that exists already needs the file before its next proof. :cmd:`case init` writes it.
- An improvement of the starter rules does not reach a case by itself. The project compares
  the two files and decides.

Alternatives considered
-----------------------

**A model in the package for a case that names none.** This was the first version of this
decision. A project would not have to do anything, but its verdict would then depend on the
version of affirmatrix, and not only on the case.

**Rules in Python.** Such rules can run for ever, read files or give different answers. An
assessor would have to check a program, not a list of rules.

**Soufflé or Nemo.** Both evaluate Datalog and suit larger graphs. Soufflé is a separate
program that a user must install, and clingo installs with affirmatrix. The rules would
move to another engine with few changes.

**An evaluator of our own.** This avoids the dependency. It would be new code at the most
critical place, and clingo is used and tested widely.

**A fixed part of the gate**, for example that a failed test without a waiver always blocks.
This is our policy and not true for every graph.

**Own types first, and the rules later.** A type would then need a key that says which
built-in type it acts as. With the rules first, one more rule says the same.
