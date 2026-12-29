Command line and configuration
================================

The command line is the thin adapter over the three workflows: consistency
(:cmd:`graph check`), suspect detection (:cmd:`graph status`), and evidence
generation (:cmd:`proof check` and :cmd:`proof generate`, and :cmd:`proof show`
and :cmd:`proof verify` for a package that exists), with ``case``, ``node`` and
``edge`` around them so an operator can drive all three on a real case without a
Python script. Every verb's outcome is the library's alone
(:mod:`affirmatrix.cli`); this page states what each verb calls, how an exit
status is decided, the nine repository reads the adapter alone may perform, how a
command finds its inputs, and a few facts an operator needs that the requirement
text does not spell out on its own: the hex-shaped revision, the repository-name
lookup miss, and the two different scopes a cleanliness check can have.

Nineteen commands, one dispatch entry
-------------------------------------

``affirmatrix <noun> <verb>``, parsed and dispatched by
:func:`affirmatrix.cli.main`:

============  ==================  =============================================================
Noun          Verb                Library call
============  ==================  =============================================================
``case``      ``init``            :meth:`~affirmatrix.case.AffirmationStore.initialize`
``case``      ``check``           :meth:`~affirmatrix.case.AffirmationStore.layout`,
                                   :meth:`~affirmatrix.case.AffirmationStore.missing_schemas`,
                                   record counts
``case``      ``sync``            :func:`~affirmatrix.drift.derive`, then the extraction
                                   revisions (``cli/_extraction.py``), then
                                   :meth:`~affirmatrix.case.AffirmationStore.write_records`,
                                   then the removal of held test evidence
``case``      ``refresh``         :meth:`~affirmatrix.case.AffirmationStore.refresh_schemas`
``case``      ``remove``          :meth:`~affirmatrix.case.AffirmationStore.remove_edges`
``case``      ``rechain``         :meth:`~affirmatrix.case.AffirmationStore.rechain`, with the
                                   acts that no published commit holds
``case``      ``upgrade``         :mod:`affirmatrix.case._upgrade`, for each commit of the
                                   history of the case (``cli/_upgrade.py``)
``config``    ``show``            :func:`affirmatrix.config.load`
``config``    ``locate``          :meth:`~affirmatrix.case.AffirmationStore.open_local_layer`
``graph``     ``check``           :func:`affirmatrix.graph.build`
``graph``     ``status``          :func:`~affirmatrix.drift.derive`
``node``      ``show``            :func:`~affirmatrix.drift.compare_node`, then the
                                   checkout reads and the content of the current
                                   stream (``cli/_node.py``)
``edge``      ``show``            :func:`~affirmatrix.drift.compare` against
                                   :meth:`~affirmatrix.case.AffirmationStore.latest_review_events`,
                                   the history of the case
                                   (``cli/_provenance.py``), and with ``-v``
                                   the changes of each end (``cli/_changes.py``)
                                   or, for an edge that is not affirmed, their
                                   current content (``cli/_content.py``). With
                                   ``--tree`` the edges as a tree
                                   (``cli/_tree.py``)
``edge``      ``affirm``          :func:`affirmatrix.affirmation.affirmable` /
                                   :func:`~affirmatrix.affirmation.compose`
``edge``      ``withdraw``        :meth:`~affirmatrix.case.AffirmationStore.withdraw`, over
                                   :meth:`~affirmatrix.case.AffirmationStore.affirmed_edges`
``proof``     ``check``           :func:`affirmatrix.proof.check_readiness`
``proof``     ``generate``        :func:`affirmatrix.proof.assemble` /
                                   :func:`~affirmatrix.proof.persist`
``proof``     ``show``            :func:`affirmatrix.proof.read_package`,
                                   :func:`~affirmatrix.proof.summarize`
``proof``     ``verify``          :func:`affirmatrix.proof.verify`
============  ==================  =============================================================

Every verb but :cmd:`case init`, :cmd:`case check`, :cmd:`case refresh`,
:cmd:`case upgrade`, :cmd:`proof show` and :cmd:`proof verify` needs the
configuration of the case and refuses a case without one (:need:`SEG-SREQ-400`).
A verb that needs the current stream (every one but :cmd:`case init` and the
``config`` verbs) resolves it in one order. Only :cmd:`graph status`,
:cmd:`proof check` and :cmd:`proof generate` read verification runs into it (see
"Test evidence" below).

``--current <path>`` names a store of stand-in records and wins. It serves the
tests of the tool. Otherwise the locators of the configuration
decide: one requirements reader for each locator of requirements, one content
extractor for those of implementations and test specifications, and the
outcome extractor over the runs, chained in that order into one stream
(:func:`affirmatrix.sources.composed.from_config`). A configuration without a
locator names no source, so the command exits 2: it was asked to judge
something with no second stream to compare against.

Each reader anchors its records to one repository, by name and by
repository-relative path. That is the repository that the documentation build
names with ``built-from`` (:need:`SEG-SREQ-420`). A source path that does not lie
under the repository, an unreadable export and a source file that cannot be read
are each a request it could not judge (exit 2). An input that the command needs
and that has no location is the same. The message names the input, and says
where to give the location (:need:`SEG-SREQ-418`). A content extractor that
cannot supply some nodes is the same request, and its message names every such
node, so one run shows every repair to make.

Before a reader opens a documentation build, the adapter compares the commit that
the build names with the current one of its repository
(:mod:`affirmatrix.cli._builds`, :need:`SEG-SREQ-426`). The library reads what the build
says (:mod:`affirmatrix.sources.builds`), and only the adapter asks git. A build that
is not current is refused. With ``--accept-build NAME`` it is used for this one
command, and the configuration then names the commit that its repository is read at:

* The content extractor gets the source files from a function of the adapter, which
  asks git for the file at that commit (:need:`SEG-SREQ-428`).
* The extraction revisions, the revisions of a review event and the differences of
  :cmd:`edge show -v` use that commit in place of the working tree
  (:need:`SEG-SREQ-429`).

Two builds from different commits of one repository are refused, also when they are
accepted (:need:`SEG-SREQ-430`), because a case describes one state of a repository.

The option ``--input NAME=PATH`` gives a location for one command. A new test run
is a new location for the input that the configuration already declares, so it
needs no change to a file that is committed:

.. code-block:: console

   $ affirmatrix graph status --input checks=/path/to/build/bundles/run-2026-09-29

A verification run needs a locator of test specifications, because a result
cannot map to a test specification without the test-case export. The revision of
each outcome is the revision that the run records for the repository that
``tested`` names (for ``tested: source``, the file ``source.sha`` in the bundle).
A locator of implementations is optional. Without it, no Witnesses edge is
supplied.

