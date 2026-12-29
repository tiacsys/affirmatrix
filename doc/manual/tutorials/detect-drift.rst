Detecting drift
===============

.. admonition:: Prerequisites

   - The affirmed, committed case of :doc:`affirm-an-edge`: nine links, all active.

An affirmation is true for the content that the person saw. When the content changes,
somebody has to look again. This page changes the project twice, and shows how
affirmatrix finds the links to review.

The limit goes down
-------------------

A requirements engineer decides that 90 °C is too hot. The script brings the project
into its second state. It makes the commit and the new documentation build:

.. code-block:: console

   $ python3 ../affirmatrix/examples/water-heater/workspace.py . 2-limit-lowered
   . is in state 2-limit-lowered; the project is at c0dea208f9cde2382d92f8cdc66124a6ab3ba072
   $ git -C water-heater show --format=%s HEAD
   2-limit-lowered

   diff --git a/doc/requirements.rst b/doc/requirements.rst
   index 2a7f49e..ada28ad 100644
   --- a/doc/requirements.rst
   +++ b/doc/requirements.rst
   @@ -15,7 +15,7 @@ Requirements
       :id: WH-REQ-1
       :refines: WH-NEED-1

   -   While the water is hotter than 90 °C, the heater shall be off.
   +   While the water is hotter than 85 °C, the heater shall be off.

    .. requirement:: The heater is off without a valid temperature
       :id: WH-REQ-2

Only one number in one requirement changed. Ask what this touches:

.. code-block:: console

   $ affirmatrix graph status
   WH-REQ-1 --[Refines]--> WH-NEED-1 (doublyOutdated)
   WH-REQ-2 --[Refines]--> WH-NEED-1 (active)
   WH-REQ-3 --[Refines]--> WH-NEED-2 (active)
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (directlyOutdated)
   IMPL-heater_is_on --[Implements]--> WH-REQ-3 (active)
   IMPL-temperature_is_valid --[Implements]--> WH-REQ-2 (active)
   TC_OFF_ABOVE_LIMIT --[Verifies]--> WH-REQ-1 (directlyOutdated)
   TC_OFF_WITHOUT_TEMPERATURE --[Verifies]--> WH-REQ-2 (active)
   TC_ON_WHEN_COLD --[Verifies]--> WH-REQ-3 (active)
   evidence: 0 at the current revision, 0 at another revision, 0 dangling
   no location for the verification run test-run: its results are left out
   $ echo $?
   1

Six links did not move. The other three have an end in the changed requirement:

- ``directlyOutdated``: an end of the link has other content than the affirmed one.
  Somebody has to look at it.
- ``doublyOutdated``: the same, and a link below is not active either.

Bring the change into the case and commit it. This affirms nothing:

.. code-block:: console

   $ affirmatrix case sync
   synced case with case/affirmatrix.yaml and case/affirmatrix.local.yaml
     items: 0 new, 1 changed, 0 removed (10 in the case)
     links: 0 new, 0 removed, 3 with a new state (9 in the case)
     3 links need an affirmation. To list them:
       affirmatrix edge show --needs-affirmation
   $ git -C case add -A
   $ git -C case commit -q -m "Read the lowered limit into the case"

Review what changed
-------------------

First look where the three links are. The option ``--tree`` shows them under the need to
which they lead:

.. code-block:: console

   $ affirmatrix edge show --tree --needs-affirmation
   WH-NEED-1 The water does not boil over
   └── WH-REQ-1 The heater is off above the limit (doublyOutdated, changed: WH-REQ-1)
       ├── IMPL-heater_is_on heater_is_on Implements (directlyOutdated, changed: WH-REQ-1)
       └── TC_OFF_ABOVE_LIMIT The heater is off at 91 °C Verifies (directlyOutdated, changed: WH-REQ-1)
   3 links, 3 need an affirmation

Each line is one link, from its own item to the item above it. All three links wait for the
same reason: ``WH-REQ-1`` changed. The other need and its links are not in this tree,
because nothing waits there. Begin with the item that changed: the reason for all three
links is there.

