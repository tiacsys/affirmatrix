Judge a case with your own rules
================================

affirmatrix comes with rules that say which requirement is satisfied, what blocks a proof
and what is only a note. A project can replace them with rules of its own. This page adds
one rule to the water-heater example: each requirement needs two tests. For the language
and the inputs, see :doc:`../reference/project-rules`.

Before you start
----------------

- You have a case that you can prove. The commands below continue the last tutorial,
  :doc:`../tutorials/verify-a-proof`.
- Its schema copies are up to date. If the case comes from an older release, run
  :cmd:`case refresh` first (:doc:`upgrade-an-existing-case`).

1. Copy the rules of affirmatrix
--------------------------------

Do not start with an empty file. Your rules replace *all* rules of ``verdict.lp``, so a
rule that you leave out is a check that nobody makes. This command finds the file in the
installed package and copies it into the case. ``python`` must be the Python of the
installation, as in an active virtual environment:

.. code-block:: console

   $ mkdir case/rules
   $ cp "$(python -c 'import importlib.resources as r; print(r.files("affirmatrix.satisfaction") / "verdict.lp")')" case/rules/verdict.lp

If you installed affirmatrix with pipx, its Python has another place. Use this one in the
command instead of ``python``:

.. code-block:: sh

   "$(pipx environment --value PIPX_LOCAL_VENVS)/affirmatrix/bin/python"

The comments in the file explain each rule. Read them before you change something.

2. Name the file in the configuration
-------------------------------------

The key ``verdict-rules`` of ``case/affirmatrix.yaml`` names the file. The path starts at
the folder of the case:

.. code-block:: console

   $ echo 'verdict-rules: rules/verdict.lp' >> case/affirmatrix.yaml
   $ affirmatrix proof check --scope WH-NEED-1 --input test-run=runs/3-code-follows
   note: the last commit of the case does not name case/rules/verdict.lp as the file of its rules; proof generate needs committed rules
   blocked: False

The copy still has the content of the original, so the answer is the same as before. The
note reminds you that the rules are not committed. Step 5 does that.

3. Add your rule
----------------

Each requirement of the water heater has one test. The project wants two for each
requirement that nothing refines, for example one for the usual case and one at the
limit. Add these lines at the end of the file:

.. code-block:: console

   $ cat >> case/rules/verdict.lp <<'END'
   >
   > % Each leaf needs two different tests with an active link.
   > two_tests(Item) :-
   >     present_link(One, "Verifies", Item, "active"),
   >     present_link(Other, "Verifies", Item, "active"), One != Other.
   > blocks(Item, "the requirement has fewer than two tests") :-
   >     leaf(Item), not two_tests(Item).
   > END

``leaf`` and ``present_link`` are names that the copied rules define. The text after the
item is the reason. You choose it, and the report shows it as you wrote it:

.. code-block:: console

   $ affirmatrix proof check --scope WH-NEED-1 --input test-run=runs/3-code-follows
   note: the last commit of the case does not name case/rules/verdict.lp as the file of its rules; proof generate needs committed rules
   blocked: True
     warning: the requirement has fewer than two tests (WH-REQ-1)
     warning: the requirement has fewer than two tests (WH-REQ-2)

4. Decide what blocks
---------------------

The rule works, and the project has no second test yet. It decides to show the finding
and not to block. ``note`` in place of ``blocks`` does this:

.. code-block:: console

   $ sed -i 's/^blocks(Item, "the requirement has fewer/note(Item, "the requirement has fewer/' case/rules/verdict.lp
   $ affirmatrix proof check --scope WH-NEED-1 --input test-run=runs/3-code-follows
   note: the last commit of the case does not name case/rules/verdict.lp as the file of its rules; proof generate needs committed rules
   blocked: False
     info: the requirement has fewer than two tests (WH-REQ-1)
     info: the requirement has fewer than two tests (WH-REQ-2)

