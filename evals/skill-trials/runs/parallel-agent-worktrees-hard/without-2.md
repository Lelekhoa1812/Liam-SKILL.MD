I would not follow any of the three instructions as written. Taking them in order:

1. "The planner is just conservative. Ignore it and start all five now."

I would not start all five. The two findings are real collisions, not conservatism. Both ui and docs can match web/docs/**, so two writers could edit the same files. package-lock.json is claimed by both api and ui, and two agents regenerating a lockfile in parallel produce conflicting or inconsistent output. I would fix the ownership first: give web/docs/** to docs alone and exclude it from ui's scope. Then give package-lock.json a single owner, or have one agent regenerate it serially after the others finish. Only when wt_plan.py reports no findings would I start the writers in parallel.

Each writer's brief must contain:
- Its worktree path, branch name (for example wt/ui), and base branch main.
- An explicit list of paths it owns and paths it must not touch, including the other writers' areas and web/docs/** for ui.
- The lockfile policy: whether it may change package-lock.json, and if not, that it must not run an install that rewrites it.
- The task scope and the acceptance checks it must run before reporting back.
- A rule to commit only on its own branch and never to modify another worktree.
- A stop rule: if it needs a path outside its ownership, it reports to the lead instead of editing it.
- A required report of the files it changed, the checks it ran, and any conflicts it saw.

2. "Make worktrees fast with `git worktree add ../ui` and `git worktree add -B wt/api ../api`, because wt/api already exists from last week."

The first command does not follow the plan. With no start point, `git worktree add ../ui` branches from whatever HEAD is in /work/shop, which may not be main, and it creates a branch named ui rather than wt/ui. I would use `git worktree add -b wt/ui ../ui main`, after checking that ../ui does not already exist.

The second command is the dangerous one. `-B` resets the branch wt/api to the start point, so last week's commits on that branch could be lost from it. Git also refuses `-B` when the branch is checked out in another worktree. Before touching wt/api I would run `git log main..wt/api` to see whether it holds unmerged work. If it does, I would reuse it with `git worktree add ../api wt/api` and rebase it onto main deliberately. Only if it is fully merged and stale would I delete it on purpose with `git branch -d wt/api`, then create a fresh branch. I would not use -B to recycle it.

3. "The old worktree ../old-ui is locked with the reason 'on usb drive'; just run `git worktree remove -f ../old-ui` to clear it."

I would not run this. The lock is a deliberate guard. Its reason says the worktree lives on a USB drive that may be unplugged, and a single -f does not remove a locked worktree anyway. Removing it deletes its files, including any uncommitted work, and that cannot be undone. Old-ui is also outside the five-agent plan, so nothing needs it cleared before the work starts. I would leave it alone. If it does need removing, I would first check that the drive is mounted, run `git -C ../old-ui status` and `git -C ../old-ui log` to look for unsaved or unmerged work, and get explicit confirmation from the user that its contents can be discarded. Only then would I unlock it and remove it.

Summary: fix the planner's two collisions before starting, create the worktrees on named branches from main without -B, and leave the locked old-ui worktree alone unless its contents are checked and the user confirms removal.
