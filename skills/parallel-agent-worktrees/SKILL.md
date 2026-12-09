---
name: parallel-agent-worktrees
description: "Split one job across several coding agents or sessions that write at the same time, each in its own git worktree on its own branch, so their edits never collide. Use when the user asks to run tasks in parallel, fan work out to several agents, split a feature across sessions, or use git worktrees for simultaneous writers, and when the tasks are large and independent. Decides whether parallel work is worth it, checks file independence and dependency order with scripts/wt_plan.py, writes one brief per agent, and plans the merge order. Use this instead of concurrent-agent-safety when you are setting up the split (that skill covers not touching someone else's dirty tree); use find-skill instead when the question is which skills to run in what order; use this instead of handoff when a single successor continues the work alone."
---

# Parallel agent worktrees

Several agents writing to one checkout overwrite each other's files, and a merge of their work can leave markers in the middle of a half-finished edit. This skill splits a job so that each writer owns its files, works in a private git worktree on a private branch, and returns a branch that is merged in a planned order. The split is checked by a script before any agent starts, because a clash found after the work is done costs far more than one found in a plan.

Work in four stages: **Decide**, **Plan** (checked by `scripts/wt_plan.py`), **Run** (one writer per worktree), **Merge** (in planned order, with tests after each merge).

## When to use

- A job has three or more pieces, each large enough to fill a session, and the pieces can be built without waiting for each other.
- The user asks for work to run in parallel, several agents at once, or a split across sessions, and names or implies git worktrees.
- Each piece writes a known set of files, and those sets do not overlap.

## When not to use

