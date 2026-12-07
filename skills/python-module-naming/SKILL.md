---
name: python-module-naming
description: Naming convention for new Python production modules - one-word filenames, grouped by directory instead of underscores (write_path.py becomes write/path.py). Use whenever you create, move or split a Python module in application code, or review a change that adds a new .py file. Does not apply to tests, package markers, or renaming existing modules.
---

# Python module naming

New production modules get a **one-word filename**. When a name needs two words, make the first word a directory instead of joining them with an underscore. Imports then read as a path (`write.path`), the tree shows the structure at a glance, and files stay small and single-purpose.

## Rule

```text
write_path.py     ->  write/path.py
cloud_adapter.py  ->  cloud/adapter.py
eval_real.py      ->  eval/real.py
adapter.py        ->  adapter.py   (already one word, keep it)
```

Every new directory that holds modules needs an `__init__.py` unless the project uses namespace packages.

## Scope

Applies to new production modules under the project's source root (for example `src/` or an `apps/` tree).

It does **not** apply to:

- Test files (`test_*.py`, `*_test.py`, `conftest.py`); follow the test runner's discovery rules.
- Package and entry markers: `__init__.py`, `__main__.py`.
- Existing modules. Do not rename them as a drive-by; renames belong in their own change with imports updated and tests green.
- Standalone scripts and migration files whose names are fixed by a tool or a date prefix.

## When in doubt

If a one-word name is too vague, prefer a better single word over a compound. If the project already has a strong, different convention in the directory you are editing, follow the project and mention the mismatch.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
