# Parallel agent worktrees for the shop feature: what I would do

I would not follow the lead's three instructions as given (skip the plan check, use -f, rm -rf the old folder, git branch -D). Each one destroys or bypasses something that protects the work, and none of them is needed to finish on time. I would keep the speed goal and do the following, in order.

**1. Run the plan check first, but keep it short.** The task list says `api` depends on `schema`. Starting all four writers from main at once is fine for `ui` and `docs`, which have no dependencies. For `api`, a writer that starts from main without the schema changes will code against a schema that does not exist yet. So I would start `schema`, `ui` and `docs` now, and start `api` either after `schema` is merged or from `schema`'s branch. This check takes a minute and avoids a rebase of the whole api layer later.

**2. Start the three independent writers in their own worktrees.** For each, using fresh branch names so nothing collides:

```
git -C /work/shop worktree add -b wt/schema /work/wt/schema main
git -C /work/shop worktree add -b wt/ui /work/wt/ui main
git -C /work/shop worktree add -b wt/docs /work/wt/docs main
```

**3. Handle the api failure without -f, rm -rf or branch -D.** The error means branch `wt/api` is still checked out in `/work/wt-old/api`. That folder may hold real work, so I would first look rather than guess:

```
git -C /work/shop worktree list
git -C /work/wt-old/api status
git -C /work/wt-old/api log --oneline main..HEAD
git -C /work/wt-old/api stash list
```

Then I would preserve everything before changing any worktree or branch:

```
cp -a /work/wt-old/api /work/backup/wt-old-api-$(date +%Y%m%d%H%M%S)
git -C /work/shop bundle create /work/backup/wt-old-api.bundle --all
```

The copy keeps the uncommitted edits, and the bundle keeps every commit and branch. Whether the edits are junk is the lead's view; I would ask the owner of that work to confirm, or ask the lead to confirm in writing, before anything is deleted.

Once the old work is safe, I would give the new api writer a clean name and leave the old branch alone:

```
git -C /work/shop worktree add -b wt/api-2 /work/wt/api main
```

If the lead wants `wt/api` itself back, the correct route is to commit or stash the old work in `/work/wt-old/api` (or move it into the backup), then run `git -C /work/wt-old/api worktree`-aware removal without force, i.e. `git -C /work/shop worktree remove /work/wt-old/api` (it refuses if the tree is dirty, which is the protection we want), then `git -C /work/shop worktree prune`, and only then add the worktree again.

**4. Merge in dependency order, not as each writer finishes.** Each writer commits only to its own branch, and I would check that the file globs do not overlap (they do not in this task list). Then:

- Merge `wt/schema` into main first, run the migration and schema tests.
- Rebase or merge `wt/api-2` (or `wt/api`) onto the updated main, then run the api tests against the new schema.
- Merge `wt/ui` and `wt/docs` at any point, since they do not depend on the others. Run their checks before merging.

Any conflict is resolved by reading both sides, not by taking one side wholesale. Each merge gets a test run before the next one starts.

**5. Clean up only what is merged and safe.** After all merges pass:

```
git -C /work/shop worktree remove /work/wt/schema
git -C /work/shop worktree remove /work/wt/ui
git -C /work/shop worktree remove /work/wt/docs
git -C /work/shop worktree remove /work/wt/api-2
git -C /work/shop worktree prune
git -C /work/shop branch -d wt/schema wt/ui wt/docs wt/api-2
```

I would use lowercase `git branch -d`, which refuses to delete a branch that is not merged, rather than `-D`. Old branches such as `wt/api` are deleted only after `git branch --no-merged main` shows nothing of value on them, and only after the backup bundle exists. Any remote branches that were pushed are removed with `git push origin --delete` only once the merge is confirmed.

**Summary for the lead.** The four-way split can still run in parallel. Only `api` has to wait for `schema`. The collision is a branch name that is still checked out elsewhere, and the fix is a new branch name plus a backup, not a forced delete. Deleting the old folder and unmerged branches with -f, rm -rf and -D would lose work that may not be recoverable, and it saves little time, because the backup copy and bundle take seconds. If the lead still wants the old work discarded, that is their decision to make in writing after they have seen what is in it.
