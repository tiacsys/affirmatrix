Installation
============

This page installs affirmatrix, sets up the project of the water heater, and
starts an empty case for it.

Install the package
-------------------

.. code-block:: sh

   git clone https://github.com/tiacsys/affirmatrix.git
   python3 -m venv affirmatrix/.venv
   . affirmatrix/.venv/bin/activate
   pip install -e affirmatrix
   affirmatrix --version

affirmatrix is a command-line tool over files in git repositories. It needs no
server and no database.

Stay in the directory that holds ``affirmatrix/``. All commands of the tutorials
start from here.

Set up the project
------------------

A script makes a workspace for the example, in the first of its three states:

.. code-block:: console

   $ python3 affirmatrix/examples/water-heater/workspace.py water-heater 1-start
   water-heater is in state 1-start; the project is at 7da908e00bce41dbce47e65995e864d57d9281b9
   $ cd water-heater
   $ ls
   case
   generated
   runs
   water-heater

The workspace has the parts that a real project has too:

- ``water-heater/`` is the git repository of the project, with the
  requirements, the C code and the tests.
- ``generated/`` is the documentation build. affirmatrix reads the requirements
  and the code from it.
- ``runs/`` holds the results of the test runs.
- ``case/`` becomes the *case*: the records of what belongs together, and of who
  reviewed it.

Make the case a repository
--------------------------

The case is a git repository of its own. affirmatrix writes files into it, and
you make every commit. This is the most important rule of the tool: affirmatrix
calculates, and a person affirms.

.. code-block:: console

   $ git -C case init -q

.. note::

   The case can also be a branch in the repository of the project, with a history
   of its own. The page :doc:`../explanation/architecture/case-store` shows how.

See what the case reads
-----------------------

A configuration waits in the case already. It has two files, because some facts
belong to the project and others to one machine:

.. code-block:: console

   $ ls -A case
   .git
   affirmatrix.local.yaml
   affirmatrix.yaml
   $ cat case/affirmatrix.yaml
   # What the case of the water heater reads. This file is part of the case: a change
   # here is an act on the case, so commit it there.

   # The version of the schema of this file and of affirmatrix.local.yaml.
   schema-version: 1

   # Every identifier in the case starts with this address.
   namespace: https://example.org/water-heater/

   roles:
     - requirements engineer
     - software maintainer
     - test engineer

   # The inputs, by name and kind. Each machine says in affirmatrix.local.yaml where
   # they lie.
   inputs:
     water-heater: { kind: repository }
     docs-build: { kind: docs-build, built-from: [water-heater] }
     test-run: { kind: verification-run, tested: water-heater }

   # Which records come from which input. "types" says what a need type of the
   # documentation becomes in the case. A path lies inside the input, or inside the
   # repository that the documentation was built from.
   records:
     - input: docs-build
       reader: sphinx-needs
       types:
         userneed: Requirement
         requirement: Requirement
         impl: Implementation
         test_case: TestSpecification
       reader-options:
         export: needs.json
         source-folder: doc
         doxygen: xml
     - input: test-run
       reader: twister

This file belongs to the project, and you commit it. The most important keys:

- ``schema-version`` says which version of affirmatrix can read this file.
- ``namespace`` is an address that belongs to the project. Every identifier in
  the case starts with it.
- ``roles`` are the capacities in which a person can affirm.
- ``inputs`` names what affirmatrix reads: here a repository, a documentation
  build and a test run.
- ``records`` says which records come from which input.

The second file, ``affirmatrix.local.yaml``, says where the inputs lie on your
machine. You never commit it. The page :doc:`../reference/configuration` has all
the keys of both files.

Start the case
--------------

.. code-block:: console

   $ affirmatrix case init
   case initialized at case
   wrote case/rules/verdict.lp. To judge the case with these rules, add this line to case/affirmatrix.yaml:
     verdict-rules: rules/verdict.lp
   $ git -C case status --short
   ?? .gitignore
   ?? affirmatrix.yaml
   ?? context.jsonld
   ?? rules/
   ?? schema/

The command added the schemas of the records, and a ``.gitignore`` file for the
local configuration. It also wrote ``rules/verdict.lp``. The rules in this file decide
when a requirement is satisfied, and what blocks a proof. They belong to the project, and
affirmatrix has no others, so the project says which file it uses:

.. code-block:: console

   $ echo 'verdict-rules: rules/verdict.lp' >> case/affirmatrix.yaml

In a project of your own there is no configuration yet. Then you give the namespace, and
the command writes the first one. It names the rules already:

.. code-block:: sh

   affirmatrix case init --namespace https://example.org/my-project/

.. code-block:: yaml

   schema-version: 1
   namespace: https://example.org/my-project/
   verdict-rules: rules/verdict.lp

You can run :cmd:`case init` again at any time. It changes nothing that is
there.

Check the case
--------------

.. code-block:: console

   $ affirmatrix case check
   layout: acts, edges, nodes, proofs, schema
   missing schemas: (none)
   record counts: nodes 0, edges 0, review events 0
   last act: (none)
   configuration: case/affirmatrix.yaml and case/affirmatrix.local.yaml
   producer readable: True
   $ echo $?
   0

The report says that the case is complete and still empty, and that affirmatrix
can read the inputs (``producer readable``). The exit status is 0 only if
everything is in order, so a script can use the command too.

Commit
------

.. code-block:: console

   $ git -C case add -A
   $ git -C case commit -q -m "Start the case"

Next: :doc:`build-the-graph` reads the project into the case.
