Colours and Personal Settings
=============================

In a terminal, colours lead the eye to what changed. The words of the output are
the same with and without them. Without colours, the comparison lines of
:cmd:`edge show` and of the verbose :cmd:`graph status` say which end changed, and
so does each line of the tree of :cmd:`edge show`.

Where the output has colours
----------------------------

Each colour has one meaning. An end of a link is *changed* if one of its hashes
differs from the hash that the last affirmation of the link recorded, or if only
the end or only the affirmation holds this hash. A link that nobody affirmed has
no changed end. A link whose affirmation was withdrawn has none, and a broken
link has none.

.. list-table:: The meanings of the colours, and their places
   :header-rows: 1
   :widths: 14 16 70

   * - Meaning
     - Default
     - Places
   * - ``changed``
     - ``yellow``
     - :cmd:`edge show` and :cmd:`graph status`: the identifier of a changed end,
       and each comparison line with a status other than ``matching``. The tree of
       :cmd:`edge show`: the identifier of a changed end, wherever the line of the
       link names it.
   * - ``matching``
     - ``dim``
     - :cmd:`edge show` and :cmd:`graph status`: each comparison line with the
       status ``matching``. :cmd:`graph status`: the line of a link with the state
       ``transitivelySuspect``. The tree of :cmd:`edge show`: the line of a link
       on the way (:need:`SEG-SREQ-576`), but not if the link is ``broken``, because
       a broken link needs attention too.
   * - ``removed``
     - ``red``
     - :cmd:`edge show`: each removed line of a line difference.
   * - ``added``
     - ``green``
     - :cmd:`edge show`: each added line of a line difference.

All other text has the normal colour of the terminal.

*Colour is on* if all these conditions hold:

- The standard output is a terminal that supports colour codes. If the environment
  variable ``TERM`` is not set or has the value ``dumb``, a terminal does not
  support them.
- The environment variable ``NO_COLOR`` is not set, or it is empty.
- The output is not the machine-readable report.

In all other cases, *colour is off*. The error output has no colours and does not
count for these conditions.

.. sreq:: Colours mark what changed
   :id: SEG-SREQ-564
   :refines: SEG-SYS-010, SEG-UN-115

   While colour is on, the command-line interface shall show each place that the
   table names in the colour of its meaning.

.. sreq:: No colour code outside a terminal
   :id: SEG-SREQ-565
   :refines: SEG-SREQ-564

   While colour is off, the command-line interface shall add no colour code to
   the output.

.. sreq:: Colours do not change the text
   :id: SEG-SREQ-566
   :refines: SEG-SREQ-564

   While colour is on, the command-line interface shall print the same text as
   while colour is off, apart from the colour codes that it adds.

The personal settings file
--------------------------

Terminals have different themes, so a person can choose the colours. The choice
belongs to the person and not to a case. Therefore it is not in the configuration
of the case, and the configuration loader does not read it.

The *settings file* is ``affirmatrix/settings.yaml`` in the directory that the
environment variable ``XDG_CONFIG_HOME`` names. If this variable is not set, is
empty or is not an absolute path, the directory is ``~/.config``. The file holds
these keys:

- ``version``: the number ``1``.
- ``colors``: a colour for each meaning of the table above. A meaning that the
  file does not name keeps its default.

A colour is one of these values:

- ``black``, ``red``, ``green``, ``yellow``, ``blue``, ``magenta``, ``cyan`` or
  ``white``, the named colours of the terminal
- One of these names with ``bright-`` before it, for example ``bright-yellow``
- ``dim``, ``bold`` or ``default``
- An exact colour in the form ``"#rrggbb"``, with small or capital letters

The file has at most 64 KiB and no YAML aliases. A file that breaks this rule
counts as a file that cannot be read.

The defaults are named colours, because these follow the theme of the terminal.
affirmatrix reads the file only while colour is on. If there is no file, or the
file is empty, the defaults apply and there is no message. If the file has no
version or an unknown one, or cannot be read, all defaults apply.

.. sreq:: The settings file gives the colours
   :id: SEG-SREQ-567
   :refines: SEG-SREQ-564, SEG-UN-116

   While colour is on, the command-line interface shall use for each meaning the
   colour that the settings file gives, or the default where the file gives no
   permitted colour.

.. sreq:: A wrong settings file gives one warning
   :id: SEG-SREQ-568
   :refines: SEG-SREQ-567

   While colour is on, if the settings file exists and cannot be read, or holds a
   key, a colour or a version that is not permitted, then the command-line
   interface shall print one warning on the error output that names the file.

.. sreq:: The settings file changes only how the output looks
   :id: SEG-SREQ-569
   :refines: SEG-SREQ-567, SEG-SREQ-068

   Whatever the settings file holds, the command-line interface shall give the
   results, the records and the exit status that it gives without the file.
