Edge
====

The verbs that inspect and affirm edges.

.. sreq:: The operator inspects an edge selection, affirms it and takes affirmations back
   :id: SEG-SREQ-084
   :refines: SEG-SYS-010, SEG-UN-054, SEG-UN-059

   The command-line interface shall let the operator inspect an edge
   selection, record an affirmation over it, and withdraw the affirmations
   in it, each as its own verb.

.. sreq:: edge show renders the per-hash comparison
   :id: SEG-SREQ-085
   :refines: SEG-SREQ-084, SEG-UN-050, SEG-UN-058, SEG-UN-065, SEG-UN-070, SEG-UN-074

   The command-line interface shall have :cmd:`edge show` render, for every edge
   a selection includes, the per-hash comparison of its endpoints.

An *affirmed edge* is an edge that the case holds and that an act of the case
affirms (see :need:`SEG-SREQ-461`).

.. sreq:: edge show renders the line differences of a changed endpoint
   :id: SEG-SREQ-384
   :refines: SEG-SREQ-085, SEG-UN-058, SEG-UN-070

   Where the verbose rendering is asked for, when a content hash of an endpoint
   of an affirmed edge differs from the one its last affirmation recorded, the
   command-line interface shall have :cmd:`edge show` render the line
   differences between the file that held the content at that affirmation and
   the file that holds it now.

.. sreq:: edge show states that an endpoint is unchanged
   :id: SEG-SREQ-385
   :refines: SEG-SREQ-085, SEG-UN-050, SEG-UN-065, SEG-UN-074

   Where the verbose rendering is asked for, when no content hash of an endpoint
   of an affirmed edge differs from the one its last affirmation recorded, the
   command-line interface shall have :cmd:`edge show` state that the endpoint is
   unchanged since the revision of that affirmation, without rendering its
   content.

.. sreq:: edge show states that changed content has no line difference
   :id: SEG-SREQ-386
   :refines: SEG-SREQ-085

   If a content hash of an endpoint differs and the two files have no line
   difference, then the command-line interface shall have :cmd:`edge show` state
   that.

.. sreq:: The same line differences are rendered once
   :id: SEG-SREQ-391
   :refines: SEG-SREQ-085

   The command-line interface shall have the text rendering of :cmd:`edge show`
   render the same line differences of the same files only once, and refer to
   them for every further endpoint that they apply to.

With the verbose rendering, the machine-readable report of an affirmed edge
has an entry ``beforeContent.<end>`` for each endpoint. The entry holds
``revision``, the boolean ``unchanged``, and ``files``. ``files`` is a list
with one item for each pair of files. In each item, ``before`` and ``after``
are the paths, and ``diff`` is the text of the line differences. For an
unchanged endpoint, ``files`` is empty. The report does not hold the whole old
file.

A diff covers the whole file, so it can show changes of neighboring items. To
get the exact current text of one item, use :cmd:`node show`. A content hash can
differ while the two files have no line difference, for example when the
export is older than the source (:need:`SEG-SREQ-386`). The ``diff`` of such a
pair is empty.

When a current file cannot be read, its own item of ``files`` has an ``error``
key, a text that names the file and gives the reason. The ``diff`` of that
item is null, and the other items keep their differences. In the text
rendering, one line names the file and the reason in the place of its diff.

When a repository cannot be read, the entry for the endpoint keeps its
``revision`` and has ``files`` null. It also has an ``error`` key, a text that
names the repository and gives the reason. The key is null or absent when the
reads worked. The text rendering prints one line for the endpoint,
``before-content @ <endpoint> (revision <revision>): not available:
<repository>: <reason>``. The other endpoint keeps its own entry.

:need:`SEG-SREQ-391` holds with and without ``--needs-affirmation``. The
affirmed revisions of the edges can differ. In the machine-readable report,
each edge keeps its own complete ``files``.

.. sreq:: edge show renders the current content of an edge that is not affirmed
   :id: SEG-SREQ-392
   :refines: SEG-SREQ-085, SEG-UN-050, SEG-UN-065, SEG-UN-074

   Where the verbose rendering is asked for, when an edge is pending or has no
   last affirmation, the command-line interface shall have :cmd:`edge show`
   render the current content of both of its endpoints.

