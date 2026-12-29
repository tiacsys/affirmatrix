# Contributing to affirmatrix

## Plan and issues

- Open work is an [issue](https://github.com/tiacsys/affirmatrix/issues). An
  issue states the problem, a proposal, and how to know that the work is done.
- An issue of type *Epic* is a goal that takes several iterations. Its sub-issues of type
  *Feature* are the parts that are planned. A feature fits into one iteration and can take
  more than one pull request. Comment on the feature if you disagree with the plan.
- A milestone is one iteration. Its description states the goal, and its issues are the
  features of the iteration.
- Write for a reader who knows the manual and nothing else. Name requirements
  and decisions by the identifiers in this repository, such as `SEG-SREQ-109` or
  ADR-0010.

## The goal of an iteration

An iteration starts with its target journeys: scenarios in `tests/scenarios/` for what a persona
can do at the end of the iteration. They describe behaviour that affirmatrix does not have yet,
so they fail. The iteration has reached its goal when all of them pass.

- Give a target journey the tag `target`. While it fails, it is reported as skipped, and the
  checks stay green. The end of the output lists the targets that are still open.
- When a target journey passes, the run fails until you remove the tag. From then on, the
  journey protects the new behaviour.
- Agree on the wording before the work starts. The sentences are enough: a step without a keyword
  counts as not reached.
- Do not turn a journey that passes into a target. Write a new one, or copy it and change the
  steps.
- Keep only targets of the current iteration here. Everything later belongs in the backlog.
- A target journey does not replace requirements and their tests. It shows that the goal is
  reached, not that each detail is right.

## A change

1. Requirements come first. A change of behaviour starts in
   `doc/requirement-specification/`.
2. Acceptance tests come next, in `tests/specification/`. The docstring of a test
   is its specification. Mark a test that cannot pass yet as a strict expected
   failure.
3. The code follows and removes the marks. Unit tests are in `tests/unit/`.
4. In a page, a requirement and the description of a test, write a command of affirmatrix
   with the role `cmd`: ``:cmd:`edge show` ``. The title of a requirement or a test stays
   plain text. The build of the documentation warns about a command that does not exist.
5. Sign off each commit (`git commit -s`).

## The description of a test

The docstring of a test in `tests/specification/` is a card in the test specification, so
write it for a reader who does not see the code.

- The first line is the claim, as one sentence.
- One or two short paragraphs follow. They say what is given and what must come out. Write
  prose, without fixed fields.
- `:verifies:` starts with the requirement that the test is mainly about, because the test
  stands there. Each other requirement gets a link to it.
- A field is one line. For more requirements, write `:verifies:` again.

```python
def test_a_changed_requirement_needs_a_new_affirmation():
    """A changed requirement makes its affirmed links outdated.

    A requirement has one affirmed link to its parent. Then its text changes. The link is
    outdated, and the affirmation stays in the case.

    :test-id: SEG-TS-nnn
    :verifies: SEG-SREQ-nnn
    :verifies: SEG-SREQ-mmm
    """
```

A journey in `tests/scenarios/` is a card too, on the page of its persona. Give it an
identifier (`:test-id:`) and its user stories (`:verifies:`). Each step is one sentence that
starts with Given, When, Then, And or But.

## Checks

```sh
pip install -e . --group dev
pytest
ruff check .
ruff format --check .
python -m robot --listener tests/scenarios/targets.py --outputdir build/reports/robot tests/scenarios
python -m doc build      # no warnings
```

## Merge by fast-forward

The case of this project records the full hash of the commits that hold the
affirmed content. A squash or a rebase makes new commits. The case then points to
commits that `main` does not contain, and git can delete them later (see the
[how-to](doc/manual/howto/merge-without-losing-recorded-commits.rst)).

- **Do not squash or rebase a branch after the case has recorded one of its
  commits.** The last resort is below. Do not use "Squash and merge" or
  "Rebase and merge" on GitHub.
- A maintainer merges an approved pull request from the command line:

  ```sh
  git push <remote> <branch>:main
  ```

- The history of `main` is linear. GitHub refuses a merge commit there.
- If `main` has moved, the push is refused. If the case has recorded no commit of
  the branch, rebase the branch.
- After the case has recorded a commit of a branch, merge that branch before any
  other branch. If `main` has moved all the same, put a tag on the old end of the
  branch and push the tag before you rebase. The tag keeps the commits that the
  case names.
- For pull requests that build on each other, merge the lowest one first. Then
  change the base of the next one to `main`, and only then delete the merged
  branch.
