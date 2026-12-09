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

**Find the main clone before you clean up.** The folder you are in may itself be a linked worktree, so do not assume the current directory is the main checkout. The first entry in `git worktree list --porcelain` is always the main worktree; read its `worktree <path>` line and run removals and branch deletions from there. `git rev-parse --git-common-dir` gives the shared `.git` folder from any worktree, which is another way to find it. Removing the worktree you are standing in, or deleting the branch it has checked out, fails or leaves the shell in a deleted folder.

In `git branch` output, a branch checked out in a linked worktree is marked with a plus sign and shown in cyan. That is a quick visual check that a branch is still in use.

## Removing and pruning

`git worktree remove <worktree>` removes the working tree and its administrative files. The main worktree cannot be removed.

**Plain `remove` still deletes ignored files.** The cleanliness check counts untracked and modified tracked files only. Files matched by `.gitignore` (a local `.env`, captured logs, test output, a downloaded dataset, build caches) do not make a worktree unclean, so `git worktree remove` without `--force` deletes them with the folder. Before removing, run `git -C <path> status --ignored --short` and look at the `!!` lines. Copy out anything the writer was asked to keep, such as captured output for the report, and never copy a secrets file into a shared or committed location.

If a worktree directory was deleted by hand, its administrative files remain. `git worktree prune` removes them for missing worktrees. `prune -n` reports what it would remove without removing anything. Prefer `remove` over deleting directories yourself.

A worktree on a disconnected drive or network share can be locked with `git worktree lock`, which keeps prune from removing its files. Unlock before removing it.

## Deleting a branch

`git branch -d <branch>` deletes a branch only if it is fully merged into the upstream branch, or into HEAD when no upstream is set. Run it from the main checkout after the branch's worktree is removed. `-D` is shorthand for `--delete --force` and skips the merge check. Do not use `-D` to clean up a writer's branch unless the merge has been checked.

**After a squash or rebase merge, the merge check is wrong.** Squash merging and rebase merging write new commits on the base branch, so the writer's original commits are never ancestors of it. `git branch -d` then refuses with "not fully merged", and `git branch --merged <base>` leaves the branch off its list, even though the work is in. Do not answer that refusal with `-D`. Compare content instead:

- Ask git whether merging the branch would change the base. `git merge-tree --write-tree <base> <branch>` (git 2.38 or later) prints the tree id a merge would produce; if it equals `git rev-parse <base>^{tree}`, everything on the branch is already on the base. This is the most reliable check, and it changes nothing.
- On older git, compare the files the branch touched: `git diff --name-only <base>...<branch>` lists them, and `git diff <base> <branch> -- <those paths>` prints nothing when the base holds the same content. If the base has moved on since, read what remains: every difference should be later work on the base, not something missing from the branch. Note that `git diff <base>...<branch>` on its own is not empty after a squash merge, because it compares against the old fork point.
- `git cherry <base> <branch>` lists the branch's commits with `-` for a commit whose change already exists on the base (matched by patch content) and `+` for one that does not. This works for rebase merges; a squash folds several commits into one, so their individual patches may not match, and the content diff is the better check.

Only when the content check shows nothing missing, delete with `-D`, and say in the report which check you ran.

## What worktrees share

Worktrees share the repository's refs and object store, so a commit made in one worktree is visible in the others. Each worktree has its own HEAD and index. That is why two worktrees can be on different branches at once, and why a branch can be checked out in only one of them. The main worktree and each linked worktree must not be edited at the same time by two agents.