Test evidence
-------------

Test evidence is not stored in the case. A verb that judges evidence builds it
from the runs that the configuration declares, every time it runs
(:need:`SEG-SREQ-229`, :need:`SEG-SREQ-230`):

* :cmd:`graph status`, :cmd:`proof check` and :cmd:`proof generate` read the runs
  that the locators of test outcomes name. Each run is read and its digest is
  computed, whatever revision it records. Two runs at the same location, also
  through a link, are read once (:need:`SEG-SREQ-232`). A run that is refused (a
  path that is not a directory, a dirty checkout, no name, no run artifact, no
  revision) ends the verb with exit status 2 and no verdict
  (:need:`SEG-SREQ-231`).
* A run without a location is left out by :cmd:`graph status`. The report names
  it in a line of its own, and in the JSON form under ``runsWithoutLocation``
  (:need:`SEG-SREQ-422`). :cmd:`proof check` and :cmd:`proof generate` refuse
  with exit status 2, because the results that are missing could be the failed
  ones (:need:`SEG-SREQ-419`).
* A run given with ``--input`` together with ``--current`` is refused with exit
  status 2: a given stream holds its own evidence (:need:`SEG-SREQ-233`). A run
  with no locator of test specifications in the configuration is refused with
  exit status 2 (:need:`SEG-SREQ-235`).
* All runs name one tested repository. The proof gate judges at one revision, so
  runs of several repositories are refused (:need:`SEG-SREQ-421`).
* :cmd:`case sync`, :cmd:`case check`, :cmd:`graph check`, :cmd:`node show`,
  :cmd:`edge show` and :cmd:`edge affirm` read no run.

The proof verbs always need the implementation revision (:need:`SEG-SREQ-112`).
:cmd:`graph status` needs it only where the current stream holds a test outcome,
and without one it needs neither a revision nor a clean tree. Given as
``--revision`` it is used as it is. Otherwise it is discovered from the
repository that the declared runs tested, which must be clean, an untracked file
included. If
no revision can be obtained, including when git cannot read the configured
repository, the verb exits with status 2 (:need:`SEG-SREQ-208`).

:cmd:`graph status` reports the evidence apart from the strong edges. Its rows
are the strong edges only. After them, the plain form ends with one line,
``evidence: N at the current revision, N at another revision, N dangling``, and
the JSON form has the section ``"evidence": {"current", "stale", "dangling"}``
(:need:`SEG-SREQ-210`). ``current`` and ``stale`` count test outcomes by whether
their revision equals the one obtained; ``dangling`` counts evidence edges
(Confirms, Witnesses, Excuses) that touch an absent node. An outcome at any
revision never turns the verdict negative. A dangling evidence edge does, like a
dangling strong edge (:need:`SEG-SREQ-083`).

Records that have vanished
--------------------------

A record has vanished when the case holds it and the current stream does not.
:cmd:`graph status` lists each vanished strong edge after the derived rows,
without a state (:need:`SEG-SREQ-137`). It says whether the edge was affirmed,
which means that its record holds an edge hash, whatever state the record
names (:need:`SEG-SREQ-381`). The plain line ends with
``vanished from the current stream, was affirmed`` or
``vanished from the current stream, never affirmed``. The JSON row has the
boolean ``affirmed``. An affirmed vanished edge gives exit status 1
(:need:`SEG-SREQ-138`). A never-affirmed one does not change the verdict
(:need:`SEG-SREQ-380`).

What :cmd:`case sync` says it did
---------------------------------

The output of :cmd:`case sync` ends with a summary, after every record that the
sync names as removed (:need:`SEG-SREQ-398`):

.. code-block:: text

   removed: SEG-TS-003 -> SEG-SREQ-032 (Verifies), was affirmed
   synced case-copy with case-copy/affirmatrix.yaml
     items: 0 new, 0 changed, 0 removed (228 in the case)
     links: 0 new, 1 removed, 0 with a new state (278 in the case)
     265 links need an affirmation. To list them:
       affirmatrix --case ./case-copy edge show --needs-affirmation --current ./store-copy

The first line names the configuration files that the command read
(:need:`SEG-SREQ-399`). ``items`` are node records and ``links`` are edge
records (:need:`SEG-SREQ-395`, :need:`SEG-SREQ-396`). A node is changed when a
content hash differs; an anchor or an extraction revision alone does not change
it.

The sync counts from the records that it read before the write and the records
that it writes, so it does not read the case again. Which edge needs an
affirmation is the rule of :func:`~affirmatrix.affirmation.affirmable`, which
:cmd:`edge show --needs-affirmation` also uses. The printed command repeats
``--case``, ``--current`` and ``--input`` as given (:need:`SEG-SREQ-397`). The
code is in ``cli/_sync_summary.py``. A refused sync prints no summary.

:cmd:`case sync` and uncommitted changes
----------------------------------------

A documentation build can say that it was made with uncommitted changes.
:cmd:`case sync` accepts it and prints a warning. The case then holds the file
``uncommitted-builds.json`` with the name of the build (:need:`SEG-SREQ-432`). The
sync writes this file after it has checked the records and before it writes them. It
removes the file after a sync without such a build (:need:`SEG-SREQ-433`). So an
interrupted sync never leaves such records without the mark, and a refused sync
leaves no mark. While the file exists, :cmd:`proof check` and
:cmd:`proof generate` refuse the case (:need:`SEG-SREQ-434`).

A case from builds without uncommitted changes has no such file. So a sync that
changes no record changes no file.

:cmd:`case sync` and vanished records
-------------------------------------

After it has written, :cmd:`case sync` removes every vanished strong edge
(:need:`SEG-SREQ-074`) and every vanished node, waiver nodes excepted
(:need:`SEG-SREQ-382`). No source supplies a waiver node, so its absence says
nothing. It prints one ``removed:`` line for each record, and for a strong
edge the line also says whether the edge was affirmed:

.. code-block:: text

   removed: SEG-TS-003 -> SEG-SREQ-032 (Verifies), was affirmed

It removes edges before nodes. It decides what to remove before it writes
anything, so a refused sync removes nothing. It changes no act
(:need:`SEG-SREQ-383`). So a link that comes back is compared with its last affirmation
(:need:`SEG-SREQ-469`): it is active when both ends are as they were affirmed, and
outdated when an end has changed. A vanished ``Calls`` edge is kept and reported with a
``vanished:`` line.

The write and the removals are not one atomic step. If a run stops between
them, the case holds the new records and some or all of the vanished ones.
The next sync over the same stream removes what is left. It does not name
again what the stopped run removed; the working tree shows that.

