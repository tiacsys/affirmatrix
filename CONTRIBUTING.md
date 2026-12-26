# Contributing to affirmatrix

## Plan and issues

- Open work is an [issue](https://github.com/tiacsys/affirmatrix/issues). An
  issue states the problem, a proposal, and how to know that the work is done.
- A milestone is one iteration. Its parent issue states the goal, the order of
  the work and the state. Comment there if you disagree with the plan.
- Write for a reader who knows the manual and nothing else. Name requirements
  and decisions by the identifiers in this repository, such as `SEG-SREQ-109` or
  ADR-0010.

## A change

1. Requirements come first. A change of behaviour starts in
   `doc/requirement-specification/`.
2. Acceptance tests come next, in `tests/specification/`. The docstring of a test
   is its specification. Mark a test that cannot pass yet as a strict expected
   failure.
3. The code follows and removes the marks. Unit tests are in `tests/unit/`.
4. Sign off each commit (`git commit -s`).

## Checks

```sh
pip install -e . --group dev
pytest
ruff check .
ruff format --check .
python -m robot --outputdir build/reports/robot tests/scenarios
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
