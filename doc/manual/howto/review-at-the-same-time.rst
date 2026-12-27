Review at the same time as other people
=======================================

Several people can affirm links of one case at the same time, each in their own copy. The
affirmations of a case form one chain: each one names the one before it. So the second
person puts their affirmations behind the published ones before they publish.

Before you start
----------------

- Affirm your links and commit in your copy of the case, as always
  (:doc:`../tutorials/affirm-an-edge`).
- Commit every change. Git does not rebase a folder with open changes.

Put your affirmations behind the published ones
-----------------------------------------------

In the folder of the case:

.. code-block:: console

   $ git fetch
   $ git rebase '@{upstream}' --exec 'affirmatrix case rechain --case . && git add --all && git commit --amend --no-edit'
   $ git push

Git takes each of your commits and puts it on top of the published ones. After each commit
it runs :cmd:`affirmatrix case rechain`. This command changes one thing in your
affirmations: the name of the affirmation before them. The names of the files change with
it. What you affirmed, your role and your reason stay the same.

Check the result before you push, if you want to:

.. code-block:: console

   $ affirmatrix case check
   $ git log --format='%h  %an, %aI  (put into the chain by %cn, %cI)' -- acts

If git reports a conflict in ``nodes`` or ``edges``
----------------------------------------------------

This happens when both of you ran :cmd:`affirmatrix case sync`, each with another state
of the project. The files in ``nodes`` and ``edges`` hold what was read from the project.
A sync writes them again, so you can take the published ones. In a rebase, git calls them
``--ours``:

.. code-block:: console

   $ git checkout --ours nodes edges
   $ git add nodes edges
   $ git rebase --continue

After the rebase, bring your sources to the state that the case has to describe, run
:cmd:`affirmatrix case sync` and commit. :cmd:`affirmatrix graph status` then shows
whether an affirmation is outdated because of the change of the other person.

Who affirmed, and when
----------------------

The rebase keeps the author of your commit and the author date. They say who affirmed, and
when. The committer and the commit date say who put the affirmation into the chain, and
when. :cmd:`affirmatrix edge show` prints both.

A rebase removes the signature of a commit. If your project signs commits, add ``-S`` to
``git commit --amend``.

If you see a message about two acts
-----------------------------------

A case can hold two affirmations that name the same one before them, for example after a
``git merge``. affirmatrix then refuses the case, names both, and prints the line above.
Undo the merge if you have not published it, and use the rebase.

.. warning::

   Rebase only commits that you have not published. :cmd:`case rechain` does not
   change an affirmation in a commit that a remote-tracking branch contains. It
   cannot see that someone took a commit directly from your copy.

Publish your affirmations before you make a proof. A proof names the last affirmation of the
chain, and a rebase gives your affirmations new names.

If both of you affirmed the same link, there is no conflict. The later affirmation in the
chain counts.