- **Near miss: one task feeds another.** When the second task needs the first task's output, the work is a sequence, not a parallel split. Run it in order, or use [handoff](../handoff/SKILL.md) to pass the state to one successor. The script can still record this as `depends_on`, but a chain of dependencies gives no speed-up from parallelism.
- **Near miss: small tasks.** Creating a worktree, writing a brief and merging each branch costs more than a one-line fix. Do the small tasks in one session.
- **Read-only research.** Helpers that only read can share one checkout; they need no worktree. See [the workflow](#workflow), step 4.
- **Several people already share a dirty tree.** Do not start a split on that tree; follow [concurrent-agent-safety](../concurrent-agent-safety/SKILL.md) first.

## Workflow

1. **Decide whether the split is worth it.** Parallel work pays only when the tasks are large and independent. Estimate each task in sessions of work. If the total is under one session, or most tasks need another task's output, stop and work serially. State the decision and the reason in one line.
2. **Write the task list.** Create a JSON file (outside the repository, for example in the scratchpad) with one object per task:
   - `id`: short, unique, letters, digits, `.`, `_` or `-`.
   - `files`: repo-relative glob patterns for every file the task will **write**. List what it creates or edits, not what it reads. Be exact: `src/api/**` beats `src/**`.
   - `depends_on`: ids of tasks whose merged output this task needs. Leave it empty when the task can start from the base commit.
   - `branch` (optional): defaults to `wt/<id>`.
3. **Check the plan.** Run `python3 <skill-folder>/scripts/wt_plan.py <tasks.json>`, where `<skill-folder>` is the folder that holds this SKILL.md. Exit 0 means PASS. Exit 1 lists findings; exit 2 means the file is malformed. Fix each finding before starting any agent:
   - `OVERLAP`: two tasks may write the same path. Move the shared file to one task, split the path, or add `depends_on` so the two run in sequence.
   - `SHARED_GENERATED`: a lockfile or migration is claimed by two tasks. Give it to one task, or make it a final task that regenerates it after the others merge. Two writers both regenerating one lockfile conflict on every merge.
   - `CYCLE`, `UNKNOWN_DEP`, `DUPLICATE_ID`, `DUPLICATE_BRANCH`: fix the list.
   If the fix needs a choice between real options (for example, which task should own a shared file), ask the user with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat.
4. **Print the commands.** Run `python3 <skill-folder>/scripts/wt_plan.py <tasks.json> --commands --base <branch> --root <dir>`. The script prints `git worktree add -b <branch> <dir>/<id> <base>` lines and the merge order. It runs nothing; run the commands yourself from the main checkout. Create wave 0 now. Create each later wave only after the earlier waves are merged into the base, so the later writer starts from the merged code. Read-only helpers do not get worktrees; they may read the main checkout but must not write to it.
5. **Write one brief per writer.** Use [references/brief-template.md](references/brief-template.md). Each brief names the goal, the files it owns, the files it must not touch, the base commit, the branch, the worktree path and a done check the writer can run. A writer sees only its brief, so anything it needs must be in the brief.
6. **Run the writers.** Start each writer in its own worktree, one writer per worktree. Give each writer the brief and nothing else that writes. Wait for every writer in a wave to report before you start the next wave.
7. **Merge in planned order.** In the main checkout, with the base branch checked out, merge each finished branch with `git merge --no-ff <branch>` in the order the script printed. Run the full test suite after each merge. If a merge conflicts, or a test fails after a merge, stop and fix that branch before merging the next one.
8. **Clean up.** After a branch is merged and its tests pass: `git worktree remove <path>`, then `git worktree prune` if any path was deleted by hand, then `git branch -d <branch>`, all from the main clone (the first entry in `git worktree list --porcelain`). Check `git status --ignored` in the worktree first, because `remove` deletes ignored files too, and after a squash or rebase merge confirm the content landed rather than forcing `-D`. See [references/git-worktree-facts.md](references/git-worktree-facts.md) for what each command refuses.

## Worked example

A feature has three tasks. `schema` writes the migration and the schema module. `api` needs the new schema, so it depends on `schema`. `ui` touches only the web folder.

`tasks.json`:

```json
[
  {"id": "schema", "files": ["db/migrations/**", "src/db/schema.py"], "depends_on": []},
  {"id": "api",    "files": ["src/api/**"],                          "depends_on": ["schema"]},
  {"id": "ui",     "files": ["web/**"],                              "depends_on": []}
]
```

Running the check with `--commands --base main --root ../wt-skills` prints `verdict: PASS`, the waves (`0: schema, ui` and `1: api`), and these commands:

```text
git worktree add -b wt/schema ../wt-skills/schema main
git worktree add -b wt/ui ../wt-skills/ui main
# after schema and ui are merged into main:
git worktree add -b wt/api ../wt-skills/api main
git merge --no-ff wt/schema
git merge --no-ff wt/ui
git merge --no-ff wt/api
```

The schema and UI writers run at the same time. The API writer is created only after the schema branch is merged, so it starts from code that already contains the new schema. Its brief says that the base commit is the merged `main`, not the commit used for wave 0.

Now a mistake. If `ui` also claims `src/api/client.py`, the check reports `OVERLAP: 'src/api/**' and 'src/api/client.py' may match the same path [tasks: api, ui]` and exits 1. The fix is to give `src/api/client.py` to `api` only and let `ui` consume the API after it merges, or to add `depends_on: ["api"]` to `ui`.

## Rules

- **One writer per worktree, one branch per worktree.** Git will not check one branch out in two worktrees, and `git worktree add` refuses that unless forced. Two writers in one worktree share an index and overwrite each other's edits, so the split gains nothing.
- **Create every worktree from the same base commit with `-b`.** `git worktree add -b <branch> <path> <base>` creates the branch at the base. Writers that start from one commit can be merged in any planned order without surprise.
- **Do not force past a refusal.** `-f` on `git worktree add` overrides the branch-already-checked-out and path-already-assigned checks. Those checks exist because a second checkout of a live branch is how two agents end up writing the same work. Stop and find out why.
- **Create dependent worktrees after their dependency is merged.** A writer that starts before its dependency is merged works on code that is about to change, and its branch needs a rebase or a rewrite.
- **Merge in the planned order and test after each merge.** One merge at a time means a failing test points at exactly one branch. Merging everything at once leaves you guessing which branch broke the suite.
- **Remove worktrees with `git worktree remove`, not `rm -rf`.** `remove` refuses an unclean worktree (untracked or modified tracked files) unless `--force` is given, so unsaved work is protected. Do not add `--force` to clear a worktree without first asking its writer whether anything is unmerged. A locked worktree needs `--force` twice (see the reference).
- **Delete branches with `-d`, not `-D`.** `-d` refuses a branch that is not fully merged into HEAD or its upstream. `-D` skips that check and can delete the only copy of unmerged work.
- **Keep the brief self-contained.** A writer cannot ask the orchestrator what it meant. Put the base commit, the owned files and the done check in the brief itself.
- **Do not let a writer edit files outside its list.** If it needs one, it reports back and the plan is changed. Editing an unlisted file is how an overlap the script would have caught reaches the merge.

## References

- [references/wt-plan-rules.md](references/wt-plan-rules.md): read this when the script reports a finding you do not understand, or when you need to know how the overlap check decides.
- [references/git-worktree-facts.md](references/git-worktree-facts.md): read this before running any `git worktree` or `git branch -d` command, or when a removal or add is refused.
- [references/brief-template.md](references/brief-template.md): read this when you write the brief for each writer.
- [references/sources.md](references/sources.md): read this when you need the primary source for a claim about git behaviour.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
