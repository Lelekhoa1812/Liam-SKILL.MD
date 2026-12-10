# Rewriting, batching and cut-over

Read this when choosing how to make the edits, checking what a tool did, building the bridge between old and new, adding the ban rule, or shaping commits.

## Choose the rewrite tool

Use the most structured tool that can express the change.

1. **The language's own refactoring or codemod tooling**, which parses the code: an IDE or language-server rename, a codemod framework for the language, or a structural search-and-replace tool (for example `comby`, `ast-grep` or `semgrep --autofix`). It understands scope, imports and string literals, so it does not rename a word inside a comment or a different symbol with the same name.
2. **A small script over the syntax tree**, using the language's own parser (for example Python's `ast` with a careful re-printer, or the compiler API of the language). Worth writing when the change needs a decision per call site, such as mapping old log levels to new methods.
3. **Regex search-and-replace**, only for changes that are truly textual (a config key, a string constant) and only with a pattern you have tested against the inventory.
4. **Hand edits** for the residue the tools cannot express. Each one is a unit in the ledger like any other.

Whatever the tool, run it on a branch, never straight onto the main branch, and keep its exact command and version in the commit message so the batch can be re-run after a rebase.

## Review the tool's output

A tool's consistency cuts both ways. Before accepting a run:

- Count: files the tool changed against units in the ledger for that batch. A gap either way is a finding.
- Sample: open a few diffs from every directory, every file the tool warned about, the largest diffs, and any file with unusual shape (generated code, very long files, files with mixed languages such as templates).
- Re-scan: `unit_ledger.py scan` after the run. Units the tool claimed but that still match are what it could not handle.
- Build and test the batch. A type checker catches many wrong rewrites cheaply; run it before the slower tests.

Record what the sample found. If it finds one wrong rewrite, fix the tool and re-run the batch rather than patching the output by hand, because the same mistake is almost certainly elsewhere in the run.

## Keep old and new working side by side

Pick a bridge so that each batch merges on its own and the system works at every commit:

- **Adapter**: the new interface implemented on top of the old one, or the reverse, so callers can move one at a time.
- **Re-export or alias**: the old name points at the new implementation for the duration, then is removed.
- **Flag**: the new path behind a runtime switch when the change alters behaviour and must be turned on gradually or turned off fast.
- **Front door**: for a port or a service extraction, a single entry point that sends converted routes or commands to the new code and everything else to the old.

Write down the bridge's removal condition when you add it (usually "gate passes and the exceptions are gone"). A bridge without one becomes permanent.

## Block new old-style usages

Add the rule after the inventory, before the first large batch.

- Use the project's linter where it can ban an import, call or name (most can, through a restricted-imports or restricted-syntax rule), or a CI step that runs the end-state search with an allow-list.
- The allow-list is the open units in the ledger. Each batch removes its units from the list in the same commit, so the list only shrinks.
- The rule itself contains the old name. Exclude the rule's own file and the ledger from the search, or the gate will find them.
- At cut-over, with the user's yes, drop the allow-list down to the allowed exceptions.

## Batches

- Size a batch so one reviewer can read the behaviour changes in it in one sitting. Mechanical changes can be larger because they are checked by sample and by tests, not line by line.
- Group by directory, package or owning team, so one owner reviews one batch and the per-directory report shows progress.
- Take the riskiest path first while the change is still small: the hot path, the module with the least test cover, the call sites the tool cannot handle. Problems found there change the plan; found last they stall it.
- Every batch: run the tool, review the sample, build, test, `scan`, `set` the statuses, shrink the allow-list, commit.

## Commits

- **Mechanical commit**: the tool's output only, with the command that produced it. Reviewers check it by re-running or sampling.
- **Behaviour commit**: anything that changes what the program does (a default, a log level, an error message, a timeout). It gets a normal line-by-line review and its own test.
- **Removal commit**: deleting the old implementation and the bridge, at cut-over.

Never mix them. A behaviour change hidden in a 9,000-line mechanical diff is a change nobody reviewed, and a revert of the mechanical part takes the behaviour change with it.

## Recovery

- A batch that breaks something: revert that batch's commits, set its units back to `pending` with the reason, fix the tool or the bridge, and re-run. The side-by-side bridge is what makes this a revert instead of an outage.
- A batch that keeps failing the same way: stop. Write down which assumption the failure disproves before trying again, and ask the user if the design needs to change.
