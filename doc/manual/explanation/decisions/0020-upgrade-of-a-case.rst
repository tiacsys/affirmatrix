0020. An upgrade writes the history of a case again
===================================================

Status
------

Accepted, 2026-12-27. Extends ADR-0010 by one read, after the ones of ADR-0015,
ADR-0017, ADR-0018 and ADR-0019. Applies the identity rule of ADR-0009.

Context
-------

The format of a case changed. Review events were in one document, and each act now has a
file of its own in a chain (ADR-0009). The affirmed hash moved from the edge record into
the act.

An act holds no person and no date. The commit that adds its file has them: its author
affirmed, and the author date says when. If one person converted the files of an old case
and made one commit, that person would be the author of every affirmation.

Decision
--------

**The upgrade writes every commit of the case again**, in the present format, with the
author, the author date and the message of the old commit. The person who upgrades is the
committer. The message gets one more line, ``Upgraded-from:``, with the old commit.

**The tool writes a file, and the person runs git.** :cmd:`case upgrade` reads the history
and writes a stream for ``git fast-import``. The person makes a new branch from it. So the
rule stays that affirmatrix never writes to a repository. The old branch does not change,
and it is the evidence for the new one: each new commit names the commit it came from.

**An act is a run of review events that one commit added with the same role and the same
reason.** The old format does not hold more about which events belong together.

**The affirmed hash is calculated from the content hashes in the review event.** The hash
rule did not change, so no link needs a new review. For the last commit, the upgrade
compares each calculated hash with the one in the old edge record. A difference is refused.

**What is not clear is refused.** This is a history with a merge, because the old format
gives no order for two lines of review events. It is also a commit that removed a review
event and kept a later one, because the later one would get the author of this commit.

Consequences
------------

- Every commit of the case gets a new identifier. A document outside the case that names
  an old commit still finds it on the old branch, so this branch must stay.
- A signature covers the old commit and cannot move to the new one. It stays on the old
  branch.
- An affirmation from before the upgrade has no line numbers beside its hashes. The link
  gets them with its next affirmation.
- An earlier version named the committer as the person who affirmed. The upgraded case
  names the author. The two differ only if somebody else committed or rebased the work.
- A stored proof does not change, and :cmd:`proof verify` still reads it.
- The adapter has one more read: the commits and the files of the whole history of the
  case, for this command only.

Alternatives considered
-----------------------

**One commit that converts all files, with the person and the date in each act.** The act
would then hold a claim about a person that no commit supports, and the case would have two
places that say who affirmed.

**The tool makes the branch itself.** This is shorter for the person. It would be the only
place where affirmatrix writes to git.

**Read both formats for ever.** Every read of a case would need two ways to find an
affirmation, and an assessor would have to know both.
