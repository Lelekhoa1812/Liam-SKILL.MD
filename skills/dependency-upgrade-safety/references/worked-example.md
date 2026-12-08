# Worked example: upgrading example-lib across a major version

This example upgrades `example-lib` from 2.4.1 to 3.0.0 because a security advisory names 2.x. Commands use placeholders and examples only; substitute the project's own tools.

## 1. State the reason and target

- Current: `example-lib` 2.4.1, used in the HTTP client module and two background jobs.
- Advisory: a request-smuggling issue in the retry path, affecting 2.0.0 to 2.4.4. The fix ships only in 3.0.0. No 2.x backport exists.
- Target: 3.0.0, the lowest version that fixes the advisory. 3.1.x exists, but nothing in the project needs it, so it is not taken.

Why the lowest version: each extra version adds changes to read and test. Taking 3.1.x would be a second decision with no reason behind it.

## 2. Read the notes for every version crossed

The 3.0.0 migration guide lists three breaking changes:

- `retry()` is renamed `withRetry()`. The old name is removed.
- The default timeout changes from none to 30 seconds.
- The minimum Node version rises from `<old-major>` to `<new-major>`. Versions below `<new-major>` are no longer supported.

The patch releases 2.4.2 to 2.4.4 are part of the same jump, so their notes are read too. They are short and contain no breaking changes. If the target had been 3.2.0, the notes for 3.0.0, 3.1.0 and 3.2.0 would each need reading, in order.

Search result for the project: `grep -rn "retry(" src/` finds two call sites, both in the HTTP client module. The background jobs do not call it.

## 3. Record the baseline

Before editing:

- `<test-command>`: 214 passed, 0 failed.
- `<lint-command>`: clean.
- `<build-command>`: succeeds.

Recorded so that later failures can be compared with this state.

## 4. Make the change

Edit the manifest from `"example-lib": "^2.4.1"` to `"example-lib": "^3.0.0"`, then run the project's install command to regenerate the lockfile.

## 5. Review the lockfile diff

The diff shows:

| Package | Before | After | Note |
|---|---|---|---|
| example-lib | 2.4.1 | 3.0.0 | direct, intended |
| example-retry | 1.2.0 | 2.0.0 | transitive major |
| example-backoff | (absent) | 1.0.0 | new transitive package |

Review:

- `example-retry` 2.0.0 is pulled in by `example-lib` and is not imported by the project. The project does not import it directly, so the only exposure is through `example-lib`.
- `example-backoff` is new. Its registry entry shows the same publisher as `example-retry`, and it has no install script. Accepted.
- No registry source or integrity hash changed for an existing package.

## 6. Run the checks and fix what broke

`<test-command>` now gives 3 failures and `<build-command>` fails:

1. Build error: `retry` is not exported. Fix: rename the two call sites to `withRetry`. This is the rename from the notes, not a guess.
2. Test failure: a timeout test expects a request to hang without limit. Under 3.0.0 the 30-second default applies. Decision: keep the new 30-second default, because the old "no timeout" behaviour was the reason the background job could hang. Set the value explicitly in the client configuration so the behaviour is visible in code, and flag it in the report for reviewer agreement. The test was updated to assert the explicit value, not deleted.
3. Test failure: the CI image runs Node `<old-major>`, which 3.0.0 does not support. Fix: update the CI image to Node `<new-major>` in a separate commit, outside this change. It is recorded as a prerequisite rather than hidden in the upgrade.

After these changes: `<test-command>` 214 passed, `<lint-command>` clean, `<build-command>` succeeds.

## 7. Commit and write the rollback

Commits, in order:

1. CI image update to Node `<new-major>` (prerequisite, merged first).
2. Upgrade: manifest, lockfile, the two call-site renames, and the explicit timeout. The build cannot pass without the renames, so they travel with the lockfile change. The commit message says so.

Rollback note in the pull request:

- Revert commit 2. This restores 2.4.1 and the old lockfile together, and the call sites return to `retry()`.
- Redeploy the previous artifact if the new version has already shipped.
- One-way change: none. The library writes no stored data in a new format. If it did, the rollback would need a migration plan before merge.

## 8. Report

- Versions: example-lib 2.4.1 to 3.0.0; example-retry 1.2.0 to 2.0.0 (transitive); example-backoff added (transitive).
- Checks before: 214 passed, lint clean, build ok. After: same, with the timeout test updated.
- Behaviour change: default timeout now 30 seconds, set explicitly. Reviewer to confirm.
- Not verified: the background jobs were not run against a live queue; the retry behaviour under real request-smuggling conditions was not tested.
