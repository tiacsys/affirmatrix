# A case of the earlier format, with its history

`history.stream` is the git history of a small case that affirmatrix wrote **before the
format of a case changed**: one document for all review events, and the affirmed hash and
the state in the record of each edge. It is the output of `git fast-export`. To make the
case from it:

```
git init -b case case
git -C case fast-import < history.stream
git -C case checkout case
```

**Never make it again with newer code.** Newer code cannot write this format.

## What it holds

The case of the water-heater example in its first state, in five commits:

| Commit | Author | Date | Content |
|---|---|---|---|
| Start the case | Safety Manager | 2026-09-01 09:00 | schemas and context |
| Read the project into the case | Safety Manager | 2026-09-01 09:30 | 10 nodes, 9 edges |
| Affirm the refinements | Requirements Engineer | 2026-09-02 10:00 | 3 review events, with two different reasons |
| Affirm the code | Software Maintainer | 2026-09-03 11:00 | 3 review events |
| Affirm the tests | Test Engineer | 2026-09-04 12:00 | 3 review events |

The people and their affirmations are test data. They bind nothing.

## How it was made

With the code and the example of commit `d3fcf43`, the last one before the configuration and
the format changed: `workspace.py <directory> 1-start`, then `case init`, `case sync` and
`edge affirm`, with one `git commit` after each step.
