0018. The command-line adapter reads a file in a working tree to show what changed
==================================================================================

Status
------

Accepted, 2026-12-25. Extends ADR-0010 by one read, after the ones of ADR-0015
and ADR-0017.

Context
-------

ADR-0010 admits a read of the content that was affirmed, so that "a reviewer sees
what an affirmation bound beside what stands today". :cmd:`edge show --verbose`
now shows the line differences between the two (:need:`SEG-SREQ-384`), so it also
needs the file as it stands today. The five reads that are admitted do not
include it. ADR-0017 says that a sixth read is a new decision.

Decision
--------

**The command-line adapter can read a file in the working tree of a configured
repository.** The read has one purpose: to compare the file with its affirmed
version, for display. It runs no git.

The rules of ADR-0010 apply: the adapter reads and never writes, the library reads
no repository, and a read that fails gives one error.

**Never outside the repository.** A path that leads out of the repository is
refused.

**For display only.** What the read gives is never recorded, and it never changes
a state or an exit status (:need:`SEG-SREQ-366`).

Consequences
------------

- The adapter has six reads. A seventh is a new decision.
- The working tree can hold changes that are not committed, and the difference
  shows them.
- The file can differ from the content that the producer hashed, for example when
  an export is older than its source (:need:`SEG-SREQ-386`).