:cmd:`edge withdraw` and what it selects from
---------------------------------------------

:cmd:`edge withdraw` takes affirmations back (:need:`SEG-SREQ-479`; see
:doc:`affirmation-store-write-face` for the act). It reads the case and no source
(:need:`SEG-SREQ-483`). So it works when today's documentation build cannot be read. It
selects from the edges that the case holds and from the affirmed edges that a sync has
removed. An affirmation of such an edge would count again when the edge comes back.

A selected edge without an affirmation is listed and does not stop the others. The exit
status is 1 when no selected edge has one. An empty reason is refused
(:need:`SEG-SREQ-480`): the next reviewer has to know what was wrong.

:cmd:`case rechain` and the acts it may change
----------------------------------------------

:cmd:`case rechain` puts acts behind the end of the chain
(:need:`SEG-SREQ-463`; see :doc:`affirmation-store-write-face` for the chain). It
decides from the history of the case which acts may change:

1. The acts that no commit holds. The person has affirmed and not committed.
2. When there are none, the acts that the last commit added. This is the case inside
   ``git rebase --exec``: git has just made that commit again, and the person amends it.

All other acts keep their names, because a later act or a proof can hold them. The
command refuses when the chain has a fork among those (:need:`SEG-SREQ-467`). It also
refuses to change an act of the last commit when a remote-tracking branch contains this
commit. The adapter reads the branches that the last ``git fetch`` left. It asks no other
repository, so it does not see a commit that someone took from this copy.

The command writes files and never runs a git command that writes. The person adds the
files and makes the commit. When the acts already are one chain, it changes nothing
(:need:`SEG-SREQ-468`).

:cmd:`case sync` and test evidence
----------------------------------

:cmd:`case sync` writes the derived stream with all or nothing: if a record of
it does not validate against the case's schema copy, it writes nothing and exits
with status 2 (:need:`SEG-SREQ-212`). It leaves test outcomes and evidence edges
that the stream holds out of what it writes, because the case stores none. After
it has written, it removes every test outcome node and every evidence edge that
the case still holds, and prints one ``removed:`` line for each. The held
records are read, and so checked, before the write, so every refusal comes
before the first removal; an interrupted run is finished by the next sync. A
second sync has nothing to remove. A vanished evidence edge has no line of its
own, because this removal covers it. The case stores no evidence, so a commit of
the implementation repository changes nothing in it.

A refusal of the store to read a case (a record that fails its schema) is exit
status 2, for every verb but :cmd:`case check`, and the JSON form of :cmd:`graph status` then holds an
``error`` entry (:need:`SEG-SREQ-211`).

Showing a node
--------------

:cmd:`node show ID` compares the node record that the case holds with the node
record that the current stream supplies (:need:`SEG-SREQ-313`). The identifier
is the case-local identifier, verbatim. The verb takes ``--current``,
``--input``, ``--json`` and ``-v``. It reads no verification run
(:need:`SEG-SREQ-230`).

The case's record is the node as it stood at the last :cmd:`case sync`. It is
not the node as it stood at an affirmation. A match after a new sync therefore
says nothing about an affirmed link. :cmd:`edge show` answers that question,
with the review event. The verb reads the node records of both sides and builds
no graph. So a hash that only one side holds reaches the report. The graph
builder refuses such a stream. The library call is
:func:`affirmatrix.drift.compare_node`, which gives one result for each hash
name (:need:`SEG-SREQ-312`).

The verb makes four checks, in this order. Each failed check is exit status 2,
with a message that names the cause:

1. The case holds exactly one node with the identifier
   (:need:`SEG-SREQ-322`).
2. A current stream is available: given or configured
   (:need:`SEG-SREQ-142`).
3. The current stream can be read in full (:need:`SEG-SREQ-323`). An error
   that a reader raises while it supplies its records counts as unreadable.
4. The current stream holds the identifier at most once
   (:need:`SEG-SREQ-329`).

After these checks, the hashes alone decide the exit status. It is 0 while
every hash matches. It is 1 while a hash differs or exists on one side only. It is also 1
while the current stream holds no node with the identifier
(:need:`SEG-SREQ-320`, :need:`SEG-SREQ-321`). A repository that differs from its
commit, is not configured or cannot be read never changes it
(:need:`SEG-SREQ-331`).

The report has one block for each hash name that either record carries:

* The status, and the recorded and the current digest. The text shortens a
  digest unless ``-v`` is given. The JSON always gives it in full.
* ``extracted from``: the extraction revision that the case records for the
  repository the recorded anchor names, or ``none recorded``
  (:need:`SEG-SREQ-317`). No other revision stands in its place. A revision from
  a review event is never shown here.
* ``recorded in``: the repository, the file and the lines that the case records for the
  hash (:need:`SEG-SREQ-454`).
* ``checkout``: the repository that the current anchor names, and the revision it
  is at. The line says ``no repository is configured`` when the configuration
  does not map the name (:need:`SEG-SREQ-318`). It says ``cannot be read``, with
  the reason that git gave, when a configured repository fails the reads
  (:need:`SEG-SREQ-331`).
* ``worktree``: ``clean``, or the anchored paths of the node in that repository
  that differ from their commit (:need:`SEG-SREQ-319`). A path that the commit
  does not hold counts as a difference. One read serves each repository, with
  the same function as :cmd:`case sync` (``_extraction.read_repository``).
* The content that the current stream supplies. The text report shows it as
  UTF-8. A hash with no supplied content says ``none supplied``
  (:need:`SEG-SREQ-316`).

A hash that only the case records has no current anchor. Its block says ``no
current content`` and has no ``checkout`` and no ``worktree`` line
(:need:`SEG-SREQ-330`).

The JSON report has the keys ``id``, ``kind`` and ``hashes``. Each entry of
``hashes`` has ``name``, ``status``, ``recorded``, ``current``,
``recordedRevision``, ``recordedSource`` (``repository``, ``path``, ``firstLine``
and ``lastLine``), ``checkout`` (``null`` without a current anchor, else
``repository``, ``configured``, ``revision``, ``dirtyPaths`` and ``error``),
``content`` and ``encoding``. The JSON is lossless (:need:`SEG-SREQ-328`):
``content`` is the text and ``encoding`` is ``utf-8`` when the bytes are valid
UTF-8. Otherwise ``content`` is their base64 form and ``encoding`` is
``base64``. Both are ``null`` when no content exists. A refusal is
``{"error": ...}``.

