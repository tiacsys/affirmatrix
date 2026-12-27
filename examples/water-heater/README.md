# The water heater

A small example project for affirmatrix: the controller of a water heater. It
has two needs, three requirements, two C functions and three tests. You can go
from an empty case to a proof in a few minutes. The tutorials of the manual
(`doc/manual/tutorials/`) use this project, and explain each step.

affirmatrix records which requirement, code and test belong together. These
records are the *links*. A person *affirms* a link after a review. When one end
of an affirmed link changes, a person must look at the link again. A *proof* is
a sealed record that all links are affirmed and that the tests passed. The
records and the proofs are in a directory with the name *case*.

## The three states

| State | What changes | What you see |
|---|---|---|
| `1-start` | Requirement, code and test agree on 90 °C. | 9 new links. The proof passes. |
| `2-limit-lowered` | Only the requirement `WH-REQ-1` says 85 °C. | 3 links to affirm. |
| `3-code-follows` | The code says 85 °C, and the test uses 86 °C. | 3 links to affirm. |

In state 2, the tests still pass, because 91 °C is above both limits. Only a
review of the links shows that the code still says 90 °C.

In state 3, 2 more links have the state `transitivelySuspect`. You do not affirm
them. They become `active` when you affirm the links below them. The test run of
state 2 no longer counts, because the project has a new revision. The run of
state 3 does.

## What is in this directory

Each state has three directories:

| Directory | Content |
|---|---|
| `project/` | What the project commits: the sphinx-needs sources, the C code and its tests. |
| `generated/` | The documentation build: the sphinx-needs export (`needs.json`), the Doxygen XML and the revision that they belong to. |
| `test-run/` | The run bundle: the test results and the revision that they belong to. |

`affirmatrix.yaml` is the configuration for all states: the inputs of the case
by name, and what affirmatrix reads from each. `affirmatrix.local.yaml` says
where the inputs lie in a workspace. `workspace.py` sets up a
directory to work in. `generate.py` writes the `generated/` and `test-run/`
directories again.

The temperature limit is a constant inside the function `heater_is_on`.
affirmatrix hashes the declaration and the body of a function. It does not see
a change of a `#define` outside the function.

## Try it

You need git and an installed affirmatrix. You do not need Doxygen or a C
compiler, because the generated files are checked in.

Set up a workspace in a new directory. Run this command from the root of the
affirmatrix repository:

```sh
python3 examples/water-heater/workspace.py /tmp/water-heater 1-start
```

The workspace holds the project as a git repository, the generated files, the
test run and the directory `case` with the two configuration files.
`workspace.py` needs git.

Go into the workspace. Make the case, read the project into it and look at the
links:

```sh
cd /tmp/water-heater
affirmatrix case init
affirmatrix case sync
affirmatrix edge show --needs-affirmation -v
```

`case sync` reports 9 links that need an affirmation. When you have reviewed
them, affirm all links below the two needs:

```sh
affirmatrix edge affirm --below WH-NEED-1 --role "software maintainer" --reason "Reviewed."
affirmatrix edge affirm --below WH-NEED-2 --role "software maintainer" --reason "Reviewed."
```

The configuration names an input `test-run`, and the workspace leaves its
location open, because each state has a run of its own. `--input` gives the
location for one command. Make the proof with the test run, and check it. `proof generate` prints the
snapshot name that `proof verify` needs:

```sh
affirmatrix proof generate --scope WH-NEED-1 --scope WH-NEED-2 --input test-run=runs/1-start
affirmatrix proof verify <snapshot> --input test-run=runs/1-start
```

Optional: keep the case in git. Then `edge show` says who affirmed a link, and
`edge show -v` shows what changed since then. Do this after the affirmations:

```sh
git -C case init
git -C case add -A
git -C case commit -m "Affirm the links"
```

### Lower the limit

Go to the next state. Give the path of `workspace.py` in your copy of the
affirmatrix repository:

```sh
python3 <repository>/examples/water-heater/workspace.py . 2-limit-lowered
affirmatrix case sync
affirmatrix edge show --needs-affirmation -v
```

One link is from the code to the requirement that changed. Look at the code
before you affirm it:

```sh
affirmatrix node show IMPL-heater_is_on
```

The code still says 90. In a real project, you do not affirm this link until the
code follows.

To see what the tools cannot find, affirm all 3 links, as a careless reviewer
does. The proof passes, although the code and the requirement do not agree:

```sh
affirmatrix edge affirm --below WH-NEED-1 --role "software maintainer" --reason "Not looked at the code."
affirmatrix proof generate --scope WH-NEED-1 --scope WH-NEED-2 --input test-run=runs/2-limit-lowered
```

The next section expects these affirmations. Without them, `case sync` reports 4
links in state 3.

### The code follows

```sh
python3 <repository>/examples/water-heater/workspace.py . 3-code-follows
affirmatrix case sync
affirmatrix edge show --needs-affirmation -v
affirmatrix edge affirm --below WH-NEED-1 --role "software maintainer" --reason "Code and test follow."
affirmatrix edge affirm --below WH-NEED-2 --role "software maintainer" --reason "Code and test follow."
affirmatrix proof generate --scope WH-NEED-1 --scope WH-NEED-2 --input test-run=runs/3-code-follows
```

The same `proof generate` with `--input test-run=runs/2-limit-lowered` is blocked.

A workspace moves only forward. To start again, use a new directory.

## Generate the files again

Do this after a change in a `project/` directory. You need:

- git
- Doxygen 1.16.1
- a C compiler
- the Python packages for the documentation (`pip install -r doc/requirements.txt`)

```sh
python examples/water-heater/generate.py
python examples/water-heater/generate.py --check
```

The first command replaces `generated/` and `test-run/`. The second command
writes nothing. It names the files that differ and exits with status 1. The
environment variables `DOXYGEN` and `CC` can name the two programs.

The script gives the same files on every machine. The commits have fixed names
and dates, so the revisions are always the same. A test that fails stands in the
report as `failed`.