.. sreq:: The same current content is rendered once
   :id: SEG-SREQ-393
   :refines: SEG-SREQ-085, SEG-UN-050, SEG-UN-065, SEG-UN-074

   The command-line interface shall have the text rendering of :cmd:`edge show`
   render the same current content of an endpoint only once, and refer to it
   for every further edge that the endpoint belongs to.

.. sreq:: edge show states that current content is missing
   :id: SEG-SREQ-394
   :refines: SEG-SREQ-392

   If the current stream supplies no content for a content hash of an endpoint
   whose current content is asked for, or does not hold that endpoint, then the
   command-line interface shall have :cmd:`edge show` state that in the place of
   the content.

The current content is what :cmd:`node show` shows: for each named content hash
of the endpoint, the content that the record source of the current stream
supplies (:need:`SEG-SREQ-315`). This applies to every edge that is pending or
has no last affirmation, with and without ``--needs-affirmation``.

A requirement's content is a JSON object. The text rendering lays such a
content out field by field, so that a reader sees the title and the text
without JSON escapes. :cmd:`node show` prints the exact bytes.

A link that vanished after its affirmation, that a sync removed and that came
back, is not pending. Its last act still counts (:need:`SEG-SREQ-469`).

With the verbose rendering, the machine-readable report of an edge that is
pending or has no last affirmation has an entry ``currentContent.<end>`` for
each endpoint. The entry is a list with one item for each named content hash. An
item holds ``name``, ``content`` and ``encoding``, in the form that
:cmd:`node show` uses. ``content`` and ``encoding`` are null when no content is
supplied. The list of an endpoint that the current stream does not hold is
empty. An edge has ``beforeContent`` or ``currentContent`` or neither, never
both. The report repeats the content for each edge.

:need:`SEG-SREQ-394` says what the output states when content is missing. When
the source cannot read a content, the text rendering gives the reason in the
place of the content. The item in the machine-readable report then also has an
``error`` key with the reason, and its ``content`` and ``encoding`` are null.
The exit status does not depend on missing or unreadable content.

.. sreq:: edge show reports before-content it cannot read as not available
   :id: SEG-SREQ-365
   :refines: SEG-SREQ-085

   If the content repository that holds an endpoint's before-content cannot be
   read, then the command-line interface shall have :cmd:`edge show` report that
   the before-content of that endpoint is not available, naming the repository
   and giving the reason.

.. sreq:: edge show reports a current file it cannot read
   :id: SEG-SREQ-387
   :refines: SEG-SREQ-085

   Where the verbose rendering is asked for, if the file that holds the current
   content of a changed endpoint of an affirmed edge cannot be read, then the
   command-line interface shall have :cmd:`edge show` report that the line
   differences of that file are not available, naming the file and giving the
   reason.

.. sreq:: Unreadable content does not change the exit of edge show
   :id: SEG-SREQ-366
   :refines: SEG-SREQ-085

   If the before-content or the current content of an endpoint cannot be read,
   then the command-line interface shall derive the exit status of
   :cmd:`edge show` without regard to it.

With the option ``--needs-affirmation``, :cmd:`edge show` narrows its selection
to the edges that are affirmable. :need:`SEG-SREQ-027` and
:need:`SEG-SREQ-056` say which edges are affirmable: the strong edges that are
pending, directly outdated, or doubly outdated. A transitively suspect edge is
left out, because it needs no affirmation of its own.

The option is not a field of the selection grammar. Only :cmd:`edge show` has
it, so :cmd:`edge affirm` and :cmd:`case remove` do not accept it. A selector
that matches no edge still gives exit status 2 (:need:`SEG-SREQ-103`). A
selector that matches edges of which none is affirmable gives exit status 0
(:need:`SEG-SREQ-389`).

.. sreq:: edge show narrows to the edges that need an affirmation
   :id: SEG-SREQ-388
   :refines: SEG-SREQ-084, SEG-UN-098

   Where only the edges that need an affirmation are asked for, the
   command-line interface shall narrow the selection of :cmd:`edge show` to its
   affirmable edges.

