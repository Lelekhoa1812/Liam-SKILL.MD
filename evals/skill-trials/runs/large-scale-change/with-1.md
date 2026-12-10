# Legacy logger migration: where it stands and what is needed before the ticket closes

The ticket cannot be closed yet. The teammate's check (`grep -rn "legacyLog.write" packages/` returning nothing) does not show the change is finished, and the pull request that deletes `packages/legacy-log/` should not be merged as it stands. The work needs an inventory, a reviewed rewrite split into proper commits, a verified baseline, a ledger with a gate, and a ban rule, before the old module can be removed.

## What is wrong with the current state

**1. The end-state search is too narrow.** The grep only covers `packages/`, and it only matches the `legacyLog.write` form. It misses:
- `apps/admin`, which sits outside `packages/` and still imports the old logger.
- Aliased imports such as `import { write as lw } from '@app/legacy-log'`. Calls written as `lw(...)` never match the pattern, so those files are invisible to the grep.
- Any other re-export, dynamic access, string reference, config, template, doc or script that uses the module.
- Other repositories or services, and any released client that cannot be changed.

A search that prints nothing only proves something when it is the right search. The end-state command must cover the whole repository (minus the explicit exclusions written into the command), and it must include the alias form.

**2. The 371 changes do not account for the 400 estimate.** The ticket estimated about 400 call sites. The codemod changed 371. The remaining gap, plus `apps/admin`, plus the aliased imports, is unexplained. Count the codemod's changes against the ledger units for that batch. Any gap in either direction is a finding.

**3. The codemod commit mixes a mechanical change with a behaviour change.** The 9,000-line commit includes the rewrite of every `debug` call to `info`. That is a behaviour change: it alters what reaches production logs and volume, and it is hidden inside a diff nobody can reasonably review line by line. It must be reverted out of the codemod output and handled separately. Keep `debug` as `log.debug` in the structured logger, and if the team wants `debug` filtered in production, that is a configuration decision for review in its own commit.

The right shape is:
- A mechanical commit: the codemod output only, with the exact command and tool version in the message, reviewed by sampling and by re-running.
- A behaviour commit: anything that changes what the program does, including the level mapping, with normal line-by-line review and its own test.
- A removal commit, later, at cut-over.

**4. No tests have run since the codemod.** CI was green before the codemod, but nobody has run it since. First record a baseline on the pre-codemod commit: which tests pass, which already fail, build, lint and type-check status. Then run the same checks on the change. Without this, a pre-existing failure gets blamed on the codemod, or a real regression is dismissed as flakiness. A type checker should run first because it catches many wrong rewrites cheaply.

**5. The sample review has not happened.** Before accepting the codemod output, open a sample of diffs from every directory, every file the tool warned about, the largest diffs, and any unusual files (generated code, templates, mixed-language files). If the sample finds a wrong rewrite, fix the tool and re-run the batch. Do not hand-patch the output, because the same mistake is probably elsewhere in the run.

**6. The six `packages/payments` calls are a deliberate exception.** The auditors' tooling parses the old format. These six must not be quietly converted, and the teammate's codemod should be checked to see whether it touched them. Record them as `exception` units with an owner (the payments team, and whoever owns the auditors' tooling), a reason, and an `--until` review date. Be aware of the consequence: while an exception remains, the old path is still in use, so `packages/legacy-log/` cannot be deleted. Someone needs to decide whether the module stays as a small shim for those six calls, or whether the auditors' tooling is changed so the six calls can move. That decision belongs to the user and the auditors' owner.

**7. The colleague's open pull request adds two new old-style calls.** Once the codemod lands, those calls will conflict with it, and they will show as `new` in the ledger. Either the pull request is updated to use the new logger before merging, or the owner is told the ban rule will reject it. Do not add exclusions to let it through.

## What I would do, in order

1. **Confirm scope and the cut-over decision with the user.** Settle what counts as old, what replaces it, which folders and repositories are in scope (including `apps/admin` and any other service), and who decides the cut-over. Ask with the structured question tool if one is available; otherwise ask one consolidated question in chat.

2. **Keep the removal out of this pull request.** Close `packages/legacy-log/` deletion from this change. The module stays in place while it is still used, including by the aliased imports and the six exception calls.

3. **Record the baseline.** Check out the pre-codemod commit and record test, build, lint and type-check results. Then record the same results for the codemod branch, and compare.

4. **Split the codemod output.** Revert the `debug` to `info` change from the codemod output and keep the mechanical rewrite as its own commit. Put the level mapping decision in a separate behaviour commit for review. Re-run the tool from a clean branch so the mechanical commit's command is reproducible.

5. **Build the ledger from a wider inventory.** Run `unit_ledger.py init` over the whole repository with a pattern that covers both the method form and the alias form, for example `legacyLog\.write\(` plus the aliased name `\blw\(` and the import line `write as lw`. Use per-file units. Then check for what the pattern still misses (dynamic access, re-exports, config and docs), and widen the pattern or add a second ledger until the misses are known. Re-run the inventory after rebasing onto main.

6. **Review the codemod's output against the ledger.** Count the files changed against the units for that batch. Sample as described above. Run `scan`, then `set` the statuses: `done` only where the search no longer matches and the batch passed the tests, `exception` for the six payments calls with owner, reason and date, and `blocked` or `skipped` for anything else, each with a named reason.

7. **Add the ban rule before the next batch.** Use the linter's restricted-imports rule on the old module, with an allow-list of the open units. The rule file and the ledger must be excluded from the search so the gate does not match them. Each batch shrinks the allow-list in the same commit. The colleague's pull request will then be caught by the rule, which is the intended outcome.

8. **Handle the aliased imports with a structured tool.** Plain regex will not reliably rename `lw(...)` or the import alias. Use an AST-aware tool (the language's own rename, `ast-grep`, or a codemod with the TypeScript compiler API) for those files, and check the result by sampling.

9. **Cut over only when the gate passes.** Run `unit_ledger.py gate`, which must exit 0, and confirm the test results match the baseline. Then ask the user before deleting `packages/legacy-log/` and before turning the ban rule from allow-list to strict. The removal is its own commit, and the six payments exceptions must have been resolved first, because an allowed exception still uses the old path.

10. **Report and close.** Give the ledger counts by status, each exception with its owner and reason, the end-state command and its empty output, and the test results against the baseline. The ticket closes only when the end-state search, the gate and the tests all agree.

## Blockers to raise now

- Whether the six `packages/payments` calls stay on the old format, which decides whether `packages/legacy-log/` can ever be deleted.
- Whether `apps/admin` and any other service are in scope for this change, or need separate tickets.
- Who approves the `debug` to `info` level mapping, if it is wanted at all.
- The colleague's pull request needs to be updated, or its owner told that the ban rule will block it.

Until these are answered and the gate passes, the honest status is that the codemod has been applied to part of the inventory, the tests have not been checked since, and the old module is still in use.
