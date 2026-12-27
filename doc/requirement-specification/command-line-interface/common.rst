Common Rules
============

Rules that every verb obeys alike, and the rules that serve several verbs together.

.. sreq:: Only the library decides an outcome
   :id: SEG-SREQ-068
   :refines: SEG-SYS-010

   The command-line interface shall determine every verb's outcome by
   invoking the library alone, performing no judgement of its own beyond
   rendering that outcome.

Outcome vocabulary
------------------

.. sreq:: Every verb reports its outcome through one vocabulary
   :id: SEG-SREQ-095
   :refines: SEG-SYS-010

   The command-line interface shall report every verb's outcome through one
   shared vocabulary of exit status and rendered report, distinguishing a
   positive verdict, a negative verdict, and a request it could not judge.

.. sreq:: Exit status names three classes of outcome
   :id: SEG-SREQ-096
   :refines: SEG-SREQ-095

   The command-line interface shall exit with one of three statuses: 0 for
   the command's positive verdict, 1 for its negative verdict acted on, and
   2 when it could not judge the request at all.

.. sreq:: A refusal is rendered with its report
   :id: SEG-SREQ-097
   :refines: SEG-SREQ-095, SEG-UN-086

   If a verb's outcome is a refusal, then the command-line interface shall
   render to the operator the report the library returned with that
   refusal.

.. sreq:: Machine-readable output mirrors the report
   :id: SEG-SREQ-098
   :refines: SEG-SREQ-095, SEG-UN-087

   The command-line interface shall offer, for every read-only verb, a
   machine-readable rendering that structures the same report its
   human-readable rendering presents.

.. sreq:: A refused store read is a request it could not judge
   :id: SEG-SREQ-211
   :refines: SEG-SREQ-095, SEG-UN-086

   If the affirmation store refuses a read for a verb other than :cmd:`case
   check`, then the command-line interface shall render that refusal and
   exit with status 2, a request it could not judge.

.. sreq:: A refused run bundle cannot be judged
   :id: SEG-SREQ-231
   :refines: SEG-SREQ-095, SEG-UN-081, SEG-UN-086

   If the outcome extractor refuses a run, then the command-line interface
   shall exit with status 2, a request it could not judge, and report no
   verdict.

Edge selection
--------------

.. sreq:: An edge selection is built from one grammar
   :id: SEG-SREQ-099
   :refines: SEG-SYS-010, SEG-UN-047, SEG-UN-053, SEG-UN-064, SEG-UN-071, SEG-UN-073

   The command-line interface shall address every edge selection — for show,
   affirm, withdraw, and remove alike — through one grammar of narrowing
   fields, rather than a distinct address form per verb.

.. sreq:: An edge selector narrows uniformly
   :id: SEG-SREQ-100
   :refines: SEG-SREQ-099

   The command-line interface shall narrow an edge selection by any
   combination of kind, either endpoint, and subtree, each restricting the
   set the others admit.

A selection by subtree takes only the edges inside the subtree. The subtree
of a requirement is that requirement and every requirement that refines it.
The edge from the named requirement to its own parent is not selected. An
edge that leaves the subtree is reached with ``--from`` and ``--to``.

.. sreq:: The subtree of a requirement
   :id: SEG-SREQ-345
   :refines: SEG-SREQ-100, SEG-UN-021, SEG-UN-052, SEG-UN-075

   The command-line interface shall take the subtree of a requirement as
   that requirement and every requirement that refines it, directly or
   through other requirements, and no other node.

.. sreq:: A Refines edge is in a subtree when both ends are
   :id: SEG-SREQ-346
   :refines: SEG-SREQ-100, SEG-UN-052

   When an edge selection narrows by subtree, the command-line interface
   shall admit a Refines edge when, and only when, both of its endpoints
   lie in the subtree.

.. sreq:: A Verifies or Implements edge is in a subtree by its requirement
   :id: SEG-SREQ-347
   :refines: SEG-SREQ-100, SEG-UN-075, SEG-UN-076

   When an edge selection narrows by subtree, the command-line interface
   shall admit a Verifies edge or an Implements edge when, and only
   when, the requirement that edge names lies in the subtree.

.. sreq:: A subtree selection admits only Refines, Verifies and Implements edges
   :id: SEG-SREQ-371
   :refines: SEG-SREQ-100, SEG-UN-052, SEG-UN-075

   When an edge selection narrows by subtree, the command-line interface
   shall admit no edge of a kind other than Refines, Verifies and
   Implements.