With ``-v`` in place of ``--tree``, you see the change itself. The options ``--from`` and
``--to`` select one link by its two items. Without them, you see all three:

.. code-block:: console

   $ affirmatrix edge show --needs-affirmation -v
   IMPL-heater_is_on: 1 link needs an affirmation (--from IMPL-heater_is_on)
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (directlyOutdated) [needs re-affirmation]
     affirmed, as software maintainer: The code does what the requirements say.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the code"
       signature: none
     from apiHash: 87f3…f1eb → 87f3…f1eb (matching)
     from bodyHash: fc70…d2db → fc70…d2db (matching)
     to contentHash: a458…9550 → 7672…8c0d (differing)
     from: unchanged since revision 7da908e00bce41dbce47e65995e864d57d9281b9
     to: changed since revision 7da908e00bce41dbce47e65995e864d57d9281b9
       --- doc/requirements.rst (7da908e00bce)
       +++ doc/requirements.rst (now)
       @@ -15,7 +15,7 @@
           :id: WH-REQ-1
           :refines: WH-NEED-1

       -   While the water is hotter than 90 °C, the heater shall be off.
       +   While the water is hotter than 85 °C, the heater shall be off.

        .. requirement:: The heater is off without a valid temperature
           :id: WH-REQ-2

   WH-REQ-1: 1 link needs an affirmation (--from WH-REQ-1)
   WH-REQ-1 --[Refines]--> WH-NEED-1 (doublyOutdated) [needs re-affirmation]
     affirmed, as requirements engineer: Each requirement serves its need.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the refinements"
       signature: none
     from contentHash: a458…9550 → 7672…8c0d (differing)
     to contentHash: 3b13…5e16 → 3b13…5e16 (matching)
     from: changed since revision 7da908e00bce41dbce47e65995e864d57d9281b9
       same differences as above: doc/requirements.rst
     to: unchanged since revision 7da908e00bce41dbce47e65995e864d57d9281b9

   TC_OFF_ABOVE_LIMIT: 1 link needs an affirmation (--from TC_OFF_ABOVE_LIMIT)
   TC_OFF_ABOVE_LIMIT --[Verifies]--> WH-REQ-1 (directlyOutdated) [needs re-affirmation]
     affirmed, as test engineer: Each test checks its requirement.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the tests"
       signature: none
     from implHash: 27d7…dd53 → 27d7…dd53 (matching)
     from specHash: 5bf6…599e → 5bf6…599e (matching)
     to contentHash: a458…9550 → 7672…8c0d (differing)
     from: unchanged since revision 7da908e00bce41dbce47e65995e864d57d9281b9
     to: changed since revision 7da908e00bce41dbce47e65995e864d57d9281b9
       same differences as above: doc/requirements.rst

For each end, affirmatrix says whether it changed since the affirmation, and shows the
difference. It takes the old text from the history of the project. It shows the same
difference only once.

Start with the requirement and its need. A lower limit still keeps the water from
boiling over, so the requirements engineer affirms the link again:

.. code-block:: console

   $ affirmatrix edge affirm --from WH-REQ-1 --role "requirements engineer" \
       --reason "85 degrees also keeps the water from boiling over."
   affirmed: WH-REQ-1 -> WH-NEED-1 (Refines)
   act: acts/dfca708b145607f1bb8578a82ea54e0fca773b4200d838074f94e4efab0e2295.jsonld
   $ git -C case add -A
   $ git -C case commit -q -m "Affirm the lowered limit"

Now the code. Its end of the link did not change, and that is the problem:

.. code-block:: console

   $ affirmatrix node show IMPL-heater_is_on
   node IMPL-heater_is_on (Implementation)
   hash apiHash: matching
     recorded: 87f3…f1eb
     current: 87f3…f1eb
     extracted from: 7da908e00bce41dbce47e65995e864d57d9281b9
     recorded in: water-heater, include/heater.h, lines 11 to 12
     checkout: water-heater at c0dea208f9cde2382d92f8cdc66124a6ab3ba072
     worktree: clean
     content:
       /** Whether the heater is on, for the measured and the set temperature. */
       bool heater_is_on(int celsius, int set_celsius);
   hash bodyHash: matching
     recorded: fc70…d2db
     current: fc70…d2db
     extracted from: 7da908e00bce41dbce47e65995e864d57d9281b9
     recorded in: water-heater, src/heater.c, lines 8 to 16
     checkout: water-heater at c0dea208f9cde2382d92f8cdc66124a6ab3ba072
     worktree: clean
     content:
       bool heater_is_on(int celsius, int set_celsius)
       {
           const int limit = 90;

           if (!temperature_is_valid(celsius) || celsius > limit) {
                   return false;
           }
           return celsius < set_celsius;
       }

