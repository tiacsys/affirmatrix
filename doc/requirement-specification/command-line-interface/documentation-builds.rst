Documentation builds
====================

The records of requirements, implementations and test specifications come from
documentation builds. A build is a picture of one commit, or of one commit of each
repository that it was built from. At its top, it holds two files for each
repository that say which one: ``<repository>.sha`` with the commit, and
``<repository>.dirty``, which is empty when the checkout had no uncommitted change.
``<repository>`` is a name that the configuration gives in ``built-from``. A
verification run says the same in the same way.

A build *is current* when each of its commits is the one that the repository is at
now. The
operator can *accept* a build that is not current, by its name and for one
invocation. No rule here asks which files changed between the two commits.

.. sreq:: A build that does not name its commit is refused
   :id: SEG-SREQ-425
   :refines: SEG-SREQ-105, SEG-UN-010

   If a documentation build that a verb needs does not hold the commit of
   each repository that it was built from, or does not say whether that
   checkout had uncommitted changes, then the command-line interface
   shall exit with status 2, a request it could not judge, naming the
   build and the file.

.. sreq:: A build that is not current is refused
   :id: SEG-SREQ-426
   :refines: SEG-SREQ-105, SEG-UN-010, SEG-UN-017

   If a documentation build that a verb needs is not current and the
   operator does not accept it, then the command-line interface shall
   write nothing and exit with status 2, a request it could not judge,
   naming the build, its commit and the current commit.

.. sreq:: A build that cannot be compared is refused
   :id: SEG-SREQ-427
   :refines: SEG-SREQ-426, SEG-UN-068

   If the current commit of the repository that a documentation build was
   built from cannot be read, then the command-line interface shall exit
   with status 2, a request it could not judge, naming the build and the
   repository and giving the reason.

.. sreq:: The sources of an accepted build are read at its commit
   :id: SEG-SREQ-428
   :refines: SEG-SREQ-426, SEG-UN-044

   Where the operator accepts a documentation build, the command-line
   interface shall read the source files of its repository as the commit
   of the build holds them.

.. sreq:: The commit of an accepted build is the revision that a record gets
   :id: SEG-SREQ-429
   :refines: SEG-SREQ-428, SEG-UN-016, SEG-UN-066

   Where the operator accepts a documentation build, the command-line
   interface shall use the commit of the build as the revision of its
   repository in the extraction revisions and in the review events of
   that invocation.

.. sreq:: Builds from two commits of one repository are refused
   :id: SEG-SREQ-430
   :refines: SEG-SREQ-426

   If two documentation builds that a verb needs are from different
   commits of one repository, then the command-line interface shall exit
   with status 2, a request it could not judge, naming both builds and
   both commits.

.. sreq:: Only a build that the configuration reads can be accepted
   :id: SEG-SREQ-431
   :refines: SEG-SREQ-426

   If the operator accepts a name that is no documentation build that the
   locators of the configuration name, then the command-line interface
   shall exit with status 2, a request it could not judge, naming the
   name.

.. sreq:: A proof accepts no build that is not current
   :id: SEG-SREQ-436
   :refines: SEG-SREQ-426, SEG-SYS-005

   The command-line interface shall refuse the acceptance of a documentation
   build in :cmd:`proof check` and :cmd:`proof generate`, as an argument error
   with exit status 2.

Uncommitted changes
-------------------

Nobody can make a build with uncommitted changes again. While a case holds records
from such a build, it keeps the names of these builds. This is the *mark* of the
case.

.. sreq:: case sync warns about a build with uncommitted changes
   :id: SEG-SREQ-432
   :refines: SEG-SREQ-072, SEG-UN-017

   When :cmd:`case sync` has written records from a documentation build with
   uncommitted changes, the command-line interface shall warn, naming the
   build, and have the case hold the mark with the name of the build.

.. sreq:: A sync from builds without uncommitted changes removes the mark
   :id: SEG-SREQ-433
   :refines: SEG-SREQ-432

   When :cmd:`case sync` has written the derived stream and no documentation
   build that it read had uncommitted changes, the command-line interface
   shall remove the mark from the case.

.. sreq:: A proof needs a build without uncommitted changes
   :id: SEG-SREQ-434
   :refines: SEG-SREQ-432, SEG-SYS-005, SEG-UN-024

   If the case holds the mark, or a documentation build that the verb needs has
   uncommitted changes, then the command-line interface shall have
   :cmd:`proof check` and :cmd:`proof generate` exit with status 2, a request it
   could not judge, naming the build.

.. sreq:: No revision is discovered behind a build with uncommitted changes
   :id: SEG-SREQ-435
   :refines: SEG-SREQ-107, SEG-UN-068

   If a documentation build that :cmd:`edge affirm` needs has uncommitted
   changes and no revision is given, then the command-line interface
   shall write nothing and exit with status 2, a request it could not
   judge, naming the build.
