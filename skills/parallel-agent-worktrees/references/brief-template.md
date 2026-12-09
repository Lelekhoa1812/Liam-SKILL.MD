# Writer brief template

Copy this block into one file per writer. The writer sees only this brief, so every fact it needs must be written here. Keep the brief under two pages.

## Contents

- The template
- Filling in each field
- A filled-in example

## The template

```text
# Brief: <task id>

Goal: <one sentence: the outcome this writer delivers>

Repository: <repo name>, an isolated git worktree at <worktree path>
Branch: <branch>, created from base commit <full commit hash> (base branch <base>)
Do not run git commands that change any other worktree or branch.

You own (you may create and edit):
- <glob>
- <glob>

You must not touch:
- Every path not listed above, including <named shared files, lockfiles, migrations>.
- If you believe you need one of those, stop and report it; do not edit it.

Depends on (already merged into <base>; available in your worktree):
- <task id>: <what it provides, for example "the schema module at src/db/schema.py">
(or: none)

Done when, all of these hold:
1. <a command the writer can run, with the expected result, for example "pytest tests/api -q exits 0">
2. <a second check, for example "the endpoint GET /items returns 200 in the test client">
3. Only files in "You own" changed: `git status --short` shows nothing outside that list.
4. The branch has committed work. Do not merge into <base>; the orchestrator merges.

Report back with: the branch name, the commit hash, the result of each done check,
any file you were tempted to touch but did not, and any assumption you made.
```

## Filling in each field

- **Goal**: one outcome, not a list of steps. It tells the writer what success looks like when a step is unclear.
- **Base commit**: the full hash, not a branch name. A branch name can move while writers are running; a hash cannot. Why it matters: the merge order depends on every writer starting from the same code.
- **You own / You must not touch**: copy the globs from the task list the script checked. A writer that edits a file outside its list causes an overlap the plan was built to prevent.
- **Depends on**: say which merged output the writer relies on. A dependent writer is created after its dependency is merged, so the file is already there. A writer with no dependencies starts from the base commit; a writer that lists a dependency must not start until that dependency is merged.
- **Done when**: commands the writer can run, each with an expected result. A done check the writer cannot run is not a check. Why: the orchestrator decides merge readiness from the report, not from the writer's opinion.
- **Do not merge**: the orchestrator merges in the planned order. A writer that merges its own branch breaks the order and the test-after-each-merge rule.

## A filled-in example

```text
# Brief: api

Goal: Expose the new item endpoints on top of the merged schema.

Repository: this repository, an isolated git worktree at ../wt-skills/api
Branch: wt/api, created from base commit <full commit hash, from git rev-parse main> (base branch main)
Do not run git commands that change any other worktree or branch.

You own (you may create and edit):
- src/api/**

You must not touch:
- db/migrations/**, src/db/schema.py (owned by schema; merged already)
- web/** (owned by ui)

Depends on (already merged into main; available in your worktree):
- schema: the item table and the Item model in src/db/schema.py

Done when, all of these hold:
1. The API test command for this repo exits 0 (check the repo's README for the command).
2. GET /items returns 200 in the test client.
3. `git status --short` shows changes only under src/api/.
4. The branch has committed work. Do not merge into main.

Report back with: the branch name, the commit hash, the result of each done check,
any file you were tempted to touch but did not, and any assumption you made.
```