The code still says 90. The software maintainer does **not** affirm this link. The code
has to follow first.

Look at the test too. It measures at 91 °C, and that is above both limits. So the test
passes before and after the change. **No test run finds this mistake. Only the review of
the link does.**

The code follows
----------------

The software maintainer corrects the function, and the test engineer lets the test
measure at 86 °C. This is the third state:

.. code-block:: console

   $ python3 ../affirmatrix/examples/water-heater/workspace.py . 3-code-follows
   . is in state 3-code-follows; the project is at ef6c8f74b7f7288ba05506ecbef898474fbca8f8
   $ affirmatrix case sync
   synced case with case/affirmatrix.yaml and case/affirmatrix.local.yaml
     items: 0 new, 2 changed, 0 removed (10 in the case)
     links: 0 new, 0 removed, 2 with a new state (9 in the case)
     3 links need an affirmation. To list them:
       affirmatrix edge show --needs-affirmation
   $ affirmatrix graph status
   WH-REQ-1 --[Refines]--> WH-NEED-1 (transitivelySuspect)
   WH-REQ-2 --[Refines]--> WH-NEED-1 (active)
   WH-REQ-3 --[Refines]--> WH-NEED-2 (transitivelySuspect)
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (directlyOutdated)
   IMPL-heater_is_on --[Implements]--> WH-REQ-3 (directlyOutdated)
   IMPL-temperature_is_valid --[Implements]--> WH-REQ-2 (active)
   TC_OFF_ABOVE_LIMIT --[Verifies]--> WH-REQ-1 (directlyOutdated)
   TC_OFF_WITHOUT_TEMPERATURE --[Verifies]--> WH-REQ-2 (active)
   TC_ON_WHEN_COLD --[Verifies]--> WH-REQ-3 (active)
   evidence: 0 at the current revision, 0 at another revision, 0 dangling
   no location for the verification run test-run: its results are left out

There is one link more to review than you might expect. The function also implements
``WH-REQ-3``, "the heater warms cold water". The function changed, so somebody has to
make sure that this is still true.

Two links are ``transitivelySuspect``. Their own ends did not change, but they rest on
the links that wait. You do not affirm them. The tree shows them on the way to the links
that wait:

.. code-block:: console

   $ affirmatrix edge show --tree --needs-affirmation
   WH-NEED-1 The water does not boil over
   └── WH-REQ-1 The heater is off above the limit (transitivelySuspect)
       ├── IMPL-heater_is_on heater_is_on Implements (directlyOutdated, changed: IMPL-heater_is_on, WH-REQ-1)
       └── TC_OFF_ABOVE_LIMIT The heater is off at 86 °C Verifies (directlyOutdated, changed: TC_OFF_ABOVE_LIMIT, WH-REQ-1)
   WH-NEED-2 The water is warm
   └── WH-REQ-3 The heater warms cold water (transitivelySuspect)
       └── IMPL-heater_is_on heater_is_on Implements (directlyOutdated, changed: IMPL-heater_is_on)
   5 links, 3 need an affirmation

In a terminal, the lines of the links that wait for nothing are dim. In a larger case, an
item can stand under several items. Its branch is then written out one time, and its other
lines end with "(see above)": look for the same identifier further up.

Review the function. The difference and both requirements are in one report:

.. code-block:: console

   $ affirmatrix edge show --needs-affirmation --from IMPL-heater_is_on -v
   IMPL-heater_is_on: 2 links need an affirmation (--from IMPL-heater_is_on)
   IMPL-heater_is_on --[Implements]--> WH-REQ-1 (directlyOutdated) [needs re-affirmation]
     affirmed, as software maintainer: The code does what the requirements say.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the code"
       signature: none
     from apiHash: 87f3…f1eb → 87f3…f1eb (matching)
     from bodyHash: fc70…d2db → a071…a54b (differing)
     to contentHash: a458…9550 → 7672…8c0d (differing)
     from: changed since revision 7da908e00bce41dbce47e65995e864d57d9281b9
       --- src/heater.c (7da908e00bce)
       +++ src/heater.c (now)
       @@ -7,7 +7,7 @@

        bool heater_is_on(int celsius, int set_celsius)
        {
       -   const int limit = 90;
       +   const int limit = 85;

           if (!temperature_is_valid(celsius) || celsius > limit) {
                   return false;
     to: changed since revision 7da908e00bce41dbce47e65995e864d57d9281b9
       --- doc/requirements.rst (7da908e00bce)
       +++ doc/requirements.rst (now)
       @@ -15,7 +15,7 @@
           :id: WH-REQ-1
           :refines: WH-NEED-1

       -   While the water is hotter than 90 °C, the heater shall be off.
       +   While the water is hotter than 85 °C, the heater shall be off.

        .. requirement:: The heater is off without a valid temperature
           :id: WH-REQ-2
   IMPL-heater_is_on --[Implements]--> WH-REQ-3 (directlyOutdated) [needs re-affirmation]
     affirmed, as software maintainer: The code does what the requirements say.
     recorded in the case history as: <your name> <your e-mail>, authored <date>
       commit <commit> "Affirm the code"
       signature: none
     from apiHash: 87f3…f1eb → 87f3…f1eb (matching)
     from bodyHash: fc70…d2db → a071…a54b (differing)
     to contentHash: ebe9…d148 → ebe9…d148 (matching)
     from: changed since revision 7da908e00bce41dbce47e65995e864d57d9281b9
       same differences as above: src/heater.c
     to: unchanged since revision 7da908e00bce41dbce47e65995e864d57d9281b9

Then affirm the code and the test, with one commit each:

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -q -m "Read the changed code into the case"
   $ affirmatrix edge affirm --from IMPL-heater_is_on --role "software maintainer" \
       --reason "The function has the new limit, and still warms cold water."
   affirmed: IMPL-heater_is_on -> WH-REQ-1 (Implements)
   affirmed: IMPL-heater_is_on -> WH-REQ-3 (Implements)
   act: acts/ea7e8cad85884e260f23490e3479039410a0ad6ad745ff514512ed596360ef9c.jsonld
   $ git -C case add -A
   $ git -C case commit -q -m "Affirm the changed code"
   $ affirmatrix edge affirm --from TC_OFF_ABOVE_LIMIT --role "test engineer" \
       --reason "86 degrees is just above the new limit."
   affirmed: TC_OFF_ABOVE_LIMIT -> WH-REQ-1 (Verifies)
   act: acts/fdd1998faa691d616725805be712ba3605dcb67ed7a385ff2d50e6d25b6601e2.jsonld
   $ git -C case add -A
   $ git -C case commit -q -m "Affirm the changed test"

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

All links are active again. The two suspect links are too, and nobody touched them.
affirmatrix does not store this state. It calculates it at every call.

A link that goes away
---------------------

A link can also vanish, when somebody removes a function or the comment that names the
requirement. :cmd:`graph status` then says ``vanished from the current stream``, and
whether the link was affirmed. If it was, the exit status is 1
(:need:`SEG-SREQ-138`). The next :cmd:`case sync` removes the record, and the act that
affirmed it stays in the case.

What affirmatrix does not see
-----------------------------

affirmatrix compares the declaration and the body of a function that names a
requirement. It does not see a change in a function that this one calls, or in a
``#define`` outside of it. If all links are active, every recorded text is still the
one that somebody affirmed. It does not mean that the behaviour is the same. The page
:doc:`../explanation/architecture/guarantee-boundary` draws the line exactly.

Next: :doc:`seal-and-prove` makes something that you can give to a person who does not
trust you.
