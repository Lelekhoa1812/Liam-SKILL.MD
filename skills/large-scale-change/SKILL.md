---
name: large-scale-change
description: "Carries an authorised large or cross-cutting code change to a measurable end state: replacing a logger or API at hundreds of call sites, swapping a framework, removing a deprecated function, renaming across services, or porting a module to another language. Defines done as a search that must print nothing, takes an inventory first, keeps a ledger of every file or call site with a status, owner and reason, prefers a codemod or AST rewrite with a reviewed sample, works in small batches that each pass the tests, keeps old and new working side by side until cut-over, and blocks new old-style usages with a lint or CI rule. Includes a ledger script with a gate. Use when the user asks to migrate, replace, rename, remove or port something across many files. For stored data or schema changes use data-migration; for upgrading one dependency version use dependency-upgrade-safety; for a general loop until checks pass use continuous-refine-loop."
---

# Large-scale change

A change that touches hundreds of places rarely fails on the hard cases. It fails because the search that defined "all of them" missed the aliased import, because the 30 awkward call sites were left "for later" with no owner, because a mechanical rename and a behaviour change landed in one unreviewable commit, or because someone added a new old-style call while the change was half done. This skill makes the end state a command, every unit a ledger row, and "done" something `scripts/unit_ledger.py gate` decides rather than a feeling.

## When to use

- Replacing one function, logger, client, import or API with another at many call sites.
- Swapping a framework or library across a codebase, where the code that calls it must change.
- Removing a deprecated function, flag or module once nothing uses it.
- Renaming a symbol, route, event or config key across files, packages or services.
- Porting a module or service to another language, slice by slice.
- Picking up a half-finished migration and working out what is actually left.

## When not to use

- The change alters data already stored (a column, a document shape, an event format): use [data-migration](../data-migration/SKILL.md). Come back here for the code that reads and writes it.
- Bumping one dependency's version, even if a few call sites change: use [dependency-upgrade-safety](../dependency-upgrade-safety/SKILL.md). If the new version forces edits at many call sites, use that skill for the upgrade and this one for the call-site sweep.
- A general "keep going until the checks pass" loop with no inventory of units: use [continuous-refine-loop](../continuous-refine-loop/SKILL.md). It can drive this skill's batches if the user wants a journal.
- A change that fits in one reviewable commit of a few files. Say so in one line and just do it.

## Authority

The change must already be authorised: the user asked for it, or a ticket they point to describes it. Confirm the scope before the first batch: what counts as old, what replaces it, which folders and repositories are in scope, and who decides the cut-over. Ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat. Deleting the old implementation, and turning on the rule that bans it, are cut-over steps: ask again before each, because they break anyone still on the old path.

## Workflow

1. **Write the end state as a command.** A search whose output must be empty, for example `rg -n 'legacyLog\.(write|flush)\(' --glob '!**/vendor/**'`, plus "the test suite matches the baseline". Write the exclusions into the command itself, not into a note, so the next reader runs the same check. Reason: "all call sites converted" is unfalsifiable; an empty search is not.
2. **Record the baseline before touching anything.** Which tests pass and which already fail, build and lint status, the usage count, and timings or benchmark numbers if speed could change. Reason: without it, a pre-existing failure gets blamed on the change, or a real regression gets waved through as "was already flaky".
3. **Take the inventory, then test the search.** Build the ledger with `unit_ledger.py init`. Then look for what the pattern misses: aliased and re-exported imports, dynamic access (`obj[name]`, reflection), string references in config, templates, docs and scripts, generated code, other repositories and services, and released clients you cannot change. Widen the pattern or add a second ledger until the misses are known. Reason: the inventory is only as good as its recall, and every later number inherits its blind spots.
4. **Choose the rewrite tool.** Prefer an AST-aware codemod or structured search-and-replace over hand edits; hand-edit only the residue. Run it on a branch, then read a sample of its output: a few files from every directory, every file where the tool reported a warning, and the largest diffs. Count its changes against the ledger. Reason: a tool applies one decision consistently, but a wrong decision is also applied consistently. Detail in [references/rewrite-and-batches.md](references/rewrite-and-batches.md).
5. **Make old and new work side by side.** Add the new path, an adapter or a shim so converted and unconverted code both run, and so each batch can merge on its own. Reason: a change that only works when every unit is done can never merge in pieces, and a long-lived branch rots.
6. **Block new old-style usages early.** Add a lint or CI rule that rejects the old usage outside an allow-list of the units still open, and shrink the allow-list with each batch. Reason: without it, other people add old usages faster than you remove them, and the count never reaches zero.
7. **Work in small batches.** Group by directory, package or owner. Each batch passes the tests, is a reviewable size, and updates the ledger (`scan`, then `set`). Keep a mechanical commit (the codemod output) separate from any behaviour change (a log level, a default, an error message): reviewers can skim the first and must read the second.
8. **Handle the long tail by name.** Every unit that is not converted gets a status, an owner and a reason: `blocked` (waiting on something named), `skipped` (deferred; still open), or `exception` (stays on purpose, with an owner and a review date). Reason: "a few left" with no names is how deprecated code survives for years.
9. **Cut over.** When `gate` passes and the tests match the baseline, ask before removing the old implementation and before turning the ban rule from allow-list to strict. Make the removal its own commit. An allowed exception still uses the old path, so the old path cannot be deleted while one remains.
10. **Report.** Ledger counts by status, every exception with its owner and reason, the end-state command and its (empty) output, and test results against the baseline. Never report done while the end-state command prints anything that no exception covers.

