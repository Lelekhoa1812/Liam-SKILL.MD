## Where this stands

The ticket should not be closed yet, and the proposed pull request should not delete `packages/legacy-log/`. The grep result is misleading, the codemod has introduced behaviour changes beyond the migration, and several known call sites are outside the search. The migration is partly done, but it is not verified.

## Why the grep result does not prove the migration is complete

`grep -rn "legacyLog.write" packages/` only finds call sites written in that exact form. It misses:

- **`apps/admin`**, which sits outside `packages/` and still imports the old logger. Any search has to cover the whole repository, not just `packages/`.
- **Aliased imports** such as `import { write as lw } from '@app/legacy-log'`. Calls appear as `lw(...)`, so the literal string never shows up. Search for the module specifier `@app/legacy-log` as well as the method name.
- **Other access patterns**, such as re-exports, dynamic access, or `legacyLog` passed around as a value.

A zero-result grep only means the literal pattern is gone. It says nothing about whether the module is still imported.

## Problems with the codemod itself

1. **A 9,000-line single commit is hard to review or bisect.** If a regression appears later, nobody can tell which of the 371 rewrites caused it. Split it by package or by module, and keep the mechanical rewrite separate from any semantic change.
2. **Changing `debug` to `info` is a behaviour change, not a format change.** It alters what reaches production logs, which can flood log storage, change alerting, and break anyone relying on the level. Debug messages should stay at debug level, or any level change should be a deliberate, reviewed decision. The `debug` to `info` rewrites need to be reverted and handled separately.
3. **Regex rewriting of TypeScript is fragile.** Multi-line calls, string literals containing `legacyLog.write`, template strings, comments, and calls whose arguments are variables or expressions can all be mangled. The `(level, msg)` to `log.<level>(msg, fields)` mapping also needs to handle a dynamic `level` argument, which a regex cannot resolve. A codemod should use the TypeScript compiler API or a tool such as ts-morph, or be validated against the type checker.
4. **The new `fields` argument is an assumption.** The old call had no structured fields, so the codemod must have invented them or left them empty. Check that the fields are meaningful and that no sensitive data has been added to logs.

## Known exceptions and open work

- **Six calls in `packages/payments` must stay on the old format.** The auditors' tooling parses that format. Those calls cannot be removed with the old logger, so `packages/legacy-log/` cannot be deleted while they exist. Either keep a narrow compatibility path for those calls, or agree with the auditors and their tooling on a format change, with a documented date and tests. Record the exception in the ticket so it is not lost.
- **The colleague's open pull request adds two new `legacyLog.write` calls.** Once the old logger is removed, that PR will break on merge. Tell the author now, ask them to use the new logger, and consider a lint rule (for example an `no-restricted-imports` or `no-restricted-syntax` rule) to stop new uses of the old API from merging.
- **The codemod has not been checked against the test suite.** CI was green before the change and nobody has run it since. Before anything else, run the full type check, lint, unit, and integration tests on the branch, and fix failures as they show up.

## What I would do before closing the ticket

1. **Freeze the scope.** Revert the `debug` to `info` changes. Keep the migration commits separate from any other changes.
2. **Inventory the remaining usage across the whole repository.** Search for `legacyLog`, `legacy-log`, and the `@app/legacy-log` import path in all packages and apps, including aliased imports. Record the count and location of each remaining call and the reason it remains.
3. **Run the full verification on the branch.** Type check, lint, and all tests. Compare against the state before the codemod. Investigate any test that changed behaviour, not just tests that fail.
4. **Review a sample of the rewritten call sites by hand**, especially multi-line calls, dynamic levels, and anything in critical paths such as payments. Confirm the logged messages and fields still make sense.
5. **Resolve the payments exception** with the auditors, or document it as an explicit, owned exception with a removal plan.
6. **Migrate `apps/admin` and the aliased imports**, then rerun the checks.
7. **Handle the open pull request.** Ask the colleague to switch to the new logger before merge, or rebase it after the migration lands.
8. **Add a guard.** A lint rule that blocks the old import and method, so the count cannot grow again.
9. **Delete `packages/legacy-log/` only in a separate, final pull request**, after the inventory shows no remaining imports (including the payments exception, if it is resolved), the build and tests pass, and the import search returns nothing across the whole repository.
10. **Close the ticket** only when the deletion has merged, the exception is either removed or formally accepted, and the open pull request is migrated. Record the actual number of call sites changed, since the ticket's estimate of about 400 is not a measure of completion.

## Summary

The migration is not complete and is not verified. The teammate's plan would delete a module that is still in use, would ship an unreviewed production log-level change, and would break an open pull request and the auditors' tooling. Revert the `debug` change, split and verify the rewrite, inventory the whole repository, handle the exceptions explicitly, and delete the old package only in a final, separate change.