The content comes from the protocol :class:`~affirmatrix.records.ContentSource`,
which is separate from the record source. The verb asks the current stream for
the bytes of each hash that has a current anchor. A stream that does not meet
the protocol, such as the outcome reader, supplies none. The verb has a cost. It
reads the whole current stream, because it must know that the identifier occurs
once. Then it asks for the bytes of each hash, and the content extractor reads
its source files again for each question.

Showing an edge
---------------

:cmd:`edge show` reports each edge that the selection includes. It compares the
hashes that the last affirmation recorded with the current ones. With ``-v`` it
also shows what changed in each end of an affirmed edge, and the current content
of both ends of an edge that is not affirmed. For every edge that has a
last affirmation, the row also has the role and the reason of that affirmation
(:need:`SEG-SREQ-560`), and says who recorded it and when
(:need:`SEG-SREQ-293`). The state of the edge does not matter: an outdated edge
and a broken edge have them too. An edge that was never affirmed has none.
There is no option for it.

The text report prints ``affirmed, as <role>: <reason>`` directly under the edge line, or
``affirmed, as <role>, without a reason`` (:need:`SEG-SREQ-561`). A person wrote both
texts, so a line end in them must not start a line that looks like one of affirmatrix. Each
further line of a reason has a deeper indentation (:need:`SEG-SREQ-562`), and a control sign
is shown in escaped form (:need:`SEG-SREQ-563`). This does not cover the width of a terminal:
a terminal wraps a long line, and a person can choose the spaces in a reason so that the
wrapped part looks like a line of its own. The exact form is the JSON report. It holds both
texts as the act does, in the keys ``role`` and ``reason``.

With ``--needs-affirmation``, :cmd:`edge show` narrows the selection to the
edges that :cmd:`edge affirm` can affirm (:need:`SEG-SREQ-388`):
:func:`~affirmatrix.affirmation.affirmable` decides, so there is one rule. The
option is not a field of the selection, so no other verb has it. The narrowing
comes before the reads of the review events, the case history and the content,
so nothing is read for an edge that is not shown. When no selected edge is
affirmable, the text says ``no link needs an affirmation``, the JSON has an
empty ``edges``, and the exit status is 0 (:need:`SEG-SREQ-389`). A selector
that matches no edge still gives status 2.

The text form of the narrowed report groups the edges by their source, in the
order of the first edge of each source (:need:`SEG-SREQ-390`). A group starts
with ``<source>: <n> links need an affirmation (<selection>)``. The selection is
the given selector narrowed by ``--from <source>``, with the fields in the order
``--kind``, ``--below``, ``--from``, ``--to``, and each value quoted for a shell.
An empty line separates two groups. The JSON report has no groups.

With ``--tree``, :cmd:`edge show` prints the selection as a tree, one line for each edge
(:need:`SEG-SREQ-570`). ``cli/_tree.py`` calculates the lines apart from their text. It has
these properties:

* A graph can have a very large number of ways from an item to the top. So the branch of an
  item is written out once, and its other lines say "(see above)" (:need:`SEG-SREQ-574`).
  The tree has as many lines as edges and root lines, and one line that counts.
* No function calls itself, so the depth of a graph has no limit from Python
  (:need:`SEG-SREQ-582`). The lines go out one by one, because the space before the lines of
  a deep tree can be many megabytes.
* With ``--needs-affirmation``, the edges on the way to an affirmable edge stay
  (:need:`SEG-SREQ-576`). A walk from the affirmable edges towards the top finds them, in
  the selection only.
* Edges of a cycle can have no root line above them. The first item that no root line leads
  to then gets one, until each edge has a line (:need:`SEG-SREQ-583`).
* The history of the case and the content are not in the tree, so they are not read. The
  review events are read only if an edge is ``directlyOutdated`` or ``doublyOutdated``.

The titles come from the protocol :class:`~affirmatrix.records.TitleSource`, which the
requirements reader and the content extractor meet. They hold the documentation build
already, so a title needs no further read. A source without titles, such as the one of
``--current``, gives a tree with identifiers only, without a message
(:need:`SEG-SREQ-577`). A title or an identifier can hold any sign. Control signs, and signs
that the encoding of the output cannot show, are escaped (:need:`SEG-SREQ-578`). If this
encoding does not have the signs of the tree, the tree uses ASCII characters
(:need:`SEG-SREQ-581`).

The tree has no place for more than one line for each edge, and the JSON report already has
every edge. So ``--tree`` with ``--verbose`` or ``--json`` is refused
(:need:`SEG-SREQ-580`).

The selection ``--below <requirement>`` takes the edges inside the subtree of
that requirement (:need:`SEG-SREQ-345`). The subtree holds the requirement and
every requirement that refines it, directly or through others. A ``Refines``
edge is inside when both of its ends are in the subtree (:need:`SEG-SREQ-346`).
So the edge from the top of the subtree to its own parent is not selected, and
nor is the edge from a member to a second parent outside the subtree. A
``Verifies`` or ``Implements`` edge is inside when the requirement that it names
is in the subtree (:need:`SEG-SREQ-347`), whichever subtree the test
specification or the implementation belongs to. A subtree selects only these
three kinds of edge (:need:`SEG-SREQ-371`). A subtree of a node that is not a
requirement selects nothing, so the request has no match and exits with status 2
(:need:`SEG-SREQ-372`). The other kinds, such as ``Calls``, are reached with
``--kind``, ``--from`` and ``--to``.

With ``-v``, the row of an affirmed edge that is not broken has
``beforeContent`` with one entry for ``from`` and one for ``to``. The state of
the edge does not matter. Only the hashes of the end decide what the entry
says:

* No hash of the end differs: ``unchanged`` is true and ``files`` is empty
  (:need:`SEG-SREQ-385`). Nothing is read. The text form prints one line,
  ``<end>: unchanged since revision <revision>``.
* A hash differs: ``files`` has one item for each pair of files that holds a
  differing hash (:need:`SEG-SREQ-384`). ``before`` is the path of the anchor in
  the review event and ``after`` is the path of the present anchor. A hash that
  only one side holds differs, and its path stands for both. ``diff`` is the
  unified difference of the file at the revision of the event
  (:need:`SEG-SREQ-111`) against the file in the working tree, with three lines
  of context. ``difflib`` of the standard library makes it. The text form prints
  the line ``<end>: changed since revision <revision>`` and then each
  difference, indented. The header lines are ``--- <before> (<revision>)``, with
  the first 12 characters of the revision, and ``+++ <after> (now)``.

Only a line feed ends a line. Bytes that are not valid UTF-8 show as U+FFFD. A
last line without a line end has the marker ``\ No newline at end of file``.
When the two files have no line difference, ``diff`` is empty and the text form
says so (:need:`SEG-SREQ-386`).

