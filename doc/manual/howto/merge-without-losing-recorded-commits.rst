Merge without losing recorded commits
=====================================

An act of affirmation and a node record name the commit that held the content.
:cmd:`edge show` reads that commit to show what has changed since the
affirmation. A squash or a rebase replaces the commit by a new one. The case
then names a commit that your main branch does not contain. Git can delete it
later, and then nobody can see any more what was affirmed.

The affirmation itself stays valid, because it is bound to the content and not
to the commit.

Safe ways to merge: a fast-forward; a merge commit. Both keep the recorded
commits.

Not safe after the case has recorded a commit of the branch: squash, rebase,
amend. On GitHub, these are "Squash and merge" and "Rebase and merge".

If your project squashes: do not sync or affirm on the branch. Merge first.
Then sync and affirm on the main branch.

This page is about the repositories with your content. The case is a repository of its
own, and there a rebase before you publish is the normal way to review at the same time
(:doc:`review-at-the-same-time`).

If it has already happened: put a tag on the old end of the branch and push
it. The tag keeps the commits:

.. code-block:: console

   $ git tag case-keep/<branch> <old commit>
   $ git push origin case-keep/<branch>

A new sync does not help: a record keeps its commit as long as the content is
the same.
