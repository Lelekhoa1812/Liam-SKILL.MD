# Pitfalls and upkeep

Read this when recording an agent's mistake, refreshing instruction files after code changes, or auditing an old file.

## Record a mistake when it happens

Capture it in the session where it happened, while the evidence is at hand. Write down:

- the date;
- what the agent did and what it should have done, as an instruction;
- why the wrong move looked right (the trap), in a clause;
- the evidence: a pull request, issue, commit, review comment or transcript.

```markdown
## Known pitfalls

- 2026-05-02: run `pnpm --filter web test`, not `pnpm test` at the root; the root script only runs the docs linter, so a green run proved nothing (PR #318).
- 2026-06-19: regenerate the client with `make openapi` after editing `api/schema.yaml`; CI compares the generated files and fails otherwise (CI run on commit 4f2a9c1).
```

Then decide:

1. Is there already a line covering it? Sharpen that line instead of adding one.
2. Is it the first time? Note it in the pull request or task log. A repeat, or one costly occurrence, earns a line.
3. Can a check prevent it? Propose the check first (a CI step, a hook, a test). The line stays until the check is live, then shrinks to a pointer or goes.
4. Is it a command mistake? Put the exact working command in the Commands section rather than under pitfalls.

A trap found by reading code, with no mistake behind it, is a question for the maintainer, not a line. Repositories are full of things that look dangerous; only observed behaviour predicts which ones agents actually hit.

## Refresh after the code changes

Instruction files rot as the code moves. Refresh after a rename, a tooling change, a new package or a change of test runner:

1. Note the commit the file was last verified against (keep it in a comment at the top: `<!-- verified 2026-06-19 against 4f2a9c1 -->`).
2. List what moved since then: `git log --diff-filter=DRM --name-status <commit>..HEAD`. Check every path and command the file names against that list.
3. Run the linter. `missing-path` and `missing-script` findings are the stale lines.
4. Re-check each caveat: a test suite may have become quick, or the bug behind a workaround may be fixed.
5. Update the verified commit.

Change the instruction file in the same pull request as the code change that makes a line false. That is the cheapest moment, and the reviewer sees both.

## Audit an old file

Go through every line and ask whether removing it would change what an agent does. Lines that fail get fixed, moved behind a trigger, turned into a check, or deleted on a named ground (see [what-earns-a-line.md](what-earns-a-line.md#the-ledger)). An audit ends with a file the same size or smaller.

Do not retire a policy or pitfall because nothing has gone wrong lately. A rule that works prevents the failures that would show it is needed. It goes when the thing it guards is gone (the folder deleted, the tool replaced) or when the user retires it.

Respect what people wrote. Every rule in a hand-written file was probably paid for by watching an agent fail. Keep its wording where it works, and show the user where each rule went.

## Contradictions across files

Two live instructions that disagree are a defect even if each is right somewhere. Resolve by:

- scoping each to its folder ("In `web/`: ...", "In `api/`: ..."), when both are true in different places;
- keeping the one that matches the repository (the config, the CI, the scripts) and deleting the other with the evidence, when one is stale;
- asking the user, when the repository does not settle it.
