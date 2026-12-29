Affirming an edge
=================

.. admonition:: Prerequisites

   - The committed graph of :doc:`build-the-graph`: nine links, all pending.

To *affirm* a link means: I looked at both ends, and I say that they belong
together. affirmatrix prepares everything for this statement, but a person makes it.
In a real project, three people share the work. Here you take all three roles:
requirements engineer, software maintainer and test engineer.

See what waits
--------------

.. code-block:: console

   $ affirmatrix edge show --needs-affirmation --below WH-NEED-1
   IMPL-heater_is_on: 1 link needs an affirmation (--below WH-NEED-1 --from IMPL-heater_is_on)
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (pending) [needs affirmation]

   IMPL-temperature_is_valid: 1 link needs an affirmation (--below WH-NEED-1 --from IMPL-temperature_is_valid)
   IMPL-temperature_is_valid --[Implements]--> WH-REQ-2 (pending) [needs affirmation]

   WH-REQ-1: 1 link needs an affirmation (--below WH-NEED-1 --from WH-REQ-1)
   WH-REQ-1 --[Refines]--> WH-NEED-1 (pending) [needs affirmation]

   WH-REQ-2: 1 link needs an affirmation (--below WH-NEED-1 --from WH-REQ-2)
   WH-REQ-2 --[Refines]--> WH-NEED-1 (pending) [needs affirmation]

   TC_OFF_ABOVE_LIMIT: 1 link needs an affirmation (--below WH-NEED-1 --from TC_OFF_ABOVE_LIMIT)
   TC_OFF_ABOVE_LIMIT --[Verifies]--> WH-REQ-1 (pending) [needs affirmation]

   TC_OFF_WITHOUT_TEMPERATURE: 1 link needs an affirmation (--below WH-NEED-1 --from TC_OFF_WITHOUT_TEMPERATURE)
   TC_OFF_WITHOUT_TEMPERATURE --[Verifies]--> WH-REQ-2 (pending) [needs affirmation]

``--below`` selects everything below one need. ``--kind``, ``--from`` and ``--to``
select by the kind of link and by its ends. You can combine them.

Review a link
-------------

Take the link from the code to the first requirement. With ``-v``, affirmatrix shows
both ends:

.. code-block:: console

   $ affirmatrix edge show --kind Implements --to WH-REQ-1 -v
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (pending) [needs affirmation]
     from: IMPL-heater_is_on, not affirmed on this link
       [apiHash]
       /** Whether the heater is on, for the measured and the set temperature. */
       bool heater_is_on(int celsius, int set_celsius);
       [bodyHash]
       bool heater_is_on(int celsius, int set_celsius)
       {
           const int limit = 90;

           if (!temperature_is_valid(celsius) || celsius > limit) {
                   return false;
           }
           return celsius < set_celsius;
       }
     to: WH-REQ-1, not affirmed on this link
       title: The heater is off above the limit
       content: While the water is hotter than 90 °C, the heater shall be off.
       refines: WH-NEED-1

Read them side by side. The requirement says that the heater is off above 90 °C. The
function returns ``false`` if the temperature is above ``limit``, and ``limit`` is 90.
They belong together. This look is the work that no tool can do for you.

Affirm the refinements
----------------------

You are the requirements engineer first. Look at the three requirements and their
needs in the same way, with ``--kind Refines -v``. Then affirm them:

.. code-block:: console

   $ affirmatrix edge affirm --kind Refines --role "requirements engineer" \
       --reason "Each requirement serves its need."
   affirmed: WH-REQ-1 -> WH-NEED-1 (Refines)
   affirmed: WH-REQ-2 -> WH-NEED-1 (Refines)
   affirmed: WH-REQ-3 -> WH-NEED-2 (Refines)
   act: acts/e4a372ec5c64008c661a53ec14c94393a9552402403bdcf42f9ba757b6654b97.jsonld

A role and a reason are always necessary. The role has to be one of the roles in the
configuration. A good reason tells the next reader what you looked at.

This was one *act*: one role, one reason, three links. It is one file:

.. code-block:: console

   $ cat case/acts/*.jsonld
   {
     "@context": "../context.jsonld",
     "seg:affirmations": [
       {
         "seg:affirmedAt": {
           "seg:fromRevision": "7da908e00bce41dbce47e65995e864d57d9281b9",
           "seg:toRevision": "7da908e00bce41dbce47e65995e864d57d9281b9"
         },
       …
     ],
     "seg:affirmingRole": "requirements engineer",
     "seg:reason": "Each requirement serves its need.",
     "type": "seg:Act"
   }

For each link, the file holds the hash of both texts and the place where they stand.
The name of the file is the SHA-256 of its content. The next act will name this one,
so the acts form a chain, and nobody can change or remove one without a trace.

The commit is the affirmation
-----------------------------

The file does not say who you are. That is the job of the commit:

.. code-block:: console

   $ affirmatrix edge show --kind Refines --from WH-REQ-1
   WH-REQ-1 --[Refines]--> WH-NEED-1 (transitivelySuspect)
     affirmed, as requirements engineer: Each requirement serves its need.
     recorded in the case history: not committed
     from contentHash: a458…9550 → a458…9550 (matching)
     to contentHash: 3b13…5e16 → 3b13…5e16 (matching)
   $ git -C case add -A
   $ git -C case commit -q -m "Affirm the refinements"
   $ affirmatrix edge show --kind Refines --from WH-REQ-1
   WH-REQ-1 --[Refines]--> WH-NEED-1 (transitivelySuspect)
     affirmed, as requirements engineer: Each requirement serves its need.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the refinements"
       signature: none
     from contentHash: a458…9550 → a458…9550 (matching)
     to contentHash: 3b13…5e16 → 3b13…5e16 (matching)

Before the commit, the file was a draft. Now affirmatrix names the author of the
commit as the person who affirmed, and the date. If your project signs its commits,
the signature stands there too.

If an agent helped you to prepare the review, say so in the message of the commit,
with a line such as ``Assisted-by: Claude Code (analysis of the links)``. The author
of the commit is still the person who affirmed
(:doc:`ADR-0009 <../explanation/decisions/0009-store-as-repository>`).

Why the link is still not active
--------------------------------

The state is ``transitivelySuspect``. You affirmed the link, but it rests on links
that nobody has affirmed: the code and the test of ``WH-REQ-1``. A need is not met
because somebody wrote a good requirement. It is met when the code and the test
follow. The state goes away by itself when the links below are affirmed.

Affirm the code and the tests
-----------------------------

Now you are the software maintainer, and then the test engineer. Review the links
with :cmd:`edge show --kind Implements -v` and
:cmd:`edge show --kind Verifies -v`. Each role gets a commit of its own:

.. code-block:: console

   $ affirmatrix edge affirm --kind Implements --role "software maintainer" \
       --reason "The code does what the requirements say."
   affirmed: IMPL-heater_is_on -> WH-REQ-1 (Implements)
   affirmed: IMPL-heater_is_on -> WH-REQ-3 (Implements)
   affirmed: IMPL-temperature_is_valid -> WH-REQ-2 (Implements)
   act: acts/ed7a568c513feb135022dd3f435df27b137fa16bb861a677888ce0eaf41076fc.jsonld
   $ git -C case add -A
   $ git -C case commit -q -m "Affirm the code"
   $ affirmatrix edge affirm --kind Verifies --role "test engineer" \
       --reason "Each test checks its requirement."
   affirmed: TC_OFF_ABOVE_LIMIT -> WH-REQ-1 (Verifies)
   affirmed: TC_OFF_WITHOUT_TEMPERATURE -> WH-REQ-2 (Verifies)
   affirmed: TC_ON_WHEN_COLD -> WH-REQ-3 (Verifies)
   act: acts/eebe1b80031577341ab66273d9da74d9ddc7bb42a6c84ffe3bdcc9e5d9aa04c7.jsonld
   $ git -C case add -A
   $ git -C case commit -q -m "Affirm the tests"

In a real project, these are three people with three clones of the case. See
:doc:`../howto/review-at-the-same-time`.

See the result
--------------

.. code-block:: console

   $ affirmatrix graph status
   WH-REQ-1 --[Refines]--> WH-NEED-1 (active)
   WH-REQ-2 --[Refines]--> WH-NEED-1 (active)
   WH-REQ-3 --[Refines]--> WH-NEED-2 (active)
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (active)
   IMPL-heater_is_on --[Implements]--> WH-REQ-3 (active)
   IMPL-temperature_is_valid --[Implements]--> WH-REQ-2 (active)
   TC_OFF_ABOVE_LIMIT --[Verifies]--> WH-REQ-1 (active)
   TC_OFF_WITHOUT_TEMPERATURE --[Verifies]--> WH-REQ-2 (active)
   TC_ON_WHEN_COLD --[Verifies]--> WH-REQ-3 (active)
   evidence: 0 at the current revision, 0 at another revision, 0 dangling
   no location for the verification run test-run: its results are left out
   $ echo $?
   0

Every link is ``active``: it is affirmed, both ends still have the affirmed content,
and everything below it is active too. The last two lines are about test results. You
need them for the proof.

What affirmatrix does not affirm
--------------------------------

.. code-block:: console

   $ affirmatrix edge affirm --kind Implements --role "software maintainer" --reason "Again."
   not affirmed: IMPL-heater_is_on -> WH-REQ-1 (Implements) (it is active — nothing to affirm)
   not affirmed: IMPL-heater_is_on -> WH-REQ-3 (Implements) (it is active — nothing to affirm)
   not affirmed: IMPL-temperature_is_valid -> WH-REQ-2 (Implements) (it is active — nothing to affirm)
   $ echo $?
   1

There is nothing to affirm, so affirmatrix writes nothing. It also has no option that
affirms every link, and none that makes the commit. A program that affirms for you
would take away the one thing that the case records: that a person looked.

If you affirmed a link by mistake, see :doc:`../howto/take-an-affirmation-back`.

Next: :doc:`detect-drift` shows what happens when one end changes.
