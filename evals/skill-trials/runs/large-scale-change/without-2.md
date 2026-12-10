# Where the legacy logger migration stands, and what has to happen before the ticket closes

The ticket should not be closed, and `packages/legacy-log/` should not be deleted in this pull request. The grep returning nothing is not evidence that the migration is finished. Several things are still outstanding, and the codemod itself introduced a behaviour change that has not been tested.

## What the grep does and does not prove

`grep -rn "legacyLog.write" packages/` only finds the literal string `legacyLog.write`. It misses at least three cases:

- **Aliased imports.** Some files use `import { write as lw } from '@app/legacy-log'`. Calls appear as `lw(level, msg)` and contain no `legacyLog.write` text, so the grep cannot see them.
- **Other packages and apps.** The grep only covers `packages/`. `apps/admin` still imports the old logger, so the search has to cover the whole repository, not one folder.
- **Anything else that references the module.** Re-exports, dynamic imports, and any `require` of `@app/legacy-log` need checking too.

A better check is to search for the import path itself (`@app/legacy-log`, and any relative imports into `legacy-log`) across the whole repo, then confirm the package has no remaining consumers. The TypeScript compiler will also flag missing exports once the package is removed from the dependency graph, which is a stronger signal than grep.

## The codemod has changed behaviour, not just syntax

Turning every `debug` call into `info` is a behaviour change, not a mechanical migration. Production filters out debug, so every one of those calls now emits output in production that did not before. That affects log volume, cost, any alerting or dashboards keyed on info-level lines, and possibly PII or noise exposure. This has to be reverted to the original level (`debug` maps to `log.debug`) and the level mapping checked against the old logger's semantics for every call site. It should not ride along silently in a migration commit.

## The 9,000-line single commit

One large commit with a regex-driven change is hard to review and hard to bisect. The 371 changes also include the unintended level change above, so a reviewer cannot easily spot it. The better approach is to split the work:

1. Revert the codemod's level changes first, or land them as a separate commit with a clear explanation.
2. Migrate by package, so each change set is reviewable and can be reverted independently.
3. Keep the codemod output in its own commit, separate from any manual fixes.

## Remaining call sites and deliberate exceptions

- **Six calls in `packages/payments`** were deliberately left on the old format because the auditors' tooling parses it. These must not be swept up by a later "finish the migration" pass. They need an explicit decision: either keep `legacyLog.write` there and keep `legacy-log` alive for that path, or move the auditors' parser to the new format with their agreement and a tested cutover. Either way, that is a decision for the owners of the audit tooling, and the ticket should record it.
- **The colleague's open pull request** adds two new `legacyLog.write` calls. Once this migration lands, that PR will reintroduce the old API and will break or need rework. Ask the author to move those calls to the new logger before merge, or agree a rebase plan. A lint rule that bans `legacyLog.write` and imports of `@app/legacy-log` (for example via `no-restricted-imports` in ESLint) would stop new usages from appearing again.
- **`apps/admin`** still imports the old logger, so it is not done.

## Tests and CI

CI was green before the codemod, and nobody has run the tests since. A green build now means nothing for this change. Before any merge:

- Run the full test suite and type check across the monorepo, including `apps/`.
- Check for tests that assert on log output or on log levels, since the debug-to-info change could break them or hide regressions.
- Run a build of each app and package to catch import and export breakage.
- If the structured logger has a different field shape or async behaviour, run a smoke test in a staging-like environment and compare log output with the old format for a sample of paths.

## What I would do, in order

1. Do not merge the 9,000-line commit or delete `packages/legacy-log/` in this pull request.
2. Reverse the `debug` to `info` change and confirm the level of every call site against its original.
3. Search the whole repository, not just `packages/`, for `legacyLog`, `legacy-log`, and the aliased `write as lw` pattern. Include `apps/admin`.
4. Migrate `apps/admin` and any aliased imports, using the TypeScript compiler and the package's import path as the source of truth.
5. Decide the six `packages/payments` calls with the auditors' tooling owners. Record the decision in the ticket.
6. Ask the author of the open pull request to use the new logger, and add a lint rule to block the old API.
7. Run the full build, type check and test suite, and treat the result as a new baseline because CI has not run since the codemod.
8. Split the work into reviewable, package-scoped commits, and merge them after review.
9. Only when the old module has zero consumers across the repo (verified by the compiler and the import-path search), remove `packages/legacy-log/` in a separate commit, and close the ticket.

## Summary

The migration is not finished. Known blockers are the aliased imports, `apps/admin`, the six deliberate payments exceptions, the colleague's pull request, the unintended debug-to-info change, and an untested codebase since CI last ran. The ticket should stay open until the old module has no consumers, the tests pass on the migrated code, and the audit-format decision is recorded.