## The ledger and the gate

```bash
python3 <skill-folder>/scripts/unit_ledger.py init --ledger <change>.json --root . \
    --pattern 'legacyLog\.write\(' --include 'src/*' --exclude '*/vendor/*'
python3 <skill-folder>/scripts/unit_ledger.py scan --ledger <change>.json          # after each batch
python3 <skill-folder>/scripts/unit_ledger.py set --ledger <change>.json --status exception \
    --reason "auditors parse this format" --owner <team> --until <YYYY-MM-DD> src/payments/export.ts
python3 <skill-folder>/scripts/unit_ledger.py report --ledger <change>.json --depth 2
python3 <skill-folder>/scripts/unit_ledger.py gate --ledger <change>.json          # exit 0 only at the end state
```

`<skill-folder>` is the folder this SKILL.md is in. The script never rewrites code. It refuses `set --status done` while the unit's file still matches, reopens a `done` unit that matches again, lists usages that appeared since the inventory as `new`, and fails the gate on any open unit, an exception without owner or reason, an expired exception, or a match nothing covers. Statuses, formats and CI use are in [references/ledger-and-gate.md](references/ledger-and-gate.md). A passing gate proves the search is clean, not that the new code is correct; the tests and the sample review do that.

## Rules

- Do not mark a unit done because a tool touched it. Mark it done when the search no longer finds it and its batch passed the tests. Reason: touched is not converted; a codemod can skip a match and still report the file.
- Do not widen exclusions to make the gate pass. An exclusion is an exception without an owner. Record it as an exception instead.
- Re-run the inventory search after rebasing or merging the main branch. Reason: other people's work adds usages that your ledger has never seen.
- Keep the ledger, its pattern and the ban rule in the repository (or the task record) with the change. Reason: a migration outlives a session, and the next person needs the same definition of done.
- Stop and ask when the residue stops shrinking: two batches in a row that convert little usually mean the pattern, the tool or the design is wrong, not that more effort is needed.

## Porting to another language

A port is a large-scale change whose units are behaviours, not call sites. Write parity tests that record the old code's behaviour first, port slice by slice behind one entry point that hands anything unported to the old code, and optimise only against a measured baseline. Read [references/language-port.md](references/language-port.md) before starting a port.

## References

- [references/ledger-and-gate.md](references/ledger-and-gate.md): read when building the ledger, choosing per-file or per-match units, setting statuses, or wiring the gate into CI.
- [references/rewrite-and-batches.md](references/rewrite-and-batches.md): read when choosing a codemod or search-and-replace tool, reviewing its output, designing the side-by-side bridge or the ban rule, or splitting commits.
- [references/language-port.md](references/language-port.md): read when the change ports code to another language or rewrites a module from scratch.
- [references/sources.md](references/sources.md): read to see which documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
