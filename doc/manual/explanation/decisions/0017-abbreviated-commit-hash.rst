0017. The command-line adapter looks up an abbreviated commit hash
==================================================================

Status
------

Accepted, 2026-12-25. Extends ADR-0010 by one read, after the one of ADR-0015.
Extended by ADR-0018.

Context
-------

A review event holds the full commit hash of each endpoint. An operator can give
that revision to :cmd:`edge affirm`. Git prints short hashes in most places, so
the value at hand is often the first digits only. The tool refused such a value,
and the operator had to find the full hash by hand.

The full hash can come only from the repository. ADR-0010 and ADR-0015 admit four
reads, and neither includes this one. ADR-0015 says that a fifth read is a new
decision.

Decision
--------

**The command-line adapter can look up an abbreviated commit hash.** It reads the
commits whose hashes start with the given digits, in the repository behind the
endpoint's anchor. The record holds the full hash of the one commit found
(:need:`SEG-SREQ-377`).

The rules of ADR-0010 apply: the adapter reads and never writes, the library runs
no git, and a read that fails gives one repository error.

**Digits only, never a name.** ``HEAD`` and a branch name are refused. A name
means another commit after the next commit, and the operator cannot see from the
command which one was recorded.

**No guess.** Digits that identify no commit, or more than one, are refused with
the reason (:need:`SEG-SREQ-379`).

**A full hash is not looked up.** It is recorded as given, also when no repository
can be read (:need:`SEG-SREQ-109`).

Consequences
------------

- The adapter has five reads. A sixth is a new decision.
- The same digits can identify one commit today and two later. The record is not
  affected, because it holds the full hash.
- The look-up does not check that the anchored content is the content at that
  commit. The operator who gives a revision states that, as with a full hash.
