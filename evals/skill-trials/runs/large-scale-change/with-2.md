# Where the legacy logger migration stands

The ticket should not be closed yet, and the pull request should not delete `packages/legacy-log/` in its current form. The grep that returned nothing does not prove the change is finished. It only proves that one pattern, in one folder, returns no matches after a codemod that has not been tested or reviewed.

## Why "grep returns nothing" is not the end state

The end state has to be a search that must print nothing, run across the whole repository, with its exclusions written into the command. The teammate's search covers `packages/` only, so it misses the following:

- **`apps/admin`** imports the old logger and sits outside the search root.
- **Aliased imports.** `import { write as lw } from '@app/legacy-log'` produces calls like `lw(...)`, which `legacyLog\.write\(` cannot match. The grep is blind to these by construction.
- **The six `packages/payments` calls.** The auditors' tooling parses the old format, so these were deliberately left alone. They should still match the old pattern. If the grep really returns nothing, then either those six calls were converted (which would break the auditors' parser) or the pattern or exclusions are hiding them. Either way, that needs checking before anyone relies on the output.
- **Dynamic and string references.** Anything like `legacyLog['write']`, config files, docs, scripts or generated code has not been looked for.
- **The colleague's open pull request** adds two new `legacyLog.write` calls. Those calls would fail any real end-state check, and the ban rule does not exist yet to stop them.

The inventory is therefore incomplete. The ticket estimated about 400 call sites, the codemod changed 371, and the remaining gap has not been explained. That gap is the first thing to resolve, because every later count depends on it.

## Problems with the codemod run

1. **A behaviour change is hidden in a mechanical commit.** Turning every `debug` call into `info` changes what production emits and what gets filtered out. It may also raise log volume, cost and the chance of personal data reaching logs. It needs its own commit, its own line-by-line review and its own sign-off. Right now a revert of the mechanical part would also revert that change, and nobody has reviewed it. The fix is to revert the level mapping, then decide the mapping per call site (or per level) in a separate reviewed behaviour commit if the team wants it at all.
2. **A 9,000-line single commit cannot be reviewed.** Split the work into batches, grouped by package or owner. Keep the codemod output as a mechanical commit with the exact command recorded in its message, and keep behaviour changes separate.
3. **Nothing has been sampled.** Before accepting the run, check a few diffs from each package, every file the tool warned about, the largest diffs, and any file with unusual shape such as templates or mixed-language files. Count the files the tool changed against the ledger rows. If the sample shows a wrong rewrite, fix the tool and re-run the batch rather than hand-patching the output.
4. **Nothing has been tested since the codemod.** CI was green before the change, but that is not a baseline for the current state. Record the baseline properly (which tests pass or fail, build and lint status, and timings if speed could change), then run the build, type checker and tests on a branch with the codemod applied. A type checker is a cheap first check for wrong rewrites. Any regression is then measured against that baseline rather than against "it was green once".

## What I would do, in order

1. **Revert the `debug` to `info` change** out of the mechanical commit. Put any level decisions in their own behaviour commit that a person reads line by line.
2. **Run the codemod on a branch and split the result into batches** by package, with the mechanical commit separated from behaviour commits. Do not merge a single 9,000-line change.
3. **Build the inventory and the ledger properly.** Use `unit_ledger.py init` (in the skill's `scripts/` folder) with a pattern and roots covering the whole repository, including `apps/`. Add the alias case: resolve `write as <name>` for each file that imports it, then match those local names too, or ban the import path instead. Banning the import path with a restricted-imports lint rule catches every call form, including re-exports, and is simpler to trust than a call-site grep. Use per-file units, then `scan` after each batch and `set` each unit's status with a reason.
4. **Treat the six payments calls as exceptions, not as finished work.** Give each one an owner (the payments team or whoever owns the auditors' integration) and a review date with `--until`. Also ask the auditors' owner whether the parser can move to the new format. The exception keeps the old path alive, so `packages/legacy-log/` cannot be deleted while those calls remain.
5. **Add the ban rule before the next large batch.** Use the project's linter (for example `no-restricted-imports` on `@app/legacy-log`) with an allow-list of the open units, and have it fail CI for anything outside that list. This stops the colleague's two new calls from landing, and it is the point at which the count can only go down. The colleague's pull request should be asked to migrate its two calls to the new logger before it merges, and the scan must be re-run after rebasing onto main because the branch has never seen the ledger.
6. **Keep a side-by-side bridge.** Make `@app/legacy-log` a thin adapter over the new logger, so `apps/admin`, the aliased imports and the payments exceptions keep working while batches merge one at a time. Write down its removal condition now: "the gate passes and the exceptions are gone". A bridge without that condition stays forever.
7. **Work through the batches**, starting with the riskiest path (the module with the least test cover, or the calls the tool cannot handle), since problems found early change the plan. After each batch: build, test against the baseline, `scan`, update statuses, shrink the allow-list, commit.
8. **Name the long tail.** Anything not converted gets `blocked` (with what it waits on), `skipped` (with an owner, still open) or `exception` (with an owner, a reason and a date). Nothing is "a few left for later".
9. **Cut over only with explicit sign-off.** When `gate` passes and the tests match the baseline, ask before deleting `packages/legacy-log/` and before turning the ban rule from allow-list to strict. Make the deletion its own commit. Do not delete the old implementation in this pull request.
10. **Close the ticket only when** the whole-repository end-state search prints nothing outside the approved exceptions, `gate` passes, the tests match the baseline, and the auditors' position on the payments calls is recorded.

## Summary for the ticket

- Status: not done. The end-state search is incomplete (it misses `apps/admin` and the aliased import), the codemod's output is unreviewed, a behaviour change is bundled in, and tests have not been run since the codemod.
- Open items: the unexplained gap between about 400 estimated and 371 changed call sites; six deliberate exceptions in `packages/payments` that the grep result contradicts; two new old-style calls in the colleague's pull request.
- Do not merge the pull request as it stands. Split it, revert the level change, and add the ban rule and the bridge first. Then carry the migration through the batches, with the deletion left to a separate, approved cut-over.