.. sreq:: A subtree of a node that is not a requirement admits no edge
   :id: SEG-SREQ-372
   :refines: SEG-SREQ-100, SEG-UN-052

   When an edge selection narrows by subtree and the identifier it names
   is not that of a requirement of the graph, the command-line interface
   shall admit no edge.

.. sreq:: Kind and both endpoints together address at most one edge
   :id: SEG-SREQ-101
   :refines: SEG-SREQ-099

   While an edge selection narrows by kind and by both its source and its
   target, the command-line interface shall select at most one edge.

.. sreq:: A selector's fields are never one joined token
   :id: SEG-SREQ-102
   :refines: SEG-SREQ-099

   The command-line interface shall accept an edge selector's kind, source,
   and target as separate values, never as one combined token.

.. sreq:: A selector matching nothing cannot be judged
   :id: SEG-SREQ-103
   :refines: SEG-SREQ-099, SEG-UN-086

   If an edge selector matches no edge, then the command-line interface
   shall exit with status 2, a request it could not judge.

Judgement inputs
----------------

The configuration of the case declares the inputs, and its local layer gives
their locations. The option ``--input NAME=PATH`` gives the location of one input
for one command and may be given more than once. A relative path is taken from the
working directory.

.. sreq:: A judgement's inputs are explicit, discovered, or refused
   :id: SEG-SREQ-105
   :refines: SEG-SYS-010, SEG-UN-061, SEG-UN-086

   The command-line interface shall supply every value a judgement depends
   on — an affirmation's role, reason, and source revisions, the package
   gate's implementation revision, the run bundles that supply the test
   evidence, and the current stream a comparison is made
   against — either as an explicit input, as
   a value it discovers under one checked rule, or as a refusal when
   neither is available.

.. sreq:: The operator gives the location of an input at invocation
   :id: SEG-SREQ-413
   :refines: SEG-SREQ-105, SEG-UN-088

   Where an invocation gives the locations of inputs by name, the
   command-line interface shall use those locations for that invocation,
   and refuse an entry that has no name or no path and a name that is
   given twice.

.. sreq:: An input that is needed and has no location cannot be judged
   :id: SEG-SREQ-418
   :refines: SEG-SREQ-105, SEG-UN-010, SEG-UN-089

   If a verb needs an input that has no location, then the command-line
   interface shall exit with status 2, a request it could not judge,
   naming the input and the ways to give its location.

.. sreq:: Anchors name the repository of the text or the code
   :id: SEG-SREQ-420
   :refines: SEG-SREQ-105, SEG-UN-002

   The command-line interface shall resolve the anchors and paths of the
   records read from a documentation build against the repository that
   holds their text or their code.

.. sreq:: The implementation revision is given, or discovered from a clean repository
   :id: SEG-SREQ-112
   :refines: SEG-SREQ-105, SEG-UN-067

   The command-line interface shall obtain the revision of the repository that
   the verification runs tested for :cmd:`proof check`, :cmd:`proof generate`
   and, where the current stream holds a test outcome, :cmd:`graph status` as
   given when given, and otherwise by discovery, refused when the repository's
   content differs from its committed content, an untracked file included,
   naming the differing paths.

For :cmd:`edge affirm`, a full commit hash given with ``--revision`` is neither
discovered nor checked against a repository. So an unreadable content repository
does not stop :cmd:`edge affirm` when a full hash is given. An abbreviated hash
is resolved in the repository, so that repository must be readable. The rules
for extraction revisions apply to the node records it writes.

.. sreq:: The tested repository that cannot be read is named
   :id: SEG-SREQ-367
   :refines: SEG-SREQ-208, SEG-UN-010, SEG-UN-024

   If :cmd:`proof check`, :cmd:`proof generate` or, where the current stream
   holds a test outcome, :cmd:`graph status` needs the implementation revision
   and the tested repository cannot be read, then the command-line interface
   shall report that it cannot be read, naming the repository and giving the
   reason.

.. sreq:: Runs of more than one repository cannot be judged together
   :id: SEG-SREQ-421
   :refines: SEG-SREQ-208

   If the verification runs of one invocation tested more than one
   repository, then the command-line interface shall exit with status 2,
   a request it could not judge, naming the repositories.

.. sreq:: A comparison needs a current stream or a locator
   :id: SEG-SREQ-142
   :refines: SEG-SREQ-105

   If a verb that derives from, or compares, both record sources is
   given no current stream and the configuration holds no locator, then
   the command-line interface shall exit with status 2, a request it
   could not judge.