A present file is read from the repository that the configuration maps the
present anchor to. A path that leads out of that repository is not read, and
nor is a file that is not a regular file. When a present file cannot be read,
its item has ``diff`` set to null and an ``error`` that names the file and gives
the reason (:need:`SEG-SREQ-387`). The text form prints ``not available:
<path>: <reason>`` in the place of the difference. The other items keep theirs.

When a repository is not configured, or an old file cannot be read, the entry
has ``files`` set to null and an ``error`` that names the repository, as the
anchor names it, and gives the reason (:need:`SEG-SREQ-365`). The text form
prints ``before-content @ <end> (revision <revision>): not available:
<repository>: <reason>``. The exit status does not depend on any of this
(:need:`SEG-SREQ-366`).

The text report prints the same differences of the same files once
(:need:`SEG-SREQ-391`). Two differences are the same when the two files, by
repository and path, and the text without the two header lines are the same. The
header lines name the affirmed revision, which can differ between two edges.
A further end keeps its line ``<end>: changed since revision <revision>``, and
one line refers back: ``same differences as above: <after>``. The JSON report
holds the files of every end.

With ``-v``, the row of an edge that is pending or has no last affirmation, of
any kind, has ``currentContent`` with a list for ``from`` and one for ``to``
(:need:`SEG-SREQ-392`). An edge has no last affirmation when no review event
names it. A pending edge can have one, which a later act has taken back. No row
has both ``beforeContent`` and ``currentContent``. A list has one item
``{name, content, encoding}`` for each named content hash of the endpoint, in
the form of :cmd:`node show`: both verbs use ``cli/_content.py``. ``content``
and ``encoding`` are null when the current stream supplies no content. When the
source cannot read a content, the item also has ``error``, the reason. The list
is empty for an endpoint that the current stream does not hold. The content of a
node is read once, only for an edge that is shown, and only with ``-v``.

The text report prints for each end the line ``<end>: <identifier>, not
affirmed on this link`` and then the content, indented by four spaces. With
several hashes, a line ``[<name>]`` comes before each content. A content that is
a JSON object is laid out by field: ``title``, then ``content``, then the other
fields. A short value stands on the line of its name, a text of several lines
stands below it, and a list of plain values is joined with commas. Every other
content is shown line by line. In the place of a content the text can say ``none
supplied``, ``not available: <reason>``, ``empty (0 bytes)`` or ``not in the
current sources`` (:need:`SEG-SREQ-394`). The content of
one endpoint is printed once in a report (:need:`SEG-SREQ-393`). A further edge
of the endpoint has the line ``same content as above``. Two endpoints with equal
content are both printed. None of this changes the exit status.

A review event holds no person and no time. The history of the case holds them,
because the commit that adds an act is the affirmation (ADR-0009). The
adapter reads that history (ADR-0015) to find the *recording commit*: the
earliest commit that added the file of the act.

The adapter finds the commits for all the edges of a selection at one time:

1. The store gives the last event of each edge and the act that holds it
   (:meth:`~affirmatrix.case.AffirmationStore.latest_review_events`).
2. The adapter runs ``git log --reverse --diff-filter=A --name-only`` over the folder of
   the acts, one time. The recording commit of an act is the first commit in the list
   that added its file. The adapter reads no content of an act from the history.
3. One call of ``git show`` reads the facts of the recording commits. It gets
   these commits only, so a signature check runs for them only.

A merge commit has no list of files, so it is never the recording
commit. The settings of the user do not change the answer: ``--root`` lists
what the first commit added when ``log.showRoot`` is false, and ``--no-follow``
does not follow a renamed file when ``log.follow`` is true. ``--no-renames`` keeps an act
an added file when :cmd:`case rechain` gave it a new name in the same commit.

The number of calls of git does not grow with the number of edges. The time of
the search grows with the number of commits that added an act. The checks of the whole case run once for each command. They
make sure that the case is the top level of a repository and that the history
has a commit. They also read whether the history is shallow. A selection with
no affirmed edge runs no git.

With ``-v``, each old file of a changed end is one ``git show`` for one file at
one revision, and each present file is one read of the working tree. A file that
many edges share is read once. These numbers grow with the number of changed
files of the selection. An unchanged end reads nothing.

The JSON row has the key ``recordedInCaseHistory``. Its value always has the
keys ``status``, ``commit``, ``subject``, ``committer``, ``author``,
``signedOffBy``, ``signature`` and ``shallow``. ``status`` is one of three words:

* ``found``: a commit holds the act. The other keys describe the earliest
  such commit.
* ``notCommitted``: no commit holds the act, or the repository has no commit
  yet. The act is a draft in the working tree (:need:`SEG-SREQ-300`). An
  earlier affirmation of the same edge never stands in for it.
* ``unavailable``: the case is not a repository of its own, or git cannot read
  its history (:need:`SEG-SREQ-301`). A case that lies inside another repository
  counts as not a repository of its own, so the answer never comes from the
  enclosing repository. A case that is a worktree of another repository is its
  own repository. Git is never told where the repository is.

The keys describe the recording commit as the commit records it:

* ``commit`` and ``subject`` are the identifier of the commit and its subject
  line (:need:`SEG-SREQ-299`).
* ``committer`` and ``author`` are objects with ``name``, ``email`` and ``date``.
  The author affirmed the link, at the author date. The committer put the act into the
  chain, at the commit date (:need:`SEG-SREQ-470`). A rebase changes the committer and
  keeps the author. A date is ISO 8601 with the offset, as ``git log
  --format=%cI`` gives it. No mailmap is applied.
* ``signedOffBy`` lists the values of the Signed-off-by lines, as written and in
  order (:need:`SEG-SREQ-296`).
* ``signature`` is the status that git gives for the signature, as a word:
  ``none``, ``good``, ``bad``, ``unknownValidity``, ``expired``, ``revoked`` or
  ``cannotCheck``. An expired signature and an expired key both give ``expired``.
  Git runs the check and the tool runs no cryptography (:need:`SEG-SREQ-297`).
* ``shallow`` is ``true`` while the history is cut short, as in a clone made
  with ``--depth``. The commit that the block names can then be a later commit
  than the one that recorded the act (:need:`SEG-SREQ-302`).

The keys that describe the commit are ``null`` unless the status is
``found``. That includes ``signature`` and ``shallow``, and ``signedOffBy`` is
then an empty list.

When the last affirmation of an edge is withdrawn, the row also has the key
``withdrawal`` with the keys ``act``, ``role``, ``reason`` and
``recordedInCaseHistory`` (:need:`SEG-SREQ-482`). The last one has the form above and
describes the commit that added the act of the withdrawal. One search of the history
serves both. The text report prints ``withdrawn, as <role>: <reason>`` and the lines of
that commit below the block of the affirmation.