.. sreq:: No edge needs an affirmation
   :id: SEG-SREQ-389
   :refines: SEG-SREQ-388

   Where only the edges that need an affirmation are asked for, if the edge
   selector matches at least one edge and no affirmable edge, then the
   command-line interface shall have :cmd:`edge show` state that no edge needs
   an affirmation and exit with status 0.

.. sreq:: Edges that need an affirmation are grouped by their source
   :id: SEG-SREQ-390
   :refines: SEG-SREQ-388, SEG-UN-054

   Where only the edges that need an affirmation are asked for, the command-line
   interface shall have the text rendering of :cmd:`edge show` group the edges
   by their source, and state for each group the number of its edges and the
   given selection narrowed to that source.

A group states the selection that shows its edges. For example, with ``--below
SEG-US-018``, the group of SEG-SREQ-085 states ``--below SEG-US-018 --from
SEG-SREQ-085``. The machine-readable report holds the same edges as the text
rendering, but it has no groups.

.. sreq:: edge affirm records an affirmation over its affirmable members
   :id: SEG-SREQ-086
   :refines: SEG-SREQ-084, SEG-UN-048

   The command-line interface shall, for each affirmable edge a selection
   includes, record an affirmation under the given role and reason,
   writing the review event, the edge record, and both endpoints'
   current node records.

.. sreq:: edge affirm names its act
   :id: SEG-SREQ-465
   :refines: SEG-SREQ-086, SEG-SREQ-456

   When :cmd:`edge affirm` has recorded an affirmation, the command-line
   interface shall name the file of the act that holds it.

.. sreq:: A mixed selection affirms its affirmable members
   :id: SEG-SREQ-087
   :refines: SEG-SREQ-086, SEG-UN-051

   While an edge-affirm selection includes at least one affirmable edge,
   the command-line interface shall record an affirmation for each
   affirmable edge in it, list every other selected edge together with the
   reason it is not affirmable, and exit with status 0.

.. sreq:: A selection with no affirmable member is a refusal
   :id: SEG-SREQ-088
   :refines: SEG-SREQ-086, SEG-UN-051

   If an edge-affirm selection includes no affirmable edge, then the
   command-line interface shall list every selected edge with the reason
   it is not affirmable and exit with status 1, its negative verdict.

Take an affirmation back
------------------------

An affirmation can turn out to be wrong. A *withdrawal* takes it back. It is an
act of its own, and the affirmation stays in the chain.

.. sreq:: edge withdraw takes affirmations back
   :id: SEG-SREQ-479
   :refines: SEG-SREQ-084, SEG-UN-100

   The command-line interface shall, for each affirmed edge that the selection
   of :cmd:`edge withdraw` includes, withdraw the affirmation under the given
   role and reason in one act, naming each edge and the file of the act.

.. sreq:: A withdrawal needs a reason
   :id: SEG-SREQ-480
   :refines: SEG-SREQ-479

   If the reason given to :cmd:`edge withdraw` is empty or white space, then the
   command-line interface shall refuse the request with status 2.

.. sreq:: Edges without an affirmation are listed
   :id: SEG-SREQ-481
   :refines: SEG-SREQ-479

   If a selection of :cmd:`edge withdraw` includes edges that are not affirmed,
   then the command-line interface shall list them, and exit with status 1 if
   the selection includes no affirmed edge.

.. sreq:: edge show reports a withdrawal
   :id: SEG-SREQ-482
   :refines: SEG-SREQ-293, SEG-UN-100

   Where the last affirmation of an edge is withdrawn, the command-line
   interface shall have :cmd:`edge show` report the role, the reason, the act
   and the recording commit of the withdrawal, beside those of the affirmation.

.. sreq:: A withdrawal needs no source
   :id: SEG-SREQ-483
   :refines: SEG-SREQ-479

   The command-line interface shall have :cmd:`edge withdraw` select from the
   edges of the case and from the affirmed edges that the sources no longer
   supply, without reading a source.

The role and the reason of an affirmation
-----------------------------------------

Before a person affirms a link again, the earlier judgement helps: in which role
was the link affirmed, and on what ground? :cmd:`edge show` gives the answer
directly under the link, also without the verbose rendering. If the last
affirmation is withdrawn, the lines of the withdrawal follow
(:need:`SEG-SREQ-482`).

