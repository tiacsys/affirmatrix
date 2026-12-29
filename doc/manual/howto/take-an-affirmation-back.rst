Take an affirmation back
========================

You affirmed a link, and now you find that the affirmation is wrong. If you have not
committed it, remove the file of the act and the changes with git. If other people can have
the commit already, withdraw the affirmation.

Withdraw
--------

Name the link and say what is wrong:

.. code-block:: console

   $ affirmatrix edge withdraw --kind Implements --from IMPL-heater_is_on --to WH-REQ-3 --role "software maintainer" --reason "The function also switches the heater on when the room is warm."
   withdrawn: IMPL-heater_is_on -> WH-REQ-3 (Implements)
   act: acts/37c51f23….jsonld
   $ git -C case add --all
   $ git -C case commit -m "Withdraw the affirmation of the heater function"

As with an affirmation, the commit makes the withdrawal count, and its author is the person
who withdrew. The reason cannot be empty.

The options that select links are the ones of :cmd:`edge affirm`. A wide selection
withdraws every affirmation in it, so look at the output before you commit.

What happens to the link
------------------------

The link is ``pending`` again, and :cmd:`affirmatrix edge show --needs-affirmation` lists it.
With ``--tree`` you also see which needs it leads to.
Links that depend on it are ``transitivelySuspect``. They need no new review: they are active
again when this link is.

Nothing is deleted. :cmd:`affirmatrix edge show` prints the old affirmation, who withdrew
it, and the reason:

.. code-block:: text

   IMPL-heater_is_on --[Implements]--> WH-REQ-3 (pending) [needs affirmation]
     affirmed, as software maintainer: The code does what the requirements say.
     recorded in the case history as: <name> <e-mail>, authored <date>
       commit <id> "Affirm the code"
       signature: none
     withdrawn, as software maintainer: The function also switches the heater on when the room is warm.
       recorded in the case history as: <name> <e-mail>, authored <date>
         commit <id> "Withdraw the affirmation of the heater function"
         signature: none

Correct the code or the requirement, and affirm the link again.

Proofs that you made before
---------------------------

A proof is not changed by a withdrawal. :cmd:`affirmatrix proof verify --affirmations`
compares it with the case as it is now. It then reports the link as withdrawn. Tell the
people who have the proof, or make a new one.