In the text report the block follows the line with the role and the reason, and comes
before the comparison lines. A broken edge has no comparison, because an endpoint is
missing from the current records. For that edge, that line and the block are the only
details under the edge line. The adapter finds the block from the event and not from
the stored hash, so the comparison does not decide whether the block exists.
For a ``found`` block the lines are:

.. code-block:: text

     recorded in the case history as: <author name> <e-mail>, authored <date>
       commit <40 hex characters> "<subject>"
       put into the chain by: <committer name> <e-mail>, committed <date>
       signed-off-by: <value>
       signature: <word>
       shallow history: <sentence>

The line ``put into the chain by`` appears only when the committer is another person
than the author, or the two dates are not the same. There is one
``signed-off-by`` line for each entry, and the ``shallow`` line appears only
while the history is shallow. Another status gives one line:
``recorded in the case history: not committed`` or ``... not available``, with
no identity and no date.

The words say what the history records. The text says "recorded in the case
history as" and never "affirmed by", and it never says "verified"
(:need:`SEG-SREQ-298`). A committer, an author and a Signed-off-by line are text
that the person who made the commit set. A signature is evidence only when the
reader verifies it with keys that the reader trusts. The report shows the
history as it stands now. After an amend or a rebase it shows the new commit
identifier.

What the history holds never changes the exit status (:need:`SEG-SREQ-303`). A
read that fails gives ``unavailable`` and never a traceback. Every git call runs
through one function with ``--no-optional-locks``, so no call changes the case,
its history, its index or its working tree (:need:`SEG-SREQ-116`).

Showing and verifying a package
---------------------------------

:cmd:`proof show` and :cmd:`proof verify` take one package. The name is a
snapshot identifier, a unique prefix of one, or the path of the package
directory (:need:`SEG-SREQ-248`). A name that is a directory is read as a path.
Any other name is looked up among the packages of the case. A prefix that names
two packages is refused with exit status 2, and the refusal lists both
(:need:`SEG-SREQ-249`). A package that cannot be read, because a document is
missing, is not JSON or fails its schema, is refused the same way
(:need:`SEG-SREQ-254`).

A package named by path needs no case and no configuration
(:need:`SEG-SREQ-270`). The package is read with the schemas that the tool
carries. A configuration file that exists but cannot be read still gives exit
status 2, also for a path.

:cmd:`proof show` reports what the package records and judges nothing. It reads
no run bundle and no current stream, and it exits with status 0 whatever the
package records (:need:`SEG-SREQ-252`, :need:`SEG-SREQ-253`). For a package
that records no run bundle digest it says "not recorded". It prints the digest of the package,
and it says that it did not check the files against it (:need:`SEG-SREQ-546`). Its JSON report has
the keys ``digest``, ``filesChecked`` (always ``false``), ``snapshotId``, ``requestedScope``, ``memberScope``, ``revision``,
``total``, ``designRoot``, ``runBundles``, ``rules``, ``inactiveDesignEdges``, ``versions`` (:need:`SEG-SREQ-559`), ``lastAct`` and ``documentationBuilds`` (each ``null``
when the package has no such field), ``findings`` and ``requirements``. It holds no
path, so the three ways to name a package give one report.

:cmd:`proof verify` runs the checks of the proof verifier
(:doc:`proof-verifier`) and prints each one with its status. ``--input NAME=PATH``
(repeatable) gives the verifier the runs that the invocation names, and no
others. A run of the local file is not used, because the person who verifies decides
which evidence counts. A documentation build is given in the same way, and its digest
is compared (:need:`SEG-SREQ-438`) (:need:`SEG-SREQ-257`). ``--affirmations`` gives it the case of the
invocation (:need:`SEG-SREQ-258`). There is no ``--revision``: the verifier
judges at the revision the package records, and the command asks for no
revision (:need:`SEG-SREQ-262`). ``--expect`` gives it the digest that the package has to have
(:need:`SEG-SREQ-547`). Any other text than ``sha256:`` and 64 small hexadecimal digits is
refused with exit status 2 before the command reads the package (:need:`SEG-SREQ-548`).
So is ``--expect`` given two times. Its JSON report has ``snapshotId`` and a list
``checks``, each with ``name``, ``status`` and ``detail``. Its list ``rules`` says for each
file of rules whose rules it equals (:need:`SEG-SREQ-528`). The text prints one line for each
after the checks. Its list ``versions`` holds each program whose version differs, with
``program``, ``recorded`` and ``running`` (:need:`SEG-SREQ-544`).

Neither verb writes a file (:need:`SEG-SREQ-263`).

:cmd:`proof generate` prints the digest of the new package as its last line, after ``digest:``
(:need:`SEG-SREQ-545`). With ``--json``, the report has the keys ``snapshotId``, ``digest``,
``documents`` and ``rules``.

The exit-status vocabulary
------------------------------

Every verb funnels its final decision through
:func:`affirmatrix.cli._outcome.exit_for`, so the vocabulary is always
exactly these three values:

* **0** — the command's positive verdict (a buildable graph, a clean
  status, a :cmd:`node show` whose hashes all match, an affirmation recorded, a
  ready package generated).
* **1** — the command's negative verdict, acted on (an unbuildable
  :cmd:`graph check`, a :cmd:`graph status` naming a suspect or broken edge or
  an affirmed edge that has vanished, a :cmd:`node show` with a hash that
  differs, an :cmd:`edge affirm` selection with no affirmable member, a blocked
  :cmd:`proof check`, a refused :cmd:`proof generate`, a :cmd:`proof verify`
  with a failed check, a :cmd:`case check` naming a missing schema or an
  unreadable producer).
* **2** — the command could not judge the request at all (a package that cannot
  be read, a :cmd:`node show` for an identifier that the case does not hold, a
  prefix that names two packages, a :cmd:`proof verify` with no failed check and
  a check that was asked for and not judged, a run bundle that is refused, an
  unbuildable current stream for :cmd:`graph status`, a selector matching
  nothing, an :cmd:`edge affirm`, :cmd:`edge withdraw` or :cmd:`case remove` without a
  selector, a revision that must be given
  explicitly but was not, a content repository that cannot be read when a
  revision must be discovered, no producer available for a two-stream verb, a
  configuration file that exists but cannot be made sense of).