.. sreq:: No obtainable revision cannot be judged
   :id: SEG-SREQ-208
   :refines: SEG-SREQ-105

   If the command-line interface can obtain no implementation revision for
   :cmd:`proof check`, :cmd:`proof generate` or, where the current stream
   holds a test outcome, :cmd:`graph status`, then it shall write nothing
   and exit with status 2, a request it could not judge.

.. sreq:: A requirement from two exports is refused
   :id: SEG-SREQ-443
   :refines: SEG-SREQ-105, SEG-UN-045

   If two locators of requirements supply a requirement with the same
   identifier, then the command-line interface shall exit with status 2, a
   request it could not judge, naming every such identifier and the two
   exports.

.. sreq:: A link can lead to a requirement of another document
   :id: SEG-SREQ-444
   :refines: SEG-SREQ-105, SEG-SYS-001

   Where the configuration has more than one locator of requirements, the
   command-line interface shall build one current stream from all of them,
   so that a parent link resolves to a requirement that any of them
   supplies.

.. sreq:: The verbs that judge evidence build it from the declared runs
   :id: SEG-SREQ-229
   :refines: SEG-SYS-013, SEG-UN-082

   Where the configuration has locators of test outcomes and no current stream
   is given, the command-line interface shall include the test evidence of
   exactly those verification runs that have a location in the current stream of
   :cmd:`graph status`, :cmd:`proof check` and :cmd:`proof generate`.

.. sreq:: A proof leaves out no declared run
   :id: SEG-SREQ-419
   :refines: SEG-SREQ-229, SEG-UN-082, SEG-UN-010

   If a verification run that a locator of test outcomes names has no location
   and no current stream is given, then the command-line interface shall have
   :cmd:`proof check` and :cmd:`proof generate` exit with status 2, a request it
   could not judge, naming the run.

.. sreq:: graph status names each run that it leaves out
   :id: SEG-SREQ-422
   :refines: SEG-SREQ-229, SEG-UN-082, SEG-UN-089

   If a verification run that a locator of test outcomes names has no
   location, then the command-line interface shall have :cmd:`graph status`
   name that run and state that its results are left out.

.. sreq:: The other verbs read no verification run
   :id: SEG-SREQ-230
   :refines: SEG-SYS-013, SEG-UN-082

   The command-line interface shall read no verification run in
   :cmd:`case sync`, :cmd:`case check`, :cmd:`graph check`, :cmd:`node show`,
   :cmd:`edge show` and :cmd:`edge affirm`.

.. sreq:: A bundle located twice is read once
   :id: SEG-SREQ-232
   :refines: SEG-SYS-013, SEG-UN-082

   When two verification runs have the same location, the command-line
   interface shall read the run bundle at that location once.

.. sreq:: A located run and a given stream cannot be judged together
   :id: SEG-SREQ-233
   :refines: SEG-SYS-013, SEG-UN-082

   If an invocation of :cmd:`graph status`, :cmd:`proof check` or
   :cmd:`proof generate` gives the location of a verification run and gives a
   current stream, then the command-line interface shall exit with status 2, a
   request it could not judge.

.. sreq:: Runs need a test-case export
   :id: SEG-SREQ-235
   :refines: SEG-SYS-013

   If :cmd:`graph status`, :cmd:`proof check` or :cmd:`proof generate` is to
   read a verification run and the configuration has no locator of test
   specifications, then the command-line interface shall exit with status 2, a
   request it could not judge.

Extraction revisions
--------------------

An *extraction revision* is the revision of a repository at which the content
behind a node record's content hashes was read (ADR-0016). The revision of a
repository *can be discovered* for a node when the repository is configured and
can be read, and holds the committed content at every path the node's content
anchors name in it. A revision the operator gives is an assertion. The command
line never records it as an extraction revision.

The *anchored places* of a node are the repository, the path and the locator of each of
its content hashes, without the lines. So a function that moves inside its file keeps its
record.

.. sreq:: A written node record carries the extraction revisions of its repositories
   :id: SEG-SREQ-306
   :refines: SEG-SYS-007, SEG-UN-005

   When the command-line interface writes a node record whose content hashes
   or anchored places are not those the case holds for that node, or holds
   none, it shall record with the node record, for each repository the node's
   content anchors name whose revision can be discovered, that revision as the
   extraction revision.

