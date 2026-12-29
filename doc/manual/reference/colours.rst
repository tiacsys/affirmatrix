Colours
=======

In a terminal, :cmd:`edge show` and :cmd:`graph status` mark what changed since the last
affirmation of a link. A changed end is yellow, so you see in a long list where to look.

.. list-table::
   :header-rows: 1
   :widths: 16 14 70

   * - Meaning
     - Default
     - Where you see it
   * - ``changed``
     - ``yellow``
     - The identifier of an end that changed, and each comparison line with a status
       other than ``matching``. In the tree of :cmd:`edge show --tree`, each place in the
       line of the link that names this end
   * - ``matching``
     - ``dim``
     - Each comparison line with the status ``matching``, and in :cmd:`graph status`
       each link with the state ``transitivelySuspect``. In
       :cmd:`edge show --tree --needs-affirmation`, each link that is there only because
       it leads to one that needs an affirmation, unless it is ``broken``
   * - ``removed``
     - ``red``
     - A removed line of a difference in :cmd:`edge show -v`
   * - ``added``
     - ``green``
     - An added line of a difference in :cmd:`edge show -v`

All other text has the normal colour of your terminal.

An end of a link changed if one of its hashes differs from the hash that the last
affirmation recorded, or if only one of the two sides has this hash. Three kinds of links
have no changed end: a link that nobody affirmed, a link whose affirmation was withdrawn,
and a broken link. If an item changed its kind and all its hashes match, its links are
outdated without a yellow end.

In :cmd:`graph status`, a ``transitivelySuspect`` link is dim because there is nothing to
affirm on it. Look at the links below it. When they are active again, so is this one.
Until then it still makes the exit status of :cmd:`graph status` negative.

Only the short form of :cmd:`graph status` shows something by its colour alone: which end
changed. With ``-v`` the comparison lines say it in words, as in :cmd:`edge show`. The
tree says it with the word ``changed``, and each link in it has its state. In a
difference, the signs ``-`` and ``+`` say the same as red and green.

When there are colours
----------------------

The output has colours if the standard output is a terminal. In a pipe, in a file and
with ``--json`` there are none. To switch the colours off in a terminal, set the
environment variable ``NO_COLOR`` to any value that is not empty:

.. code-block:: console

   $ NO_COLOR=1 affirmatrix graph status

A terminal whose variable ``TERM`` is not set or is ``dumb`` gets no colours. On Windows
this variable is often not set, so the output there has no colours. If you set ``TERM``,
the console must also have its processing of colour codes switched on.

Choose your colours
-------------------

The defaults are colours of your terminal, so they follow its theme. For other colours,
write the file ``~/.config/affirmatrix/settings.yaml``:

.. code-block:: yaml
   :caption: ~/.config/affirmatrix/settings.yaml

   version: 1
   colors:
     changed: bright-magenta
     removed: bright-yellow
     added: blue

This example has no red and no green, for a person who cannot tell these two apart.
If the environment variable ``XDG_CONFIG_HOME`` holds an absolute path, the file is
``affirmatrix/settings.yaml`` in that directory.

The file has at most 64 KiB, and it holds no YAML aliases.

``version``
   Always ``1``. The file needs it.

``colors``
   A colour for each meaning of the table above. A meaning that you leave out keeps its
   default.

A colour is one of these values:

- ``black``, ``red``, ``green``, ``yellow``, ``blue``, ``magenta``, ``cyan`` or ``white``
- One of these names with ``bright-`` before it, for example ``bright-yellow``
- ``dim`` or ``bold``
- ``default``, the normal colour of the text
- An exact colour, for example ``"#00af5f"``. Write the quotation marks, because YAML
  reads the rest of the line after ``#`` as a comment. Your terminal must support exact
  colours.

A wrong entry does not count. affirmatrix prints one warning that names the file and at
most three wrong entries. If the file cannot be read or its version is not ``1``, all
colours are the defaults. A wrong file never stops a command.

The file is yours and not part of a case. It changes only how the output looks, never a
result, a record or an exit status. affirmatrix never writes it, and reads it only when the
output has colours. :cmd:`config show` shows the configuration of the case, so this file is
not in it.