:cmd:`case check` reports several judgements rather than one verdict about
content, so its own rule is simpler than the others': 0 while every
declared schema is present, the producer is readable, the records are readable and
the acts are one chain, 1 otherwise —
never 2, since inspecting a case is always something :cmd:`case check` can do.
When the producer cannot be read, :cmd:`case check` gives the reason the library
gave (:need:`SEG-SREQ-290`): a line ``producer reason`` in the text, and the key
``producerReason`` in the structured rendering, which is ``null`` for a readable
producer. The last act of the chain has the key ``lastAct``. When the acts are no chain,
``lastAct`` is ``null`` and ``chainReason`` says why (:need:`SEG-SREQ-466`). When the
records cannot be read, ``recordCounts`` is ``null`` and ``recordsReason`` says why.

A refusal always renders the library's own report — a ``GraphError``'s message,
the affirmation recorder's reason per non-affirmable edge, a blocked package's
coverage diagnostics — never a rewording of it. A refused :cmd:`graph check`
prints no count of anything, the one place a refusal's rendering is *narrower*
than a success's rather than merely present. A report that is not a refusal names
what it checked by its location (:need:`SEG-SREQ-291`): the root of the case, or
the path given to ``--current``. The first line of the text does so, and the
structured rendering carries the key ``checked`` with the kind of the stream and
its ``location``. ``--json`` on every read-only verb (:cmd:`case check`,
:cmd:`graph check`, :cmd:`graph status`, :cmd:`node show`, :cmd:`edge show`,
:cmd:`proof check`) prints the same report as a structured document; for
:cmd:`proof check` this is exactly
:func:`affirmatrix.proof.coverage_report_document`, the same serialization a
generated package's own ``coverage_report.jsonld`` uses.

The nine repository reads
----------------------------

The adapter, and only the adapter, may read a repository. Its module
:mod:`affirmatrix.cli._repository` is the only one of the package that runs
git. It has nine reads and no writes. Six are in source repositories:

* discovering the current revision of the working tree
* checking that the paths an endpoint's anchors name match their committed
  content
* recovering the bytes a path held at a past revision, for display
* reading the source files at the commit of an accepted documentation build (see ADR-0019)
* finding the commits whose hashes start with the digits that an operator
  gives (see ADR-0017)
* reading a file in the working tree. This read runs no git. :cmd:`edge show -v` compares the
  file with the affirmed one. It never reads a path that leads out of the repository (see
  ADR-0018).

Three are in the repository of the case:

* finding who added an act. For :cmd:`edge show`, it finds the commit
  that added an act (see "Showing an edge" above, and ADR-0015). For the proof verbs, it
  finds out whether the last commit holds every act (:need:`SEG-SREQ-473`). For
  :cmd:`case rechain`, it finds the acts that the last commit added, and the
  remote-tracking branches that contain this commit.
* reading the whole history for :cmd:`case upgrade`. It reads every
  commit that the last one descends from, with its author, its message and its files
  (:need:`SEG-SREQ-488`, ADR-0020). It also reads the present branch, the names of the
  branches and the person that git would name as the committer.
* reading the committed rules of a project. The proof verbs compare the
  configuration and the file of rules in the last commit with the ones in the working tree
  (:need:`SEG-SREQ-518`, :need:`SEG-SREQ-519`, ADR-0021).

Every git call runs with ``--no-replace-objects``. With ``git replace``, a repository can show
other content in the place of a commit or a file, and nobody has committed this content.

Every git call runs with ``--no-optional-locks``. Without it, ``git status`` refreshes the index of
the repository, and a read must not write.

Every git call also runs with a cleaned environment (:need:`SEG-SREQ-332` and
:need:`SEG-SREQ-333`). The one function that starts git removes seven names from
the environment of the process: ``GIT_DIR``, ``GIT_WORK_TREE``,
``GIT_INDEX_FILE``, ``GIT_OBJECT_DIRECTORY``,
``GIT_ALTERNATE_OBJECT_DIRECTORIES``, ``GIT_COMMON_DIR`` and
``GIT_NAMESPACE``. With one of them set, git answers from another repository
than the one at the path, and the adapter would record the revision of the wrong
repository. The rest of the environment stays, among it ``PATH``,
``GIT_CEILING_DIRECTORIES`` and the ``GIT_CONFIG_*`` settings.

The reads that take a list of paths, the cleanliness read and the read of the
committed paths, split the list into parts (:need:`SEG-SREQ-334` and
:need:`SEG-SREQ-335`). A part holds at most a number of bytes of path arguments, and at most 100000
paths. The byte bound decides on a real machine. The count is a safety cap, and a
test lowers it to force parts. A count alone is not enough, because long paths
make a long call and can exceed the limit of the system for the arguments of one
program. The byte bound comes from the machine: half of what ``SC_ARG_MAX``
leaves after the environment that git gets, with each argument counted as its
bytes, one end byte and one pointer. The bound is worked out at each read,
because the environment can change. It is never below 64 KiB, which is half of
the 128 KiB that Linux promises for arguments and environment together. That
floor also applies when the system gives no limit. Every path is in exactly one part, and the answers of
the parts are joined into the answer of one call. If one part fails, the whole
read fails, and the repository counts as one that cannot be read. The adapter
never uses the answers of the parts that did succeed on their own.

A read can fail in each of these ways: git is not on the path, the path does not
exist, the path is not a repository, objects are missing, or the repository does
not hold the revision or the path. The adapter tells the first two apart. A path
that does not exist says so, and an absent git says that git is not on the
path. A caller that must refuse does not use the text of
git alone to name the repository. It names the repository as the configuration
names it, and then gives the reason.

:cmd:`edge affirm` reads before it writes anything. When it discovers or checks
a revision and the repository cannot be read, it refuses the whole request,
names the repository and gives the reason, and exits with status 2
(:need:`SEG-SREQ-363`). It writes no review event, no edge record and no node
record (:need:`SEG-SREQ-364`). The same holds when the store refuses a record,
because the node records, the edge records and the review events go to the store
in one write (:need:`SEG-SREQ-378`). A full commit hash that the operator gives
needs no repository, so a repository that cannot be read does not stop that
request. The proof gate does the same for the implementation repository
(:need:`SEG-SREQ-367`), and :cmd:`proof generate` then writes no package
(:need:`SEG-SREQ-208`).

:cmd:`node show` uses the revision read and the cleanliness read too. It reports
their results and never refuses on them. Discovery and the cleanliness check together are how
:cmd:`edge affirm` and the proof gate's own revision fill a review event's
source-revision fields without an operator typing a commit hash; the
cleanliness check is what keeps a discovered revision honest — a dirty
anchored path refuses rather than silently misdescribing what was hashed.

A revision that the operator gives to :cmd:`edge affirm` with ``--revision``
replaces discovery and the cleanliness check. The review event always holds a
full commit hash, so the value decides what happens:

* A full hash, 40 or 64 lowercase hexadecimal digits, is recorded as given. No
  repository is read (:need:`SEG-SREQ-109`).
* The first digits of a hash, at least four, are looked up in the repository
  behind the endpoint's anchor. When they identify exactly one commit, the full
  hash of that commit is recorded (:need:`SEG-SREQ-377`).
* Every other value is refused with status 2, and the message names the value
  and the reason (:need:`SEG-SREQ-379`). Examples are ``HEAD``, a branch name,
  uppercase digits, digits that no commit has, and digits that more than one
  commit has.

The look-up compares hashes only. A branch whose name is the same digits, or a
file object whose hash starts with them, does not change the answer. A repository
that cannot be read refuses the request, as above. One value serves both
endpoints. For an edge across two repositories, abbreviated digits must identify
a commit in each.

A given revision is never recorded as an extraction revision (see below). The
anchors of the would-be store carry the repository name ``content``, which the
configuration does not declare. So every affirmation over that store needs a full
commit hash.

The proof gate takes ``--revision`` as given. It does no look-up.

Extraction revisions
--------------------

:cmd:`case sync` and :cmd:`edge affirm` write node records, and each writes them
with the extraction revisions of ADR-0016: for each repository that a node's
anchors name, the revision at which the content behind the node's hashes was
read. One function decides the map, :mod:`affirmatrix.cli._extraction`
(:need:`SEG-SREQ-306` to :need:`SEG-SREQ-310`). It compares each node with the
record the case holds, read before the write:

* The hashes differ, or the case holds no record: the discovered revision is
  recorded, and a held revision is dropped.
* The hashes are equal: a held revision for a repository that the anchors name
  is kept, even when the repository has moved on. If none is held, the
  discovered revision is recorded. A held revision for another repository is
  dropped.

A revision *can be discovered* for a node when the repository is configured and
can be read, and holds the committed content at every path the node's anchors
name in it. The adapter makes three git calls for each repository: the revision,
``git status`` over the anchored paths, and ``git ls-tree`` for the paths the
revision holds. ``git status`` says nothing about a path that git never saw, so
the ``ls-tree`` read is what keeps a path that no commit holds from passing as
clean. Each repository is read once for each run, for the paths of all the nodes
that the run writes. A repository that is not configured, or is not a git
repository, is the same as a revision that cannot be discovered.

When a revision cannot be discovered, the node is written with no revision for
that repository and the verb does not fail. It prints one line for each such
repository, ``no extraction revision: <repository>: <count> node records``,
before the ``synced`` line of :cmd:`case sync` and after the ``affirmed`` lines
of :cmd:`edge affirm`. A revision given with ``--revision`` goes into the review
event only (:need:`SEG-SREQ-327`).

The store refuses a revision that is not 40 or 64 lowercase hexadecimal
characters, at the write, through the schema of the case
(:need:`SEG-SREQ-325`). A case with a schema copy from before this field refuses
every write that records a revision, and writes nothing, so the maintainer runs
:cmd:`case refresh` and commits it first (:need:`SEG-SREQ-212`).

The cleanliness check's scope differs by which revision it is guarding.
An affirmation endpoint's cleanliness covers only the paths that endpoint's
own anchors name — a change anywhere else in that repository never refuses
an :cmd:`edge affirm` whose selection does not touch it. The proof gate's own
revision has no anchor set to bound it: its cleanliness check covers the
whole implementation repository, since a package's implementation revision
is a claim about the repository as a whole, not about any one endpoint.

Configuration
----------------

:mod:`affirmatrix.config` reads the two layers from the folder of the case with
``yaml.safe_load``: ``affirmatrix.yaml``, which the case records, and
``affirmatrix.local.yaml``, which it does not
(:doc:`../decisions/0019-two-layers-of-configuration`). The page
:doc:`../../reference/configuration` has every key. The loader opens no input. It
checks what the files say about each other: that each locator names a declared
input of the right kind, that each build and each run names a declared
repository, and that each location belongs to a declared input. Whether a
location exists shows when a reader opens it.

A content anchor names a repository by the name of its input. A name that is not
declared, or that has no location, resolves to *no repository*
(:need:`SEG-SREQ-121`). Then ``--revision`` is needed wherever a revision is
resolved (:cmd:`edge affirm`'s two endpoints, the proof gate's revision).

No value that the loader carries reaches a content hash, a node hash, an edge
hash, or a design root. The namespace is in the identifiers and in no hash. A
file whose top level is not a mapping, a key with the wrong shape, or a key that
the loader does not know (:need:`SEG-SREQ-376`) is a refusal that the loader
raises and the command line renders as exit 2, a request it could not judge,
never a guess at what was meant.

Colours
-------

One function decides whether the output has colours, ``of_output`` in ``cli/_colour.py``.
A handler calls it once and gives the answer to the functions that make the text. They
name a meaning, such as ``changed``, and never a colour. While colour is off, the text
stays as it is. So there is one form of each report, and the colours only add codes to it
(:need:`SEG-SREQ-566`). No other module knows a code. The page
:doc:`../../reference/colours` has the meanings and their places.

The lines of the comparison come from ``cli/_comparison.py``, for :cmd:`edge show` and
for :cmd:`graph status`. One rule applies to the end and to the line: each status of a hash
other than ``matching`` is a change. The short form of :cmd:`graph status` needs only the
changed ends. So it compares only the edges that are ``directlyOutdated`` or
``doublyOutdated``, and only while colour is on. With ``-v`` it compares each affirmed edge.
The tree of :cmd:`edge show` compares the same edges as the short form, with and without
colour, because it names the changed ends in words.

The personal settings file gives the colours. ``cli/_settings.py`` reads it, and only
while colour is on. The configuration loader does not know this file, and no component
below the command line does. So it cannot change a result or a record
(:need:`SEG-SREQ-569`). Nothing in the place of the file can stop or slow a command. Only a
regular file is read, so a named pipe cannot block. A file larger than 64 KiB and a file with
a YAML alias are refused, because an alias lets a small file describe a very large table.
What is wrong in the file gives one warning on the error output (:need:`SEG-SREQ-568`). The
warning does not go through the buffer of Python, because a buffer that cannot be written at
the end changes the exit status.

From version 3.14, Python colours help texts and usage messages by itself. The parser of
the command line switches that off, so these texts are the same with every version.

See also
-----------

:doc:`affirmation-recorder` for what an affirmation binds, :doc:`drift-derivation`
for the states :cmd:`graph status` and :cmd:`edge show` report, and
:doc:`proof-scope` / :doc:`proof-package` for what :cmd:`proof check`/``generate``
compute over.