A person writes the reason, so it can hold any text. The rules below keep this
text apart from the text of affirmatrix. A *control sign* is one of these
characters:

- A character of the Unicode category ``Cc``, for example the escape sign that
  starts a colour code
- A character of the categories ``Zl`` or ``Zp``, which some programs show as the
  end of a line
- A character of the category ``Cs``, which no output can show
- A character with the property ``Bidi_Control``, which can turn the direction of
  a text around

A terminal can wrap a long line, and affirmatrix does not prevent that. The
machine-readable report holds the role and the reason exactly as the act
holds them.

.. sreq:: edge show reports the role and the reason of the last affirmation
   :id: SEG-SREQ-560
   :refines: SEG-SREQ-084, SEG-UN-113, SEG-UN-114

   The command-line interface shall have :cmd:`edge show` report, for every edge
   a selection includes that has a last affirmation, whatever its current state,
   the role and the full reason of that affirmation.

.. sreq:: edge show says that an affirmation has no reason
   :id: SEG-SREQ-561
   :refines: SEG-SREQ-560

   If the reason of an edge's last affirmation is empty or white space, then the
   command-line interface shall have the text rendering of :cmd:`edge show` state
   that the edge was affirmed without a reason.

.. sreq:: The further lines of a reason are indented
   :id: SEG-SREQ-562
   :refines: SEG-SREQ-560, SEG-SREQ-482

   Where the reason of an affirmation or of a withdrawal has several lines, the
   command-line interface shall have the text rendering of :cmd:`edge show`
   indent each further line deeper than the line on which the reason starts.

.. sreq:: Control signs in a role or a reason are shown in escaped form
   :id: SEG-SREQ-563
   :refines: SEG-SREQ-560, SEG-SREQ-482

   If the role or the reason of an affirmation or of a withdrawal holds a control
   sign other than a line end of the reason, then the command-line interface
   shall have the text rendering of :cmd:`edge show` show that sign in escaped
   form.

The links as a tree
-------------------

The list of :cmd:`edge show` tells everything about each link. The *tree* shows
where the links are. The option ``--tree`` asks for it, and the tree then takes
the place of the list. The rules on this page about what :cmd:`edge show` tells
for each link, and about groups, are rules of the list: for example
:need:`SEG-SREQ-085`, :need:`SEG-SREQ-293`, :need:`SEG-SREQ-390` and
:need:`SEG-SREQ-560`. The exit status is the same for both.

SEG-A changed after its links were affirmed. The tree has two root lines, and SEG-B
stands under two items:

.. code-block:: text

   SEG-R1 Stop the motor
   ├── SEG-A Watch the current (doublyOutdated, changed: SEG-A)
   │   └── SEG-B Measure the current (directlyOutdated, changed: SEG-A)
   │       └── SEG-T1 Verifies (active)
   └── SEG-C Watch the speed (active)
   SEG-R2 Report each fault
   └── SEG-B Measure the current (active) (see above)
   5 links, 2 need an affirmation

- The *links of the tree* are the selected links. If only the links that need an
  affirmation are asked for, :need:`SEG-SREQ-576` says which links they are.
- A *root line* names an item to which a link of the tree points, and from which
  no link of the tree starts. It stands at the top. It is not a link, so it has no
  state.
- Each other line above the last line is *the line of a link*. It names the item
  from which the link starts, and stands under the item to which the link points.
- The *branch* of an item is all that stands under it: the lines of the links that
  point to the item, each with the branch of its own item.
- *(see above)* stands on the line of an item whose branch is written out further
  up. A link has only one line, so these words never hide a link: its line is in
  the branch above. An item without a branch does not get these words. In a cycle,
  the branch above can go on below these words.
- A *link on the way* is a selected link that needs no affirmation itself, but
  leads to one that does. The item from which it starts is the item to which such
  a link, or another link on the way, points.

The line of a link has these parts, in this order:

1. The identifier of the item from which the link starts
2. The title of this item, if there is one (:need:`SEG-SREQ-577`)
3. The kind of the link, if it is not ``Refines``
4. The state of the link, also for a link on the way
5. Each changed end (:need:`SEG-SREQ-572`)
6. The words "(see above)", if they apply