.. sreq:: A missing extraction revision is added when the hashes are unchanged
   :id: SEG-SREQ-307
   :refines: SEG-SREQ-306

   When the command-line interface writes a node record whose content hashes
   equal those the case holds for that node, and the case holds no extraction
   revision for a repository the node's content anchors name whose revision can
   be discovered, it shall record that revision as the extraction revision.

.. sreq:: A held extraction revision is kept while the hashes are unchanged
   :id: SEG-SREQ-308
   :refines: SEG-SREQ-306

   When the command-line interface writes a node record whose content hashes
   and anchored places equal those the case holds for that node, it shall
   keep the extraction revision the case holds for each repository the
   node's content anchors name, and keep none for another repository.

.. sreq:: The lines of a node record fit its extraction revision
   :id: SEG-SREQ-453
   :refines: SEG-SREQ-308, SEG-US-023

   When the command-line interface keeps the extraction revision that the
   case holds for a repository, it shall also keep the lines that the case
   holds for the node's content hashes in that repository.

.. sreq:: Missing lines are added with a new extraction revision
   :id: SEG-SREQ-455
   :refines: SEG-SREQ-453

   If the case holds a node record without lines for a content hash, and
   the current anchor of that hash gives lines and the revision of its
   repository can be discovered, then the command-line interface shall
   write the current lines and the discovered revision.

.. sreq:: A stale extraction revision is dropped
   :id: SEG-SREQ-309
   :refines: SEG-SREQ-306

   If a node record's content hashes or anchored places are not those the case
   holds for it, and the revision of a repository its content anchors name cannot
   be discovered,
   then the command-line interface shall write the node record with no
   extraction revision for that repository, and shall not keep the one the case
   holds.

.. sreq:: Records written without an extraction revision are reported
   :id: SEG-SREQ-310
   :refines: SEG-SREQ-306

   When the command-line interface writes node records with no extraction
   revision for a repository because its revision cannot be discovered, it
   shall report each such repository and the number of node records written
   without a revision for it.

.. sreq:: A revision the operator gives is never an extraction revision
   :id: SEG-SREQ-327
   :refines: SEG-SREQ-306

   The command-line interface shall not record a revision the operator gives
   on the command line as an extraction revision.

Draft posture
-------------

.. sreq:: Every write is a draft the operator commits
   :id: SEG-SREQ-114
   :refines: SEG-SYS-010, SEG-UN-031

   The command-line interface shall leave every write it makes short of a
   repository or version-control act, so nothing it does becomes
   irreversible without the operator's own act.

.. sreq:: No write reaches a source repository
   :id: SEG-SREQ-115
   :refines: SEG-SREQ-114

   The command-line interface shall perform no write operation against a
   source repository.

.. sreq:: No version-control write reaches the case
   :id: SEG-SREQ-116
   :refines: SEG-SREQ-114

   The command-line interface shall perform no version-control operation
   against the case that changes the case, its history, its index or its
   working tree.

Repository reads
----------------

A content repository cannot be read when a read of it fails. A read fails when
the version-control system is not on the path, when the repository is absent
or is not a repository, when its objects are missing, when it does not hold
the revision or the path asked for, or when any part of a read made in parts
fails. A repository that is not configured is a different case.

This meaning belongs to reads made through the version-control system. It
differs from the check of the content extractor, which reads files: that
check refuses a repository path that does not exist or is not a directory,
and a directory that holds the files but no history passes it.

The command line reads a content repository, and the history of the case,
by running the version-control system in that repository. The answer must
come from the repository at the path the read is given. It must not come
from a repository that the environment of the operator names.

.. sreq:: A repository read answers from the repository at its path
   :id: SEG-SREQ-332
   :refines: SEG-SYS-010, SEG-UN-044

   The command-line interface shall answer every repository read from the
   repository at the path the read is given, whatever repository the
   environment names.

.. sreq:: A repository read drops the variables that name a repository
   :id: SEG-SREQ-333
   :refines: SEG-SREQ-332

   The command-line interface shall perform every repository read, in a
   content repository and in the repository of the case, with the
   environment variables GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE,
   GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES, GIT_COMMON_DIR
   and GIT_NAMESPACE removed.

.. sreq:: A read of very many paths is made in parts
   :id: SEG-SREQ-334
   :refines: SEG-SREQ-332

   If a repository read names more paths than one call of the
   version-control system accepts, then the command-line interface shall
   perform the read in parts and give the answer that one call would give.

.. sreq:: A part that fails fails the read
   :id: SEG-SREQ-335
   :refines: SEG-SREQ-332

   If any part of a read made in parts fails, then the command-line
   interface shall treat the repository as one that cannot be read.