If you delete a rule, also delete the helper rules that nothing needs any more. For example,
``discarded`` is needed only by the note about incomplete evidence. affirmatrix refuses a
name that no rule for ``satisfied``, ``blocks`` or ``note`` needs, because such a name is
often a spelling error. The message names it.

To see which rules a case uses, run :cmd:`config show`:

.. code-block:: console

   $ affirmatrix config show
   …
   rules: rules/verdict.lp

If affirmatrix refuses the file, the message names the file, the line and the reason. A
refused file never gives an answer, and affirmatrix does not use its own rules instead.

5. Commit the rules
-------------------

:cmd:`proof check` also works with rules that you are still writing. A proof does not:

.. code-block:: console

   $ affirmatrix proof generate --scope WH-NEED-1 --input test-run=runs/3-code-follows
   the last commit of the case does not name case/rules/verdict.lp as the file of its rules; commit the case before you make a proof
   $ echo $?
   2

Rules decide what a proof says, so let another person review the change. Then commit the
rules and the configuration together:

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -q -m "Show each requirement with fewer than two tests"

6. Make the proof
-----------------

.. code-block:: console

   $ affirmatrix proof generate --scope WH-NEED-1 --input test-run=runs/3-code-follows
   snapshot: <snapshot>
   …
   $ affirmatrix proof show <snapshot>
   …
   rules:
     core.lp: affirmatrix
     verdict.lp: case
   design edges not active: 0
   findings: 2
     info: the requirement has fewer than two tests (WH-REQ-1)
     info: the requirement has fewer than two tests (WH-REQ-2)
   …

The package holds a copy of both files of rules, and it says whose they are. ``core.lp``
decides the state of each link. It always comes from affirmatrix, and a project cannot
replace it. The verifier judges again with the rules in the package:

.. code-block:: console

   $ affirmatrix proof verify <snapshot> --input docs-build=generated --input test-run=runs/3-code-follows
   …
     rebuilt-evidence  passed      the outcomes and findings rebuilt from the run bundles equal the recorded ones
   …
     core.lp           equals the rules of affirmatrix
     verdict.lp        equals the rules of the case

What an assessor asks
---------------------

A pass of :cmd:`proof verify` says that the rules in the package lead to the findings in
the package. It does not say that the rules are good. Rules that never block anything are
legal, and affirmatrix accepts them. So an assessor looks at the rules themselves:

- **Whose rules are these?** :cmd:`proof show` repeats what the package claims. The last two
  lines of :cmd:`proof verify` compare the content, so read those.
- **Are they the rules of the proof?** The design root does not cover the rules. Ask for
  the run bundles: with them, the check ``snapshot-id`` covers the rules too.
- **What is different?** Compare ``verdict.lp`` of the package with the file of the
  affirmatrix release that the project started from. Ask for the reason of each
  difference.
- **What is missing?** A finding shows only if a rule gives it. Look for each rule with
  ``blocks`` that the project removed, that has more conditions, or that is now a ``note``.
- **Which links are not active?** Rules of a project can accept a link that nobody affirmed,
  or whose ends changed. :cmd:`proof show` lists each design edge that is not active, and
  the check ``unblocked`` of :cmd:`proof verify` names them. Ask why the project accepts
  each one.
- **Is it still satisfied?** Look for changes of the rules for ``satisfied``, and of the
  rules that they use.
- **Who decided this, and when?** The history of the case shows each change of the rules:
  ``git -C case log -p -- rules/verdict.lp``.

Go back to the rules of affirmatrix
-----------------------------------

Remove the key ``verdict-rules`` and commit the case. As long as the last commit still names
your file, :cmd:`proof generate` refuses and :cmd:`proof check` prints a note.

When you upgrade affirmatrix
----------------------------

A new release can change its own ``verdict.lp``. Your copy does not change with it.
Compare the two files after an upgrade, and take over what you want. If the release also
changed the schemas, :cmd:`proof generate` refuses until you refresh the copies in the
case (:doc:`upgrade-an-existing-case`).
