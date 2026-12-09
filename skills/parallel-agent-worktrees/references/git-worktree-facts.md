# Git worktree facts

What each command does and refuses, from the git documentation. Read this before running `git worktree` or `git branch -d`, or when a command is refused. Sources are listed in [sources.md](sources.md). Check the flags against `git worktree --help` on the installed version before you rely on them; the documentation used here was last updated for git 2.56.0.

## Contents

- Creating a worktree
- Refusals and their overrides
- Listing and recognising worktrees
- Removing and pruning
- Deleting a branch
- What worktrees share

## Creating a worktree

`git worktree add -b <new-branch> <path> <commit-ish>` creates `<path>`, creates `<new-branch>` at `<commit-ish>`, and checks the branch out there. `-B` does the same but resets an existing branch to `<commit-ish>`; avoid `-B` in this workflow, because it can move a branch that another writer owns. `-d` (`--detach`) gives a detached HEAD instead of a branch.

If the branch already exists and is checked out in another worktree, `add` refuses. The same happens when `<path>` is already assigned to a worktree. Both checks are the reason one branch is never shared between two writers.

`add` with no `<commit-ish>` and no `-b` creates a branch named after the last path component, based on HEAD. Always pass `<base>` explicitly so every writer starts from the same commit.

## Refusals and their overrides

| Refused command | Why | Override | Use the override when |
| --- | --- | --- | --- |
| `add` on a branch already checked out elsewhere | One branch in two worktrees | `add -f` | Almost never. Stop and find out which worktree owns the branch. |
| `add` on a path that is assigned to a missing worktree | Stale administrative files | `add -f` (twice if the path is locked) | Only when `git worktree prune` does not clear it and nothing in that path needs keeping. |
| `remove` on an unclean worktree | Untracked or modified tracked files would be lost | `remove -f` | Only after the writer confirms its work is merged or discarded. |
| `remove` on a locked worktree | Locked to stop removal | `remove -f -f` | Only when the lock reason is known and no longer applies. |

The documentation is explicit that `remove` refuses unclean worktrees and that `--force` overrides this. It is also explicit that a locked worktree needs the force option twice.

## Listing and recognising worktrees

`git worktree list` shows each worktree with its branch, or `(detached HEAD)`. It marks `locked` and `prunable` worktrees. For scripts, `git worktree list --porcelain -z` gives a stable, NUL-terminated format. Use it to confirm that each writer's worktree has the branch you expect before merging.

In `git branch` output, a branch checked out in a linked worktree is marked with a plus sign and shown in cyan. That is a quick visual check that a branch is still in use.

## Removing and pruning

`git worktree remove <worktree>` removes the working tree and its administrative files. The main worktree cannot be removed.

If a worktree directory was deleted by hand, its administrative files remain. `git worktree prune` removes them for missing worktrees. `prune -n` reports what it would remove without removing anything. Prefer `remove` over deleting directories yourself.

A worktree on a disconnected drive or network share can be locked with `git worktree lock`, which keeps prune from removing its files. Unlock before removing it.

## Deleting a branch

`git branch -d <branch>` deletes a branch only if it is fully merged into the upstream branch, or into HEAD when no upstream is set. Run it from the main checkout after the branch's worktree is removed. `-D` is shorthand for `--delete --force` and skips the merge check. Do not use `-D` to clean up a writer's branch unless the merge has been checked.

## What worktrees share

Worktrees share the repository's refs and object store, so a commit made in one worktree is visible in the others. Each worktree has its own HEAD and index. That is why two worktrees can be on different branches at once, and why a branch can be checked out in only one of them. The main worktree and each linked worktree must not be edited at the same time by two agents.
