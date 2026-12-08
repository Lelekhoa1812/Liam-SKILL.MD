---
name: dependency-upgrade-safety
description: Upgrade one dependency safely by reading the changelog and breaking-change notes between the current and target versions, moving one package or one major at a time, isolating lockfile changes, running the project's checks before and after, reviewing transitive changes, and writing a rollback plan. Use when the user says "upgrade", "bump", "update this package", "new major version", "lockfile changed", "automated update PR", or "security advisory in a library". Do not use to fix an unrelated bug by upgrading, to add a new dependency (use lean-engineering first), or for runtime or language version migrations, which need their own plan.
---

# Dependency upgrade safety

An upgrade changes code you did not write, so it needs the same evidence as any other change. Most upgrade breakage comes from three habits: skipping the breaking-change notes, jumping several major versions at once, and merging lockfile churn nobody reviewed. This skill prevents those three.

## When to use

- The user asks to upgrade, bump or update one package.
- An automated update pull request or a security advisory names a package the project uses.
- A lockfile changed and the user wants the change checked before merging.

Not for: a bug that happens to be in a library (reproduce it first with `bugfix-with-failing-test`), adding a dependency that does not exist yet, or moving the language runtime or platform version.

## Checklist

- [ ] **State the reason.** Security advisory, end of life, a feature you need, or a fix that is in the target version. If the only reason is an unrelated bug, stop and fix the bug directly.
- [ ] **Read every breaking-change note** between the current and target versions, including each intermediate major or minor.
- [ ] **Record a baseline.** Run `<test-command>`, `<lint-command>` and `<build-command>` before changing anything. Write down any failures that already exist.
- [ ] **Move one package, one major step at a time.**
- [ ] **Change the version constraint** in the manifest, then regenerate the lockfile with the project's own tool, for example `<install-command>`.
- [ ] **Review the lockfile diff** for transitive changes (see below).
- [ ] **Run the same checks again.** Fix only what the upgrade broke.
- [ ] **Commit the dependency change alone** when the build still passes. If the build needs code changes to pass, say so in the commit message.
- [ ] **Write the rollback note**: previous version, the commit that reverts it, and any one-way data change.
- [ ] **Report** the versions, the checks run before and after with results, and what was not verified.

## Workflow

1. **Establish the reason and the target.** Name the current version, the target version and why the target was chosen. Pick the lowest version that fixes the problem, not the newest one.
2. **Read the notes.** Open the changelog, release notes and migration guide for every version between current and target. Search them for "breaking", "removed", "renamed", "default changed", "minimum version", and "drops support". Why: most breakage is announced in these notes, and a version skipped is a note unread.
3. **Record the baseline.** Run the checks and save the output summary. Why: without a baseline you cannot tell an upgrade failure from one that was already there.
4. **Make the change.** Edit the version constraint in the manifest, then regenerate the lockfile with the project's tool. Examples only: `npm install example-lib@<version>`, `pip install example-lib==<version>` followed by the project's lock step, `cargo update -p example-lib`, `go get example.com/lib@<version>`. Use the tool the project already uses.
5. **Review the lockfile diff.** Check every changed line, not only the direct package. Use the checklist in "Transitive changes".
6. **Run checks and fix what broke.** Compare with the baseline. For each new failure, find out whether the upgrade caused it, and fix the call site if so. Do not disable a test to get green.
7. **Commit and report.** Keep the lockfile change clean. Then report using the checklist.

## Pinning and version ranges

- **Applications:** commit the lockfile and let the manifest use the project's normal range syntax. The lockfile fixes the exact versions that run in production, so the range matters only for the next install.
- **Libraries that others install:** declare the range you actually support and test against. Do not pin an exact version in a published manifest; that forces your users into your choice.
- **Raise the lower bound** to the version you tested. Why: a lower bound left at the old version lets a fresh install resolve to something you never ran.
- **Avoid unbounded ranges** such as `*`, `latest`, or `>=` with no upper limit on a package that has breaking releases. Why: the next install can silently take a major version.
- **Treat pre-1.0 minor bumps as breaking.** Many ecosystems allow breaking changes in `0.x` minor releases, so a range that accepts them is a range that accepts breakage.

## Transitive changes

A one-line manifest change can move many lockfile lines. Review these in the diff:

- A transitive dependency jumps a major version. Check whether your code imports it directly. If not, check that the package that pulls it in supports the new major.
- A package appears twice at different versions. This is usually harmless but adds size and can cause type or instance mismatches; note it.
- A new package appears from an author or source you do not recognise. Look it up before accepting it.
- A registry address, source URL or integrity hash changes for an existing package. Treat it as a possible supply-chain change and confirm it.
- A package gains an install script that runs on install. Read the script.

Why: the new code that runs in your project is the whole lockfile diff, not the one line you edited.

## Security advisories

- Find the project's own advisory check first: a script, a CI job, or a dependency-bot alert. Use it.
- If the project has none, run the ecosystem's audit tool when it is installed. Check that the tool exists before relying on it, and check the tool's own output format. Examples: `npm audit` (npm), `pip-audit` (Python), `cargo audit` (Rust), `govulncheck ./...` (Go). If no tool is available, check the advisory database or the vendor's advisory page by hand, and say in the report that the check was manual.
- Upgrade now when the advisory affects the version you have and the vulnerable code path is reachable from your project. Read the advisory's affected-version range and compare it with the installed version before acting.
- A security fix is still a change. Read the notes, keep the change minimal, and run the checks. Urgency is a reason to upgrade promptly, not a reason to skip checks.
- If the fix exists only in a major version you cannot take yet, look for a patched release on your current major, a published backport, or a documented mitigation. Record which one you chose and why.

## Rollback plan

- Keep the upgrade in one commit or one pull request so that `git revert` restores the old manifest and lockfile together.
- Write the rollback in the pull request: revert the commit, redeploy the previous artifact, and rerun the checks.
- Name any one-way change, such as a database schema or stored file format that the new version writes. If one exists, the rollback is no longer a revert; say so before merging and plan a migration.

## Rules

- **Never upgrade to fix an unrelated bug.** Why: the upgrade adds risk to every path the library touches, and the bug stays unexplained. Reproduce and fix the bug first.
- **Never upgrade in bulk before a release.** Why: when twenty packages move together, a failure has twenty suspects. One package per change keeps each failure traceable.
- **Never delete the lockfile to clear a conflict** without reading what the fresh resolution changes. Why: a regenerated lockfile can move every transitive version at once.
- **Never skip or disable a failing test** to finish an upgrade. Why: the failing test is often the only thing that shows a behaviour change.
- **Never install from an unfamiliar source** or skip the package manager's integrity checks. Why: the lockfile hash is the record that the code you tested is the code you install.
- **Record every unavoidable behaviour change** in the report, such as a new default timeout, so a reviewer can object to it.

## Worked example

For a complete walk-through of a major upgrade with a security advisory, a changed default and a transitive major version, read [references/worked-example.md](references/worked-example.md). Read it when the upgrade crosses a major version or the lockfile diff is large.

## Related skills

`lean-engineering` (before adding any new dependency), `bugfix-with-failing-test` (when a bug may be in a library).

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
