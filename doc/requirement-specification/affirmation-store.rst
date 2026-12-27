Affirmation Store
=================

The affirmation store is the only component that persists graph data and the
only one that reads it back. Its requirements govern what may be persisted —
hashes and references, never the content those hashes cover — and the
qualities that make persistence trustworthy: validated on write, faithful on
read-back — and refused outright when faithful read-back is impossible —
confined to one write root, never visible half-written, never silently
removed, and never changed unless a change was asked for — including the
case's own copy of the schemas.

.. sreq:: Covered content is never persisted
   :id: SEG-SREQ-018
   :refines: SEG-SYS-007

   The affirmation store shall never persist the content that a hash it
   stores covers.

.. sreq:: Only valid records are written
   :id: SEG-SREQ-019
   :refines: SEG-SYS-007, SEG-UN-008

   If a record does not validate against its schema, then the affirmation
   store shall reject it instead of writing it.

.. sreq:: Records read back as written
   :id: SEG-SREQ-020
   :refines: SEG-SYS-007

   The affirmation store shall reproduce each record it has written unchanged
   when that record is read back.

.. sreq:: Writes stay under the write root
   :id: SEG-SREQ-021
   :refines: SEG-SYS-007

   The affirmation store shall write every record beneath the write root it
   was given, and no record outside it.

.. sreq:: Records appear only when complete
   :id: SEG-SREQ-022
   :refines: SEG-SYS-007

   The affirmation store shall make a record readable only once it has been
   written completely.

.. sreq:: Deletion is explicit
   :id: SEG-SREQ-023
   :refines: SEG-SYS-007, SEG-UN-032

   The affirmation store shall remove a persisted record only when removal of
   that record is requested.

.. sreq:: Every persisted content hash locates its content
   :id: SEG-SREQ-050
   :refines: SEG-SYS-007

   The affirmation store shall persist, for each content hash a node record
   carries, the source location of the content that hash covers.

.. sreq:: Persisted source locations keep their lines
   :id: SEG-SREQ-449
   :refines: SEG-SREQ-050, SEG-US-023

   Where the anchor of a content hash gives a first or a last line, the
   affirmation store shall persist these lines with the source location of
   that hash.

.. sreq:: Lines that are not a range are refused
   :id: SEG-SREQ-450
   :refines: SEG-SREQ-449, SEG-SREQ-053

   If a persisted source location holds a line that is not a whole number
   from 1, a last line without a first line, or a last line before the
   first line, then the affirmation store shall refuse the read.

.. sreq:: Unreadable records are never skipped
   :id: SEG-SREQ-053
   :refines: SEG-SYS-007, SEG-UN-008

   If a persisted record cannot be read back as written, then the affirmation
   store shall refuse the read instead of supplying a record stream without
   that record.

.. sreq:: Persisted affirmations change only on request
   :id: SEG-SREQ-033
   :refines: SEG-SYS-011, SEG-US-010

   The affirmation store shall change a persisted affirmation record only when
   that change is requested.

.. sreq:: Affirmed standing is never lost by omission
   :id: SEG-SREQ-051
   :refines: SEG-SYS-011, SEG-US-010

   If a write would replace an edge record carrying the hash it was affirmed
   against with a record carrying no such hash, and demotion of that edge was
   not requested, then the affirmation store shall refuse the write.

.. sreq:: A refused write changes nothing
   :id: SEG-SREQ-378
   :refines: SEG-SYS-011

   If any record of one requested write is refused, then the affirmation
   store shall leave every persisted record as it was before that write.

.. sreq:: A case's schema copy is rewritten from the packaged schemas on request
   :id: SEG-SREQ-139
   :refines: SEG-SYS-007, SEG-UN-043

   When the refresh of a case's schema copy is requested, the affirmation
   store shall rewrite that copy from the packaged schemas and write
   nothing else in the case.

.. sreq:: A refresh reports each schema that differed
   :id: SEG-SREQ-140
   :refines: SEG-SYS-007, SEG-UN-042

   When the affirmation store refreshes a case's schema copy, it shall
   report each schema whose copy differed from the packaged one.

.. sreq:: The case persists no test evidence
   :id: SEG-SREQ-227
   :refines: SEG-SYS-013, SEG-UN-044

   If a write names a test outcome node or an edge of kind Confirms, Witnesses
   or Excuses, then the affirmation store shall refuse the write.

Extraction revisions
--------------------

An *extraction revision* is the revision of a repository at which the content
behind a node record's content hashes was read. A node record can carry one for
each repository its content anchors name. It is a reference, like an anchor.
It never enters a hash.

.. sreq:: A node record keeps the extraction revisions it is given
   :id: SEG-SREQ-304
   :refines: SEG-SYS-007, SEG-UN-016

   Where an extraction revision is supplied for a repository that a node
   record's content anchors name, the affirmation store shall persist that
   revision with the node record.

.. sreq:: A node record without an extraction revision is read back as written
   :id: SEG-SREQ-305
   :refines: SEG-SYS-007, SEG-UN-016

   The affirmation store shall read back a node record that carries no
   extraction revision as written.

.. sreq:: A malformed extraction revision is refused
   :id: SEG-SREQ-325
   :refines: SEG-SREQ-304

   If an extraction revision supplied with a node record is not 40 or 64
   lowercase hexadecimal characters, then the affirmation store shall refuse
   the write.

.. sreq:: No extraction revision is persisted as no field
   :id: SEG-SREQ-326
   :refines: SEG-SREQ-304

   The affirmation store shall persist a node record that carries no
   extraction revision with no extraction revision field, never with an empty
   map.

.. sreq:: The identifiers of a case start with its namespace
   :id: SEG-SREQ-411
   :refines: SEG-SYS-010

   The affirmation store shall start each identifier that it writes for
   a node, an edge and a review event with the namespace of the case.

.. sreq:: A record of another namespace is refused
   :id: SEG-SREQ-424
   :refines: SEG-SREQ-411

   If a record of the case has an identifier that does not start with
   the namespace of the case, then the affirmation store shall refuse
   the read, naming the identifier and the namespace.