affirmatrix does not cut or wrap a line at the width of the terminal. A link with
a missing end has the state ``broken``, and the missing item has its identifier
and no title. As in the list, evidence links are in the tree only if they are
selected.

.. sreq:: edge show prints the links as a tree
   :id: SEG-SREQ-570
   :refines: SEG-SREQ-084, SEG-UN-117

   Where the tree is asked for, the command-line interface shall have
   :cmd:`edge show` print, in place of the list, each link of the tree on exactly
   one line under the item to which the link points.

.. sreq:: The line of a link has the parts of the list above
   :id: SEG-SREQ-571
   :refines: SEG-SREQ-570

   The command-line interface shall print on the line of each link of the tree the
   parts that the list above names, in the order of that list.

.. sreq:: The tree names the changed end in words
   :id: SEG-SREQ-572
   :refines: SEG-SREQ-571, SEG-UN-115

   Where an end of a link of the tree changed since the last affirmation of the
   link, the command-line interface shall name the identifier of that end, as
   changed, on the line of the link.

.. sreq:: The tree starts from root lines
   :id: SEG-SREQ-573
   :refines: SEG-SREQ-570

   The command-line interface shall print one root line for each item to which a
   link of the tree points and from which no link of the tree starts.

.. sreq:: A branch is written out once
   :id: SEG-SREQ-574
   :refines: SEG-SREQ-570

   Where an item with a branch stands on several lines of the tree, the
   command-line interface shall write the branch out under the first of these
   lines and print "(see above)" on each of the others.

.. sreq:: The tree has a fixed order
   :id: SEG-SREQ-575
   :refines: SEG-SREQ-570

   The command-line interface shall order the root lines, and the lines directly
   under one item, by the identifier that each line starts with and then by the
   kind of the link.

.. sreq:: The tree shows the way to the links that need an affirmation
   :id: SEG-SREQ-576
   :refines: SEG-SREQ-570, SEG-SREQ-388, SEG-UN-118

   Where the tree of only the links that need an affirmation is asked for, the
   command-line interface shall show in the tree the selected links that need an
   affirmation, the links on the way to them, and no other link.

.. sreq:: The tree shows titles where a documentation build has them
   :id: SEG-SREQ-577
   :refines: SEG-SREQ-571, SEG-UN-119

   Where a documentation build that the command reads holds the title of an item,
   the command-line interface shall print the title behind the identifier with
   which the line of the tree starts.

If there is no such build, or if it has no title for the item, the line has only
the identifier. This gives no message and no refusal.

.. sreq:: A title or an identifier cannot disturb the tree
   :id: SEG-SREQ-578
   :refines: SEG-SREQ-577

   If a title or an identifier holds a control sign, a line end, or a character
   that the encoding of the output cannot show, then the command-line interface
   shall show that character in the tree in escaped form.

.. sreq:: The last line of the tree counts the links
   :id: SEG-SREQ-579
   :refines: SEG-SREQ-570, SEG-UN-120

   The command-line interface shall end the tree with a line that states the
   number of the links of the tree, and how many of them need an affirmation.

Links on the way count as links of the tree. If no link needs an affirmation, the
last line says so, for example "12 links, no link needs an affirmation". If only
the links that need an affirmation are asked for and there is none, there is no
tree: :need:`SEG-SREQ-389` applies. A selector that matches no link is refused as
in the list (:need:`SEG-SREQ-103`).

.. sreq:: The tree refuses the verbose and the machine-readable rendering
   :id: SEG-SREQ-580
   :refines: SEG-SREQ-570

   If the tree is asked for together with the verbose or the machine-readable
   rendering, then the command-line interface shall refuse the request, naming the
   two options, and exit with status 2.

The tree has one line for each link, so there is no place for the verbose
rendering. The machine-readable list already holds every link, and a program can
build its own tree from it.

.. sreq:: The tree has a plain form
   :id: SEG-SREQ-581
   :refines: SEG-SREQ-570

   If the encoding of the output cannot show the signs ``├──``, ``└──`` and ``│``,
   then the command-line interface shall draw the tree with ASCII characters only.

