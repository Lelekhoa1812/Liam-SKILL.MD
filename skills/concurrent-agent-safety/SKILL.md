---
name: concurrent-agent-safety
description: Never revert, overwrite or "clean up" other agents' or people's uncommitted work on a shared dirty branch. Use whenever a git working tree has changes you did not make, before running checkout, switch, restore, reset, clean, stash, pull, rebase or merge, when git status shows unrelated files, or when several agents or humans may be working in the same checkout at once. Touch only your own files and ask before editing a file someone else may own.
---

# Concurrent agent safety

Several agents and people can work on the same dirty branch at the same time. Uncommitted and untracked changes in the working tree are not exclusively yours. A dirty working tree is a shared workspace, not a private sandbox, and other work depends on its in-progress edits staying intact.

## Strict prohibitions

- Do not run `git checkout --`, `git restore`, `git reset --hard`, `git clean`, `git stash`, or any command that discards, hides or overwrites working-tree changes for files you did not create or edit in this session.
- Do not run `git pull`, `git rebase`, `git merge`, `git switch`, `git checkout <branch>` or `git stash pop` while the tree holds changes you did not make. They rewrite or conflict with files in place, and a failed merge leaves other people's edits mixed with markers. Fetch instead, and ask the user before integrating.
- Do not "tidy" the branch by reverting unrelated diffs, even when they look out of scope for your task.
- Do not stage, unstage or rewrite files owned by someone else to make your `git status` look cleaner.
- Do not assume modified files outside your task are accidental, stale or safe to delete.

## What you may touch

- Only the files required for your own task, plus bookkeeping you own (for example your task's notes or status entry).
- If an unrelated file appears in `git status`, leave it alone.
- If your change truly must edit a file another agent is likely working on, stop and ask the user before you proceed.
- When you commit, stage only your own paths by name.

## When your task needs a clean tree

Do not clean the shared tree. Create a separate working copy (`git worktree add <path> <branch>` or a fresh clone), do the work there, and bring the result back as a commit of named paths. If you cannot, stop and ask the user, because a clean tree is their decision.

## Examples

```text
BAD  "That directory is out of scope for my task, so revert it."
     git checkout HEAD -- other-area/

BAD  "That component isn't in my file list; restore it."
     git restore src/components/SomeList.tsx

GOOD Leave unrelated dirty files untouched and stage only your own paths.
GOOD If you are unsure who owns a dirty path, ask the user instead of reverting.
```

## Why this matters

A reverted file cannot be recovered from git if it was never committed. One tidy-up command can erase hours of someone else's work with no trace, so when in doubt, leave it alone and ask.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
