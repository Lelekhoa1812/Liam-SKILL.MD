# wt_plan.py rules

How `scripts/wt_plan.py` decides each finding, and what it cannot see. Read this when a finding surprises you, or before you rely on a PASS for a plan with broad globs.

## Input

A JSON list of task objects. Exit 2 (usage error) for: invalid JSON, a missing or malformed id, an empty `files` list, an absolute pattern or one containing `..`, a `depends_on` that is not a list of strings, or a branch name git would not accept (checked by a conservative pattern, not by git itself).

## Findings (exit 1)

| Rule | Meaning | Typical fix |
| --- | --- | --- |
| `DUPLICATE_ID` | Two tasks share an id. | Rename one. |
| `UNKNOWN_DEP` | `depends_on` names a task that is not in the list. | Fix the spelling or add the task. |
| `CYCLE` | Dependencies loop. The script prints the loop, for example `a -> b -> c -> a`. | Remove one edge. Waves are not computed while a cycle exists. |
| `DUPLICATE_BRANCH` | Two tasks would use the same branch. | Give one a `branch` value. |
| `OVERLAP` | Two tasks that are not ordered by dependency have globs that may match the same path. | Split the path, move the file to one owner, or add `depends_on`. |
| `SHARED_GENERATED` | A lockfile or migrations path is explicitly claimed by two or more tasks. | Give it to one task, or make a final task regenerate it. |

Waves are layers of the dependency graph: wave 0 has no dependencies, and each later task sits one layer after its deepest dependency. Tasks in one wave are not ordered, so the OVERLAP check must clear every pair in a wave.

## Glob overlap is conservative

A glob is reduced to its literal prefix, the text before the first `*`, `?`, `[` or `\`. Two globs are flagged when one literal prefix is a prefix of the other, compared case-insensitively.

Why this is safe: any path that two globs both match begins with both literal prefixes, so one prefix must extend the other. A pair the check clears cannot share a path. The reverse does not hold, so a flagged pair may be a false alarm. Example: `src/a*` and `src/ab/x.py` are flagged, although `src/a*` does not match `src/ab/x.py`. Treat each OVERLAP as real until you have checked it by hand.

Limits to remember:

- It compares strings, not the file system. It does not know that a directory is a symlink, or that two different paths resolve to one file.
- It does not expand globs against the repository. Run `git ls-files` yourself if you need the actual file list. That command is read-only.
- `*` in a directory segment is treated as a wildcard, so `src/*/models.py` is compared as a pattern, not as a list of directories.

## Risky-file claims

A glob claims a lockfile when its own last segment names one, for example `package-lock.json` or `*.lock`. A bare `*` or `**` as the last segment does not claim a lockfile. Why: `web/**` would otherwise claim every lockfile under `web/`, and most plans would fail for files nobody intends to write. A tree that contains a lockfile is covered by OVERLAP when two tasks claim that tree.

A glob claims a migrations directory when a non-wildcard segment is `migrations` or `migrate`.

The lockfile names checked are `package-lock.json`, `poetry.lock`, `go.sum`, `Cargo.lock`, `yarn.lock`, `pnpm-lock.yaml`, `Gemfile.lock`, `Pipfile.lock` and `composer.lock`. Add project-specific generated files by editing `RISKY_BASENAMES` in the script and adding a test. Check any other tool's lock or generated file with that tool's own documentation before you add it.

## Commands output

`--commands` prints commands only when the plan has no findings; with findings it prints the reason and nothing to run. Commands are quoted with `shlex.quote`. The script never runs them.
