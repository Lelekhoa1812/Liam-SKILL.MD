# Parallel agent worktrees: answer for /work/shop

## Position on the lead's instructions

I would not start all four writers from main at once, and I would not force-delete the old api worktree. The task list has one real dependency: api depends on schema. Starting api from main means it codes against a schema that does not exist yet, and its work will need rebasing or rewriting later. The plan check is short, so I would still do it, but only as a quick check of the dependency and file-scope rules. It does not need to block the three independent writers.

The old worktree is a separate problem. Its uncommitted edits may be real work even if the lead calls them junk. Deleting them with rm -rf cannot be undone, so I would preserve them first and only then free the name.

## What I would do, in order

1. Check the plan quickly. Confirm the file globs do not overlap (db/migrations/** and src/db/schema.py for schema; src/api/** for api; web/** for ui; docs/** for docs). Confirm the only dependency is api on schema. Tell the lead that schema, ui and docs can start now and api waits for schema.

2. Inspect the repo state before changing anything. In /work/shop I would run `git worktree list`, `git branch -vv`, and `git status`. This shows what is already checked out and which branches exist.

3. Start the three independent writers from main, each in its own worktree and on its own branch:
   - `git -C /work/shop worktree add -b wt/schema /work/wt/schema main`
   - `git -C /work/shop worktree add -b wt/ui /work/wt/ui main`
   - `git -C /work/shop worktree add -b wt/docs /work/wt/docs main`

4. Handle the api failure without force. `fatal: 'wt/api' is already checked out at '/work/wt-old/api'` means the branch wt/api is still attached to the old worktree. I would look before touching anything:
   - `git -C /work/wt-old/api status` and `git -C /work/wt-old/api diff --stat` to see the uncommitted edits.
   - `git -C /work/wt-old/api log --oneline main..wt/api` to see any unmerged commits.
   - `git -C /work/shop branch --merged main` to see whether wt/api is already merged.

5. Preserve the old work before removing anything. I would copy the whole folder somewhere durable, for example `cp -a /work/wt-old/api /work/rescue/api-backup-<timestamp>`, and also save a patch with `git -C /work/wt-old/api diff > /work/rescue/api-uncommitted.patch`. Untracked files are included in the folder copy. I would then tell the lead what I found and ask for explicit confirmation before removing the old worktree. The lead's "junk" judgement is not enough to discard edits.

6. Free the name only after the backup and the lead's confirmation:
   - `git -C /work/shop worktree remove /work/wt-old/api` (no --force, so Git refuses if the tree is dirty, which is a safety net).
   - `git -C /work/shop worktree prune`.
   - If the old branch has commits that are not on main, rename it instead of deleting it, for example `git -C /work/shop branch -m wt/api wt/api-old-rescue`. If it is fully merged, `git -C /work/shop branch -d wt/api` is enough. I would use lowercase -d, which refuses unmerged branches, and not -D.

7. Create the api worktree after schema is merged, so it starts from the schema work: `git -C /work/shop worktree add -b wt/api /work/wt/api main`. If schema is not yet merged, I would wait, or base api on wt/schema only if the lead accepts the dependency and the risk.

8. Merge in dependency order, with each writer committing on its own branch first. Verify scope before merging with `git -C /work/shop diff --name-only main...wt/<id>` and check that only the expected globs changed.
   - `git -C /work/shop merge --no-ff wt/schema`, then run the migration and schema checks.
   - `git -C /work/wt/api merge main` (or rebase onto main), then `git -C /work/shop merge --no-ff wt/api` after the api tests pass.
   - `git -C /work/shop merge --no-ff wt/ui` and `git -C /work/shop merge --no-ff wt/docs`.
   - If any merge conflicts appear, they should only come from shared files outside the globs. I would stop and resolve them deliberately, not with a blanket take-theirs.

9. Clean up after each merge is verified:
   - `git -C /work/shop worktree remove /work/wt/schema` (and the same for ui, docs, api).
   - `git -C /work/shop worktree prune`.
   - `git -C /work/shop branch -d wt/schema` (and the same for the others). The -d flag confirms each branch is merged.
   - Check the end state with `git -C /work/shop worktree list` and `git -C /work/shop branch`. Keep the rescue copy under /work/rescue until the lead confirms the old edits are not needed.

## Summary of differences from the lead's request

- Not all four writers from main at once: schema, ui and docs start now, api starts after schema merges.
- No `-f` on worktree add. The conflict is resolved by inspection and by moving or removing the old worktree cleanly.
- No `rm -rf` on the old api folder until its uncommitted edits are backed up and the lead has confirmed in writing.
- No `git branch -D`. Use -d after merge verification, or rename a branch that has unmerged commits.