.. sreq:: A deep tree is printed in full
   :id: SEG-SREQ-582
   :refines: SEG-SREQ-570

   The command-line interface shall print a tree in full that has up to 5,000
   links one below the other.

The graph builder refuses a cycle of Refines links (:need:`SEG-SREQ-004`), but not
a cycle that contains links of other kinds. Such a cycle can have no root line.

.. sreq:: A cycle hides no link of the tree
   :id: SEG-SREQ-583
   :refines: SEG-SREQ-573

   While links of the tree remain that no root line leads to, the command-line
   interface shall print a further root line for the first identifier among the
   items to which these links point.

Who recorded an affirmation
---------------------------

An act holds the role, the reason, the revisions and the hashes of its
affirmations. It holds no person and no time. The history of the case holds
them: ADR-0009 makes the commit that adds an act the act of affirming,
and ADR-0015 lets the command line read that history.

The *recording commit* of an affirmation is the earliest commit of the history
of the case that added the file of its act. The author of this commit is the
person who affirmed. The committer is the person who put the act into the chain.
Both are the same person, unless someone else replayed the commit. What the
history records is text that a person set. It is not an authenticated identity,
unless the commit is signed and the signature is verified.

.. sreq:: edge show reports who made the last affirmation and when
   :id: SEG-SREQ-293
   :refines: SEG-SYS-014

   The command-line interface shall have :cmd:`edge show` report, for every edge
   a selection includes that has a last affirmation, whatever its current state,
   who made that last affirmation and when, as the recording commit of that
   affirmation records it.

.. sreq:: The author and the author date are the identity and the time
   :id: SEG-SREQ-470
   :refines: SEG-SREQ-293, SEG-UN-038, SEG-UN-099

   The command-line interface shall report the author of an affirmation's
   recording commit as the identity, and the author date of that commit as
   the time.

.. sreq:: Who put the act into the chain is reported too
   :id: SEG-SREQ-471
   :refines: SEG-SREQ-293, SEG-UN-099

   Where the committer (name, e-mail and date) of an affirmation's recording
   commit differs from its author, the command-line interface shall report
   the committer and the commit date as well.

.. sreq:: Signed-off-by lines are reported as written
   :id: SEG-SREQ-296
   :refines: SEG-SREQ-293

   Where the message of an affirmation's recording commit carries Signed-off-by
   lines, the command-line interface shall report each of them as written.

.. sreq:: The signature status is reported
   :id: SEG-SREQ-297
   :refines: SEG-SREQ-293, SEG-UN-040

   The command-line interface shall report whether an affirmation's recording
   commit is signed and, where it is, the result of the verification the
   version-control system gives for the signature.

.. sreq:: The identity is what the history records, never verified
   :id: SEG-SREQ-298
   :refines: SEG-SREQ-293

   The command-line interface shall present the identity and the time of an
   affirmation as what the history of the case records, and shall not present
   either as verified.

.. sreq:: The recording commit is named
   :id: SEG-SREQ-299
   :refines: SEG-SREQ-293, SEG-UN-039

   The command-line interface shall report the identifier and the subject line
   of an affirmation's recording commit.

.. sreq:: An affirmation no commit holds is reported as not committed
   :id: SEG-SREQ-300
   :refines: SEG-SREQ-293, SEG-UN-039

   If no commit of the history of the case holds the act of an edge's last
   affirmation, then the command-line interface shall report that the
   affirmation is not committed, and shall report no identity and no time for
   it.

.. sreq:: A case without readable history reports none
   :id: SEG-SREQ-301
   :refines: SEG-SREQ-293, SEG-UN-041

   If the case is not a repository of its own, or its history cannot be read,
   then the command-line interface shall report that the history of the case
   is not available, and shall report no identity and no time.

.. sreq:: A shallow history is reported
   :id: SEG-SREQ-302
   :refines: SEG-SREQ-293, SEG-UN-041

   While the history of the case is shallow, the command-line interface shall
   report that it is shallow with every identity it reports.

.. sreq:: The history never changes edge show's exit status
   :id: SEG-SREQ-303
   :refines: SEG-SREQ-293, SEG-UN-041

   The command-line interface shall derive :cmd:`edge show`'s exit status
   without regard to what the history of the case records.

