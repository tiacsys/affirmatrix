Node
====

The verb that shows a node.

A node is addressed by its case-local identifier. :cmd:`node show` compares what
the case recorded for the node with what the current stream supplies now. It
reads the node records of both and builds no graph, so a hash that one side
holds and the other does not reaches its report.

.. sreq:: The operator shows a node by its identifier
   :id: SEG-SREQ-313
   :refines: SEG-SYS-015

   The command-line interface shall let the operator show a node by its
   identifier, as its own verb.

.. sreq:: node show compares every named content hash
   :id: SEG-SREQ-314
   :refines: SEG-SREQ-313

   The command-line interface shall have :cmd:`node show` report, for each named
   content hash of the node, the comparison the suspect detector gives between
   the current digest and the digest the case records for it.

.. sreq:: node show shows the current content of every hash
   :id: SEG-SREQ-315
   :refines: SEG-SREQ-313, SEG-UN-015

   The command-line interface shall have :cmd:`node show` report, for each named
   content hash of the node, the content the record source of the current
   stream supplies for it.

.. sreq:: A hash with no supplied content says so
   :id: SEG-SREQ-316
   :refines: SEG-SREQ-313, SEG-UN-015

   If the record source of the current stream supplies no content for a content
   hash, then the command-line interface shall have :cmd:`node show` report that
   none is supplied for it.

.. sreq:: node show reports the recorded extraction revision
   :id: SEG-SREQ-317
   :refines: SEG-SREQ-313, SEG-UN-016

   The command-line interface shall have :cmd:`node show` report, with each
   named content hash, the extraction revision the case records for the
   repository that the hash's recorded anchor names, or report that none is
   recorded.

.. sreq:: node show reports where the recorded content lies
   :id: SEG-SREQ-454
   :refines: SEG-SREQ-313, SEG-US-023

   The command-line interface shall have :cmd:`node show` report, with each
   named content hash that the case records, the repository, the path and the
   lines that its recorded anchor gives.

.. sreq:: node show reports the checkout's revision
   :id: SEG-SREQ-318
   :refines: SEG-SREQ-313, SEG-UN-017

   The command-line interface shall have :cmd:`node show` report, for the
   repository each content hash's current anchor names, the revision that
   repository is at, or report that no repository is configured for it.

.. sreq:: node show reports the checkout's cleanliness
   :id: SEG-SREQ-319
   :refines: SEG-SREQ-313, SEG-UN-017

   The command-line interface shall have :cmd:`node show` report, for each such
   repository, whether the content at the paths the node's anchors name matches
   its committed content, naming each path that differs.

.. sreq:: Matching hashes are the positive verdict
   :id: SEG-SREQ-320
   :refines: SEG-SREQ-313

   While every named content hash of the node is reported as matching, the
   command-line interface shall exit with status 0 from :cmd:`node show`, its
   positive verdict, whether or not a repository differs from its committed
   content.

.. sreq:: A differing hash is the negative verdict
   :id: SEG-SREQ-321
   :refines: SEG-SREQ-313

   While a named content hash of the node is reported as differing or as on one
   side only, or the current stream holds no such node, the command-line
   interface shall exit with status 1 from :cmd:`node show`, its negative
   verdict.

.. sreq:: An identifier the case does not hold cannot be judged
   :id: SEG-SREQ-322
   :refines: SEG-SREQ-313

   If the case holds no node with the identifier given to :cmd:`node show`, then
   the command-line interface shall exit with status 2, a request it could not
   judge, naming the identifier.

.. sreq:: An unreadable current stream cannot be judged
   :id: SEG-SREQ-323
   :refines: SEG-SREQ-313, SEG-UN-010

   If :cmd:`node show` cannot read the current stream it is given, then the
   command-line interface shall exit with status 2, a request it could not
   judge.

.. sreq:: node show writes nothing
   :id: SEG-SREQ-324
   :refines: SEG-SREQ-313, SEG-US-032

   The command-line interface shall write nothing in response to
   :cmd:`node show`.

.. sreq:: node show renders content without loss
   :id: SEG-SREQ-328
   :refines: SEG-SREQ-315

   The command-line interface shall render the content :cmd:`node show` reports
   for a content hash, in the machine-readable rendering, as the text the bytes
   encode where they are valid UTF-8, and otherwise as their base64 encoding
   together with the name of that encoding.

.. sreq:: An identifier the current stream holds twice cannot be judged
   :id: SEG-SREQ-329
   :refines: SEG-SREQ-313

   If the current stream holds more than one node with the identifier given to
   :cmd:`node show`, then the command-line interface shall exit with status 2, a
   request it could not judge, naming the identifier.

.. sreq:: A hash recorded only in the case has no current content
   :id: SEG-SREQ-330
   :refines: SEG-SREQ-313

   If a named content hash of the node is recorded only in the case's node
   record, then the command-line interface shall have :cmd:`node show` report
   that it has no current content, and report no checkout for it.

.. sreq:: A repository that cannot be read is reported with the reason
   :id: SEG-SREQ-331
   :refines: SEG-SREQ-318, SEG-UN-010

   If a configured repository that a content hash's current anchor names
   cannot be read, then the command-line interface shall have :cmd:`node show`
   report that it cannot be read, with the reason, and derive :cmd:`node show`'s
   exit status without regard to it.
