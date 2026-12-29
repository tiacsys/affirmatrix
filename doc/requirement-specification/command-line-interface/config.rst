Config
======

The verbs that act on the configuration of a case. Neither reads an input.

.. sreq:: config show reports what the case reads
   :id: SEG-SREQ-423
   :refines: SEG-SYS-010, SEG-UN-089

   The command-line interface shall have :cmd:`config show` report the
   namespace, the role vocabulary, each declared input with its kind,
   the repository behind it and its location or the absence of one, and
   the inputs that each kind of record comes from.

.. sreq:: config show names the rules of the case
   :id: SEG-SREQ-532
   :refines: SEG-SREQ-423, SEG-SYS-016, SEG-UN-107

   The command-line interface shall have :cmd:`config show` report the file of
   rules that the case names, or that the rules of affirmatrix apply.

.. sreq:: config locate opens the local layer
   :id: SEG-SREQ-416
   :refines: SEG-SYS-010, SEG-UN-088, SEG-UN-089

   The command-line interface shall have :cmd:`config locate` write the local
   layer with one open entry for each declared input that the local
   layer does not hold, and name each entry it adds.

.. sreq:: config locate keeps what the local layer holds
   :id: SEG-SREQ-417
   :refines: SEG-SREQ-416, SEG-UN-088

   The command-line interface shall have :cmd:`config locate` keep every line
   that the local layer already holds.
