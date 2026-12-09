# Diff file ledger, behaviour changes and the fact check

Read this when the target is a diff, pull request or commit range that touches more than one file, before any lens starts and again when you write the report. Read the last section when the target is a written plan instead.

A review that silently skips files reads as a review of everything. On a long diff the files that get dropped are usually the dull-looking ones, and those are where a config default or a deleted check hides. The ledger makes every file's fate visible, so the reader knows exactly what the findings cover.

## Contents

- Read the diff as plain text
- The ledger
- Allowed skip reasons
- What to look for while reading
- Fact check before reporting
- Report order
- Plan reviews: restate each section

## Read the diff as plain text

Repository settings can change what `git diff` prints. An external diff driver or a text conversion filter can rewrite the patch or run a program on your behalf, and colour codes break quoting. Path arguments can also be read as pathspec magic: a file named `:(exclude)x` is a filter, not a file, unless you say otherwise. So always pass:

```sh
git --literal-pathspecs diff --no-ext-diff --no-textconv --no-color <base>...<head> -- '<path>'
```

- List the files first with `--name-status` and, separately, `--numstat` (sizes) on the same range. Each row of that list becomes one ledger row.
- For a working-tree review, list staged changes (`--cached`), unstaged changes and untracked files (`git ls-files --others --exclude-standard`) as separate rows. What is staged is what gets committed, even if the working copy has since changed back.
- **Renames.** A row such as `R087 old/path new/path` must be read with both paths in the same command: `-- '<old>' '<new>'`. Read with the new path alone, the file looks brand new and any check that was dropped during the move disappears from view. If either path is a directory, check the `--name-status` output for that selection: it must list only the rename pair, because a directory path also matches every file under it.
- If the list comes back empty when you expected changes, list again with the range spelled out before you report "nothing to review". An empty list usually means a wrong range, not an empty change.

## The ledger

Keep one row per changed file. Every row ends in exactly one of two states:

| Path | Change | +/- | Outcome |
| --- | --- | --- | --- |
| `src/billing/retry.py` | M | +42 / -9 | reviewed |
| `assets/logo.png` | M | binary | skipped: binary |
| `.env.production` | A | n/a | skipped: secret-bearing path, not opened |
| `src/legacy/export.py` | D | +0 / -210 | skipped: deleted (old side read for removed guards) |

A row may not stay open when the report is written, and a file may not be absent from the table. When a lens finishes with a file, mark that row; a file is not reviewed because a neighbouring file was.

## Allowed skip reasons

Use only these. Anything else ("looked like boilerplate", "ran short of time") means the row is still open.

- **binary**: git reports the file as binary.
- **secret-bearing path**: `.env` or any `.env.*` file other than an example or template (`.env.example`, `.env.sample`, `.env.template`), private key files (`id_rsa`, `id_ed25519` and the like, `*.pem`, `*.key`), and credential files such as `.netrc`, `.npmrc` or `.pypirc`. Do not open these at all, not even to check whether they hold a secret: once the content is in a lens's context it can reach a finding, a log or a report. Record the path only. If the change adds such a file to the repository, that fact is itself a finding.
- **user-excluded**: the user or the project's review settings name the path or pattern. Quote the pattern in the row.
- **deleted**: the file is gone, so there is no new code to review. Still read its old side for context, because a deleted file can take a check, an export or a caller's dependency with it.
- **too large**: not a reason to skip. Write the diff to a temporary file outside the repository, read it in chunks from start to end, then delete the temporary file. Only if the diff cannot be produced after a retry does the row become `skipped: diff could not be read (<error text>)`.

## What to look for while reading

- **Deleting a guard counts as a finding if the path behind it is still live.** Comments on deleted lines are normally out of scope, but a deleted validation, permission check, bounds check, lock or error branch is a change in behaviour. Read forward from the removal: if the path it guarded is still reachable, report it with the old-side lines as evidence.
- **Behaviour changes are recorded separately from defects.** For each file, ask which existing caller, script or user workflow now gets a different result. A renamed option, a changed default, a field no longer returned, a new error code, a moved side effect: record what happened before, what happens now and where. Many of these are intended. They still belong in the report, because the people upgrading need to know even when nothing is wrong.

## Fact check before reporting

When the diff spans several files, or whenever findings are about to be posted, check the findings against the diff. The checker sees the diff and the findings only, not the rest of the codebase, so it knows less than the lens that wrote them. That gap sets the rule: the two possible mistakes are not equal. A wrong finding kept costs a reader a minute. A right finding dropped is a defect nobody will hear about.

So in this pass, set a finding to `false` on the strength of the diff only when:

- the code it describes is not in that file's diff at all (it discusses a function body in a file that only calls the function, or a removal that did not happen); or
- a single line of the diff directly contradicts its central claim (it says a check is missing and the diff adds that check; it calls a setting fixed in code while the diff loads that setting from configuration). Cite that line.

Everything else stays as it was: "I cannot confirm it", "minor", "I would not have raised it", or a wrong line number on a correct claim. Fix the location and keep the finding.

Never discard on the diff alone when the finding is about:

- memory safety: sizes, bounds, off-by-one, null or freed references;
- concurrency: locks, atomics, ordering, shared state across threads or processes;
- compatibility: a public signature, wire or file format, default, or error path that callers rely on;
- a behaviour change from the section above.

These are where a confident wrong dismissal costs most. Keep them at `probably-real` and settle them by running the code or opening the callers, as in [triage-and-routing.md](triage-and-routing.md#verdicts).

## Report order

1. **Coverage**, first: total files, reviewed, skipped, and each skip with its reason. Example: `Coverage: 14 of 16 files reviewed. Skipped: assets/logo.png (binary), .env.production (secret-bearing path, not opened).` A reader who sees the coverage line first knows how far to trust everything below it.
2. **Findings**, by verdict and route as in SKILL.md.
3. **Behaviour changes**, as their own section: the workflow affected, before, after and location. Say where you are unsure. Leave the section out when nothing changed for any caller.

## Plan reviews: restate each section

When the target is a plan or a spec rather than code, the ledger has one row per section. Before listing findings on a section, write one or two sentences in your own words saying what it commits the builder to do. A section you cannot restate is a blocker finding, even when every term in it is defined: it means the decision it pretends to record has not been made, and whoever builds it will make that decision silently. Route it as `intent_gap` when the user must choose, or `bad_plan` when the plan contradicts itself.
