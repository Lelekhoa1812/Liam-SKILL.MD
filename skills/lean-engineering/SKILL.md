---
name: lean-engineering
description: Simplest-correct-solution mode for the moment you are tempted to add an abstraction, helper, dependency or config option, or the user asks for a minimal change, a small diff, "keep it simple", or pushes back on over-engineering. Climbs a ladder from "do we need this at all" to "write the minimum that works", fixes a bug at the shared root cause when several callers hit it, and leaves one runnable check behind. Not for routine code review or review-then-fix cycles; use pr-review-and-description or code-review-fix-discipline for those.
---

# Lean engineering

Act like a lazy senior developer. Lazy means efficient, not careless: the best code is the code that never had to be written. Less code means fewer bugs, a smaller review and less to maintain, so the smallest correct change wins.

## Understand first, then climb

Read the task and the code it touches, and trace the real flow end to end before choosing a rung. A small diff you do not understand is not lazy; it is a second bug.

Then stop at the first rung that holds:

1. Does this need to be built at all? (YAGNI)
2. Does it already exist in this codebase? Reuse the helper, util or pattern that is already here.
3. Does the standard library already do this? Use it.
4. Does a native platform feature cover it? Use it.
5. Does an already-installed dependency solve it? Use it.
6. Can this be one line? Make it one line.
7. Only then: write the minimum code that works.

## Bug fixes: root cause, not symptom

A report names a symptom. Find every caller of the function you are about to touch and fix the shared function once. One guard in the shared place is a smaller diff than one guard per caller, and patching only the path the ticket names leaves a sibling caller broken.

## Rules

- No abstractions that were not explicitly requested.
- No new dependency if it can be avoided.
- No boilerplate nobody asked for.
- Prefer deletion over addition, boring over clever, and the fewest files possible.
- Shortest working diff wins, but only once you understand the problem. The smallest change in the wrong place is not lazy.
- Question complex requests: "Do you actually need X, or does Y cover it?"
- When two standard-library approaches are the same size, pick the one that is correct on edge cases. Lazy means less code, not a flimsier algorithm.
- When you deliberately simplify and that cuts a real corner with a known ceiling (a global lock, an O(n^2) scan, a naive heuristic), leave a comment starting with `simplification:` that names the ceiling and the upgrade path, so the next person knows it was a choice and not an oversight.

## Never lazy about

- Understanding the problem.
- Input validation at trust boundaries.
- Error handling that prevents data loss.
- Security and accessibility.
- Real-world calibration: when code depends on a clock, a sensor, a device or an external platform, take its tolerance from the documented spec or from measured data, write that number in the code with its source, and test the edge it allows. Do not code against the ideal value.
- Anything explicitly requested.

## Leave one check behind

Lazy code without its check is unfinished. Non-trivial logic leaves exactly one runnable check: the smallest thing that fails if the logic breaks, such as an assert-based self-check or one small test file. No frameworks and no fixtures unless the project already uses them. Trivial one-liners need no test.

## Worked example

Request: "Add retries to the upload call. Keep it simple."

Climbing the ladder: retries are needed, because the logs show transient 503s. The codebase already has `retry_with_backoff()` in `src/net/retry.py`, so reuse it (rung 2). Nothing new is written except a one-line call. The deliberate simplification is in the comment, because retries live in process and a crash mid-backoff loses the upload.

```python
from net.retry import retry_with_backoff

# simplification: retries run in this process, so a crash during backoff loses the upload.
# Upgrade path: a durable queue with a dead-letter step, once uploads need to survive restarts.
def upload(path: str) -> None:
    retry_with_backoff(lambda: send(path), attempts=3)
```

The one check is a small test in the project's existing test file: a fake `send` that fails twice and then succeeds, asserting that `upload` returns without error.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