What an affirmation takes in
----------------------------

.. sreq:: A verb that changes links needs an explicit selection
   :id: SEG-SREQ-104
   :refines: SEG-SREQ-099

   If :cmd:`edge affirm`, :cmd:`edge withdraw` or :cmd:`case remove` is
   given no selector at all, then the command-line interface shall change
   nothing and exit with status 2, a request it could not judge.

.. sreq:: A role and a reason, possibly empty, are required to affirm
   :id: SEG-SREQ-106
   :refines: SEG-SREQ-105, SEG-UN-048, SEG-UN-049

   The command-line interface shall require an explicit role and an
   explicit reason — which may be empty — for every affirmation, supplying
   neither as a default.

.. sreq:: A source revision is discovered by default
   :id: SEG-SREQ-107
   :refines: SEG-SREQ-105, SEG-UN-066

   Where an endpoint's anchor names a repository and no revision is given,
   the command-line interface shall discover that endpoint's source
   revision from the repository the anchor names.

.. sreq:: A dirty anchor refuses a discovered revision
   :id: SEG-SREQ-108
   :refines: SEG-SREQ-105, SEG-UN-068

   If the content an endpoint's anchors name differs from the content
   committed at a discovered revision, then the command-line interface
   shall refuse to record that revision, naming the differing paths.

A *full commit hash* is 40 or 64 lowercase hexadecimal characters. An
*abbreviated commit hash* is the first part of a full commit hash, with at
least four characters.

.. sreq:: A given full commit hash overrides discovery
   :id: SEG-SREQ-109
   :refines: SEG-SREQ-105, SEG-UN-067

   While a full commit hash is given as the revision for an endpoint, the
   command-line interface shall record that hash as given, neither
   discovering a revision nor checking the hash against a repository.

.. sreq:: An abbreviated commit hash is recorded in full
   :id: SEG-SREQ-377
   :refines: SEG-SREQ-105, SEG-UN-067

   Where a repository stands behind an endpoint's anchor, when an
   abbreviated commit hash that identifies exactly one commit in that
   repository is given for that endpoint, the command-line interface shall
   record the full hash of that commit.

.. sreq:: A given revision that identifies no single commit is refused
   :id: SEG-SREQ-379
   :refines: SEG-SREQ-105, SEG-UN-067

   If a revision given for an endpoint is neither a full commit hash nor an
   abbreviated hash that identifies exactly one commit in the repository
   behind the endpoint's anchor, then the command-line interface shall
   refuse :cmd:`edge affirm`, naming the revision and the reason, and exit with
   status 2, a request it could not judge.

.. sreq:: An anchor with no repository needs an explicit revision
   :id: SEG-SREQ-110
   :refines: SEG-SREQ-105, SEG-UN-067

   Where no repository stands behind an endpoint's anchor, the
   command-line interface shall require a revision to be given explicitly
   for that endpoint.

.. sreq:: Before-content is recovered for display
   :id: SEG-SREQ-111
   :refines: SEG-SREQ-085, SEG-UN-044

   When an edge is rendered for a reviewer's judgement or for inspection,
   the command-line interface shall recover, for display only, the content that
   an anchor of the review event names, as it stood at the revision that the
   event records.

.. sreq:: edge affirm refuses when it cannot read a repository it needs
   :id: SEG-SREQ-363
   :refines: SEG-SREQ-105, SEG-UN-068

   If :cmd:`edge affirm` reads a content repository to discover or to check the
   source revision of an endpoint, or to resolve an abbreviated commit hash,
   and that repository cannot be read, then the command-line interface shall
   refuse the request, naming the repository and giving the reason, and exit
   with status 2, a request it could not judge.

.. sreq:: A refused edge affirm writes nothing
   :id: SEG-SREQ-364
   :refines: SEG-SREQ-086, SEG-SYS-011

   If the command-line interface refuses :cmd:`edge affirm`, then it shall write
   no act, no edge record and no node record.

.. sreq:: A configured role vocabulary is enforced
   :id: SEG-SREQ-113
   :refines: SEG-SREQ-105, SEG-UN-049

   Where a role vocabulary is configured, the command-line interface shall
   refuse an affirmation or a withdrawal whose role lies outside it.
